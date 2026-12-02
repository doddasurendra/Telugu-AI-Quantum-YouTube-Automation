"""Master Orchestration Engine

Coordinates the 4 Connected Jobs:
  Job 1: BRAIN
  Job 2: FACE + VOICE
  Job 3: FACTORY
  Job 4: DELIVERY
Coupled with the 17-state deterministic state machine, email notifications
to the configured reviewer email, and publishing to YouTube the expected channel.
"""

from typing import Dict, Any, Optional
from datetime import datetime, timezone
from backend.app.core.state_machine import PipelineStateMachine, PipelineState
from backend.app.services.brain_service import BrainService
from backend.app.services.research_service import ResearchService
from backend.app.services.script_service import ScriptService
from backend.app.services.face_voice_service import FaceVoiceService
from backend.app.services.factory_service import FactoryService
from backend.app.services.delivery_service import DeliveryService
from backend.app.services.email_service import email_service
from backend.app.services.drive_service import drive_service
from backend.app.adapters.youtube_adapter import YouTubeAdapter
from backend.app.core.database import repo
from backend.app.models.schemas import CalibrationStatus, QCStatus
from backend.app.core.config import settings


class StudioOrchestrator:
    """End-to-end studio coordinator with state validation."""

    def __init__(self):
        self.state_machine = PipelineStateMachine(PipelineState.PENDING_RESEARCH)
        self.brain = BrainService()
        self.research = ResearchService()
        self.script_svc = ScriptService()
        self.face_voice = FaceVoiceService()
        self.factory = FactoryService()
        self.delivery = DeliveryService()
        self.youtube = YouTubeAdapter()
        self.active_project: Dict[str, Any] = {}

    async def run_stage_0_scout(self) -> Dict[str, Any]:
        """Job 1: BRAIN - Morning trend scouting, 3 candidate topics, and email dispatch."""
        topics = await self.brain.generate_daily_shortlist()
        self.state_machine.transition(PipelineState.TOPICS_READY, actor="BRAIN_SERVICE")
        
        # Dispatch 3 candidate topics to the configured reviewer email
        topics_data = [t.model_dump() for t in topics]
        email_res = await email_service.send_daily_topics_email(topics_data)

        return {
            "state": self.state_machine.current_state.value,
            "topics": topics_data,
            "email_notification": email_res
        }

    async def gate_1_select_topic(self, topic_id: str, actor: str = "creator") -> Dict[str, Any]:
        """Human Gate 1: Select 1 topic from the 3-topic shortlist."""
        selected = await self.brain.select_topic(topic_id, actor=actor)
        if not selected:
            raise ValueError(f"Topic {topic_id} not found.")

        self.state_machine.transition(
            PipelineState.TOPIC_SELECTED,
            actor=actor,
            metadata={"topic_id": topic_id, "title": selected.title_english}
        )

        project_code = self.delivery.generate_project_code(1)
        self.active_project = {
            "project_code": project_code,
            "topic": selected.model_dump(),
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        # Stage 1: Deep Research
        res_pack = await self.research.create_research_pack(
            project_id=project_code,
            topic_title=selected.title_english
        )
        self.active_project["research"] = {
            "sources": [s.model_dump() for s in res_pack["sources"]],
            "claims": [c.model_dump() for c in res_pack["claims"]]
        }

        # Stage 2: Draft Script
        self.state_machine.transition(PipelineState.SCRIPT_DRAFT, actor="RESEARCH_SERVICE")
        script = await self.script_svc.generate_script(
            project_id=project_code,
            topic_title_english=selected.title_english,
            topic_title_telugu=selected.title_telugu
        )
        self.active_project["script"] = script.model_dump()
        self.state_machine.transition(PipelineState.SCRIPT_REVIEW, actor="SCRIPT_SERVICE")

        return {
            "state": self.state_machine.current_state.value,
            "project_code": project_code,
            "topic": selected.model_dump(),
            "script": script.model_dump()
        }

    async def gate_2_approve_script(self, script_id: str, actor: str = "creator") -> Dict[str, Any]:
        """Human Gate 2: Approve and lock the Telugu script."""
        script = await self.script_svc.approve_and_lock_script(script_id, actor=actor)
        if not script:
            raise ValueError(f"Script {script_id} not found.")

        self.state_machine.transition(
            PipelineState.SCRIPT_APPROVED,
            actor=actor,
            metadata={"script_id": script_id, "version": script.version_number}
        )

        # Job 2: FACE + VOICE
        self.state_machine.transition(PipelineState.AVATAR_RENDERING, actor="SYSTEM")
        profile = await self.face_voice.get_or_create_profile()
        self.state_machine.transition(PipelineState.AVATAR_REVIEW, actor="FACE_VOICE_SERVICE")

        return {
            "state": self.state_machine.current_state.value,
            "script": script.model_dump(),
            "presenter_profile": profile.model_dump()
        }

    async def gate_calibration_review(
        self,
        decision: str,
        lip_sync_rating: str,
        framing_ok: bool,
        energy_ok: bool,
        notes: str = ""
    ) -> Dict[str, Any]:
        """Human Review: 1-time Avatar Calibration Check."""
        profile = await self.face_voice.run_calibration_check(
            decision=decision,
            lip_sync_rating=lip_sync_rating,
            framing_accurate=framing_ok,
            energetic_appearance=energy_ok,
            notes=notes
        )

        if profile.calibration_status == CalibrationStatus.PASS:
            # Proceed to Job 3: FACTORY
            self.state_machine.transition(PipelineState.VIDEO_RENDERING, actor="CREATOR")
            script_scenes = self.active_project.get("script", {}).get("scenes", [])
            plan = await self.factory.compile_plan_file(
                project_code=self.active_project.get("project_code", "ASTRA-001"),
                script_scenes=script_scenes
            )
            render = await self.factory.render_video(
                project_id=self.active_project.get("project_code", "ASTRA-001"),
                project_code=self.active_project.get("project_code", "ASTRA-001"),
                script_version_id=self.active_project.get("script", {}).get("id", "SCR-001"),
                plan=plan
            )
            self.active_project["render"] = render.model_dump()

            if render.qc_status == QCStatus.PASS:
                self.state_machine.transition(PipelineState.QC_PASSED, actor="QC_SERVICE")
                self.state_machine.transition(PipelineState.FINAL_REVIEW, actor="SYSTEM")

                # Dispatch Final Approval Email to the configured reviewer email
                topic_info = self.active_project.get("topic", {})
                await email_service.send_final_video_approval_email(
                    project_code=self.active_project.get("project_code", "ASTRA-001"),
                    title_telugu=topic_info.get("title_telugu", "క్వాంటమ్ గైడ్"),
                    title_english=topic_info.get("title_english", "Quantum Guide"),
                    duration_sec=render.duration_sec,
                    file_hash=render.file_hash,
                    qc_status=render.qc_status.value,
                    preview_url=render.output_path
                )
            else:
                self.state_machine.transition(PipelineState.QC_BLOCKED, actor="QC_SERVICE")

        return {
            "state": self.state_machine.current_state.value,
            "profile": profile.model_dump(),
            "render": self.active_project.get("render")
        }

    async def gate_3_final_approval(self, decision: str = "APPROVED", actor: str = "creator") -> Dict[str, Any]:
        """Human Gate 3: Final video preview, hash approval, packaging for YouTube."""
        render = self.active_project.get("render") or {}
        if decision == "APPROVED" and (render.get("is_mock", True) or render.get("qc_status") != QCStatus.PASS.value
                                       or not render.get("file_hash")):
            raise ValueError(
                "Final approval refused: the render is simulated or has not passed QC on a real file. "
                "Simulated output can never be approved for upload (docs/AUDIT.md)."
            )
        if decision == "APPROVED":
            self.state_machine.transition(PipelineState.APPROVED_TO_PUBLISH, actor=actor)

            # Job 4: DELIVERY
            proj_code = self.active_project.get("project_code", "ASTRA-001")
            topic = self.active_project.get("topic", {})
            render = self.active_project.get("render", {})

            pkg = await self.delivery.create_delivery_package(
                project_code=proj_code,
                video_id=render.get("id", "RND-001"),
                topic_title_english=topic.get("title_english", "Quantum Guide"),
                topic_title_telugu=topic.get("title_telugu", "క్వాంటమ్ గైడ్"),
                giveaway_url=topic.get("giveaway_resource", "https://notion.so"),
                sources=topic.get("source_urls", [])
            )
            self.active_project["delivery_package"] = pkg.model_dump()

            return {
                "state": self.state_machine.current_state.value,
                "delivery_package": pkg.model_dump(),
                "ready_for_upload": True
            }
        else:
            self.state_machine.transition(PipelineState.VIDEO_RENDERING, actor=actor)
            return {
                "state": self.state_machine.current_state.value,
                "ready_for_upload": False
            }

    async def delivery_service_upload(self, project_code: str, title: str) -> Dict[str, Any]:
        """Uploads the APPROVED render and archives it. Refuses simulated renders;
        never marks a failed upload as PUBLISHED."""
        render = self.active_project.get("render") or {}
        if render.get("is_mock", True) or not render.get("output_path"):
            raise ValueError("Upload refused: no real, approved render file exists for this project.")
        self.state_machine.transition(PipelineState.UPLOADING, actor="SYSTEM")

        visibility = settings.DEFAULT_UPLOAD_VISIBILITY.value
        if visibility == "public" and not settings.PUBLIC_PUBLISHING_ENABLED:
            visibility = "private"
        yt_res = await self.youtube.upload_video(
            video_path=render["output_path"],
            title=title,
            description="Telugu AI & Quantum Emerging Tech Guide",
            tags=["Telugu Tech", "Quantum Computing", "AI Agents"],
            visibility=visibility
        )
        if not yt_res.get("success") or not yt_res.get("video_id"):
            self.state_machine.transition(PipelineState.FAILED, actor="SYSTEM",
                                          metadata={"reason": yt_res.get("status"), "error": yt_res.get("error")})
            return {"youtube": yt_res, "drive": None, "url": None, "state": PipelineState.FAILED.value}

        self.state_machine.transition(PipelineState.PUBLISHED, actor="SYSTEM")

        # 2. Archive into Google Drive folder
        script_info = self.active_project.get("script", {})
        drive_res = await drive_service.archive_video_package(
            project_code=project_code,
            video_metadata={
                "title": title,
                "channel_handle": settings.EXPECTED_CHANNEL_HANDLE,
                "youtube_url": yt_res.get("url")
            },
            qc_report=render.get("qc_report") or {},
            subtitles={
                "telugu": script_info.get("subtitles_telugu", ""),
                "english": script_info.get("subtitles_english", "")
            }
        )

        self.state_machine.transition(PipelineState.ARCHIVED, actor="SYSTEM")

        return {
            "youtube": yt_res,
            "drive": drive_res,
            "channel": settings.EXPECTED_CHANNEL_HANDLE,
            "url": yt_res.get("url"),
            "visibility": yt_res.get("visibility")
        }


orchestrator = StudioOrchestrator()
