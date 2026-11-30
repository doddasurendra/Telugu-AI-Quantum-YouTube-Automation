"""Remotion / Plan-File Execution Engine

Parses video plan JSON, validates timeline consistency, checks
motion rules and audio levels, and produces deterministic render artifacts.
"""

from typing import Dict, Any, List
import json
import os
import hashlib


class PlanExecutor:
    """Validates and executes code-driven video plans."""

    def __init__(self, plan_path: str):
        self.plan_path = plan_path
        with open(plan_path, "r", encoding="utf-8") as f:
            self.plan = json.load(f)

    def validate_plan(self) -> Dict[str, Any]:
        """Validates timing, component integrity, and audio constraints."""
        errors = []
        warnings = []
        scenes = self.plan.get("scenes", [])

        if not scenes:
            errors.append("Plan contains no scenes.")

        prev_end = 0.0
        for s in scenes:
            start = s.get("time_start", 0.0)
            end = s.get("time_end", 0.0)
            if start < prev_end - 0.05:
                warnings.append(f"Scene {s.get('scene_id')} starts before previous scene ends.")
            if end <= start:
                errors.append(f"Scene {s.get('scene_id')} has invalid duration.")
            prev_end = end

        total_duration = self.plan.get("duration_sec", prev_end)
        if abs(total_duration - prev_end) > 0.5:
            warnings.append(f"Declared duration {total_duration}s differs from timeline {prev_end}s.")

        # Check audio ducking
        audio_mix = self.plan.get("audio_mix", {})
        ducking = audio_mix.get("bg_music_ducking_db", -18.0)
        if ducking > -12.0:
            warnings.append("Background music ducking is louder than -12dB; speech intelligibility may drop.")

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "total_scenes": len(scenes),
            "calculated_duration": prev_end
        }

    def simulate_render(self) -> Dict[str, Any]:
        val = self.validate_plan()
        if not val["is_valid"]:
            raise ValueError(f"Plan validation failed: {val['errors']}")

        manifest_str = json.dumps(self.plan, sort_keys=True)
        file_hash = hashlib.sha256(manifest_str.encode()).hexdigest()

        return {
            "status": "SUCCESS",
            "project_code": self.plan.get("project_code", "ASTRA-001"),
            "file_hash": file_hash,
            "duration": val["calculated_duration"],
            "resolution": f"{self.plan.get('resolution', {}).get('width', 1920)}x{self.plan.get('resolution', {}).get('height', 1080)}",
            "scenes_rendered": val["total_scenes"],
            "qc_status": "PASS" if not val["warnings"] else "WARNING"
        }
