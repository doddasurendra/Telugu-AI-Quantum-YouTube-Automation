"""Unit tests for Job 1: BRAIN service and scoring"""

import pytest
from backend.app.services.brain_service import BrainService


@pytest.mark.asyncio
async def test_topic_scoring_formula():
    brain = BrainService()
    # Weights: recency 25%, credibility 25%, audience 20%, novelty 15%, explain 10%, fit 5%
    # 100 on all should yield exactly 100.0
    score = brain.compute_score(
        recency=100.0,
        credibility=100.0,
        audience_relevance=100.0,
        novelty=100.0,
        explainability=100.0,
        channel_fit=100.0
    )
    assert score.total_score == 100.0


@pytest.mark.asyncio
async def test_generate_shortlist_has_three_topics():
    brain = BrainService()
    topics = await brain.generate_daily_shortlist()
    assert len(topics) == 3
    for t in topics:
        assert t.score.total_score > 0
        assert len(t.title_telugu) > 0
        assert len(t.title_english) > 0
        assert len(t.giveaway_resource) > 0
