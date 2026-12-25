import pytest

from fut.agent.pipeline import run_analysis_pipeline


def test_pipeline_returns_auditable_agent_trace():
    result = run_analysis_pipeline("Home FC", "Away FC", 1.4, 1.0)
    assert result["quality"]["can_publish"] is False
    assert result["quality"]["critic_status"] == "passed"
    assert len(result["agent_trace"]) == 4
    assert result["explanation"]


def test_pipeline_rejects_same_team():
    with pytest.raises(ValueError):
        run_analysis_pipeline("Same FC", "same fc", 1.2, 0.8)


def test_pipeline_rejects_invalid_expected_goals():
    with pytest.raises(ValueError):
        run_analysis_pipeline("Home FC", "Away FC", float("nan"), 0.8)
