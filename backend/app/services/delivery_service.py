"""Job 4: DELIVERY - Packaging, Distribution & Compliant Lead Funnel

Packages approved renders into complete delivery bundles identified by
the project short code (e.g., ASTRA-2026-001), generates the 3 delivery items,
manages compliant 'comment FREE' lead responses, and interfaces with YouTube.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime
import uuid
from backend.app.models.schemas import (
    DeliveryPackage, PublishRecord, LeadRecord
)
from backend.app.core.database import repo
from backend.app.core.config import settings


class DeliveryService:
    """Orchestrates content packaging, lead automation, and publishing records."""

    def generate_project_code(self, index: int = 1) -> str:
        """Generates short project code, e.g. ASTRA-2026-001."""
        year = datetime.now().year
        return f"{settings.PROJECT_CODE_PREFIX}-{year}-{index:03d}"

    async def create_delivery_package(
        self,
        project_code: str,
        video_id: str,
        topic_title_english: str,
        topic_title_telugu: str,
        giveaway_url: str,
        sources: List[str]
    ) -> DeliveryPackage:
        """Creates the 3 core delivery items from Slide 14."""
        description = (
            f"{topic_title_telugu}\n\n"
            f"English Summary: {topic_title_english}\n\n"
            f"⏱️ TIMESTAMPS / CHAPTERS:\n"
            f"0:00 - Introduction & Hook\n"
            f"0:30 - What is QAOA & QUBO?\n"
            f"2:15 - Live Simulator Demo on Laptop\n"
            f"5:00 - AI & Quantum Job Opportunities in India\n"
            f"7:15 - Free Resources & Code Template\n\n"
            f"🔗 VERIFIED RESEARCH SOURCES & CITATIONS:\n"
            + "\n".join([f"• {url}" for url in sources]) +
            f"\n\n📢 DISCLOSURE: Spoken in natural Telugu with English technical terms. "
            f"Conceptual quantum illustrations are representations for education. "
            f"Digital presenter avatar is authorized by channel creator.\n\n"
            f"🎁 Want the free guide? Comment 'FREE' below!"
        )

        pinned_comment = (
            f"📌 కామెంట్ చేసినందుకు ధన్యవాదాలు! పూర్తి QAOA & QUBO స్టడీ మెటీరియల్, "
            f"పైథాన్ కోడ్ టెంప్లేట్ ఇక్కడ అందుబాటులో ఉంది: 👉 {giveaway_url} \n"
            f"(మీరు కామెంట్స్‌లో 'FREE' అని పెడితే డైరెక్ట్ లింక్ ఇక్కడే రిప్లై రూపంలో కూడా అందుతుంది!)"
        )

        pkg = DeliveryPackage(
            project_code=project_code,
            video_id=video_id,
            title=f"{topic_title_telugu} | Complete QAOA & QUBO Guide in Telugu",
            description=description,
            pinned_comment=pinned_comment,
            free_resource_title="QAOA & QUBO Quantum Algorithms Python Starter Kit",
            free_resource_url=giveaway_url,
            notion_guide_url="https://notion.so/telugu-tech/quantum-ai-starter-guide",
            tags=["Telugu Tech", "Quantum Computing Telugu", "QAOA", "QUBO", "AI Agents", "Python Quantum"],
            hashtags=["#TeluguAI", "#QuantumComputing", "#TechInTelugu", "#AIIndia"]
        )

        await repo.put("publish_records", f"pkg_{project_code}", pkg.model_dump())
        return pkg

    async def record_free_keyword_comment(
        self,
        project_code: str,
        viewer_handle: str,
        comment_text: str
    ) -> LeadRecord:
        """Handles compliant Slide 15 'Comment FREE' lead capture workflow."""
        lead = LeadRecord(
            id=f"LEAD-{uuid.uuid4().hex[:6]}",
            project_code=project_code,
            viewer_handle=viewer_handle,
            comment_text=comment_text,
            keyword="FREE",
            resource_delivered=True,
            delivery_channel="PUBLIC_PINNED_REPLY",  # Compliant public reply or opt-in
            created_at=datetime.utcnow().isoformat()
        )
        await repo.put("leads", lead.id, lead.model_dump())

        await repo.log_audit(
            actor="LEAD_SERVICE",
            action="KEYWORD_LEAD_RECORDED",
            details={"project_code": project_code, "viewer": viewer_handle}
        )
        return lead
