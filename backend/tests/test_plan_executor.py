"""Unit tests for Factory Plan Executor and Motion Rules"""

import pytest
import os
from video_factory.render_engine.plan_executor import PlanExecutor


def test_sample_plan_execution():
    plan_file = os.path.join(
        "C:\\Users\\LENOVO\\Downloads\\Telugu-AI-Quantum-YouTube-Automation",
        "video_factory",
        "sample_plans",
        "astra_sample.json"
    )
    assert os.path.exists(plan_file)

    executor = PlanExecutor(plan_file)
    val = executor.validate_plan()
    assert val["is_valid"]
    assert val["total_scenes"] == 5
    assert val["calculated_duration"] == 15.0

    result = executor.simulate_render()
    assert result["status"] == "SUCCESS"
    assert len(result["file_hash"]) == 64
    assert result["qc_status"] in ["PASS", "WARNING"]
