"""Job 2: FACE + VOICE Service

Manages the creator's authorized digital presenter, multiple visual looks
(Look 1 through 5), voice profile, and the one-time calibration PASS/FAIL check.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime
from backend.app.models.schemas import (
    PresenterProfile, PresenterLook, CalibrationStatus
)
from backend.app.core.database import repo


class FaceVoiceService:
    """Handles avatar looks, voice identity, and Human Gate 3 calibration."""

    async def get_or_create_profile(self) -> PresenterProfile:
        existing = await repo.get("presenter_profile", "default_profile")
        if existing:
            return PresenterProfile(**existing)

        looks = [
            PresenterLook(
                id="LOOK-1",
                name="Look 1: Tech Studio Desk",
                framing="Medium Close-Up (Waist Up)",
                background="Dark studio with subtle cyan & purple neon rim lighting",
                clothing_style="Navy tech blazer over black t-shirt",
                preview_url="/assets/avatars/look1_studio.jpg",
                is_approved=True
            ),
            PresenterLook(
                id="LOOK-2",
                name="Look 2: Casual Tech / Office",
                framing="Medium Shot (Standing)",
                background="Modern tech office with glass whiteboard and monitor",
                clothing_style="Minimalist grey hoodie / Oxford shirt",
                preview_url="/assets/avatars/look2_casual.jpg",
                is_approved=True
            ),
            PresenterLook(
                id="LOOK-3",
                name="Look 3: Keynote Stage",
                framing="Wide to Medium Shot",
                background="High-tech stage with large curved LED quantum visualization",
                clothing_style="Dark tailored suit with lapel microphone",
                preview_url="/assets/avatars/look3_keynote.jpg",
                is_approved=True
            ),
            PresenterLook(
                id="LOOK-4",
                name="Look 4: Split-Screen Code & Desk",
                framing="Side 1/3 framing for split screen",
                background="Dual ultrawide monitors displaying Python/Qiskit code",
                clothing_style="Tech casual charcoal crewneck",
                preview_url="/assets/avatars/look4_split.jpg",
                is_approved=True
            ),
            PresenterLook(
                id="LOOK-5",
                name="Look 5: Podcast & Fireside",
                framing="Close-up with Shure SM7B broadcast microphone",
                background="Warm acoustic wood slat panels with warm tungsten glow",
                clothing_style="Black turtleneck / audio headphones",
                preview_url="/assets/avatars/look5_podcast.jpg",
                is_approved=True
            )
        ]

        profile = PresenterProfile(
            id="default_profile",
            owner_name="Surendra Dodda",
            voice_profile_id="VOICE-SURENDRA-TELUGU-01",
            voice_name="Surendra Cloned Telugu Voice (Native Pace)",
            # Consent is never assumed. It must be recorded by the owner when
            # authorized assets are uploaded (Milestone 4). Avatar mode is
            # optional; faceless is the default production mode.
            consent_confirmed=False,
            active_look_id="LOOK-1",
            available_looks=[l.model_copy(update={"is_approved": False}) for l in looks],
            calibration_status=CalibrationStatus.PENDING,
            calibration_notes="[SAMPLE] No authorized assets uploaded; no calibration sample rendered."
        )

        await repo.put("presenter_profile", profile.id, profile.model_dump())
        return profile

    async def run_calibration_check(
        self,
        decision: str,  # PASS or FAIL
        lip_sync_rating: str,  # human observation, not a fabricated score
        framing_accurate: bool,
        energetic_appearance: bool,
        notes: str = ""
    ) -> PresenterProfile:
        """Evaluates Slide 7 calibration sample."""
        profile = await self.get_or_create_profile()
        status = CalibrationStatus.PASS if (decision == "PASS" and framing_accurate and energetic_appearance) else CalibrationStatus.FAIL
        profile.calibration_status = status
        profile.calibration_notes = (
            f"Review Decision: {decision}. Lip Sync: {lip_sync_rating}. "
            f"Framing: {'OK' if framing_accurate else 'Adjust'}. "
            f"Energy: {'Energetic' if energetic_appearance else 'Needs revision'}. Notes: {notes}"
        )
        await repo.put("presenter_profile", profile.id, profile.model_dump())

        await repo.log_audit(
            actor="CREATOR",
            action="CALIBRATION_REVIEW",
            details={
                "status": status.value,
                "lip_sync": lip_sync_rating,
                "notes": notes
            }
        )
        return profile
