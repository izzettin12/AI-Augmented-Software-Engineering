"""Routing + fallback tests. LiteLLM is mocked, so no keys or network are needed."""
import pytest

import gateway_app as gw


class FakeResp(dict):
    def __init__(self, text):
        super().__init__(choices=[{"message": {"content": text}}])


@pytest.fixture
def calls(monkeypatch):
    """Record which models were called; behaviour per model is set in `plan`."""
    log, plan = [], {}

    def fake_completion(model, prompt):
        log.append(model)
        action = plan.get(model, "ok")
        if isinstance(action, Exception):
            raise action
        return FakeResp(f"reply from {model}")

    monkeypatch.setattr(gw, "_completion", fake_completion)
    monkeypatch.setattr(gw, "_cost", lambda model, resp: 0.001 if model == gw.HARD_MODEL else 0.0)
    return log, plan


def test_easy_task_routes_to_easy_model(calls):
    log, _ = calls
    r = gw.classify_sentiment("great!")
    assert log == [gw.EASY_MODEL] and r.model_used == gw.EASY_MODEL and not r.fell_back


def test_hard_task_routes_to_hard_model(calls):
    log, _ = calls
    r = gw.explain_bug("def f(): return 1/0")
    assert log == [gw.HARD_MODEL] and r.cost_usd == 0.001


def test_unknown_task_is_rejected(calls):
    with pytest.raises(ValueError):
        gw.route("medium", "hi")


@pytest.mark.parametrize("exc", [TimeoutError("slow"), RuntimeError("rate limited"), ConnectionError("down")])
def test_primary_error_falls_back_once(calls, exc):
    log, plan = calls
    plan[gw.HARD_MODEL] = exc
    r = gw.explain_bug("x")
    assert log == [gw.HARD_MODEL, gw.FALLBACK_MODEL]
    assert r.fell_back and r.model_used == gw.FALLBACK_MODEL and r.model_requested == gw.HARD_MODEL
    assert r.errors and gw.HARD_MODEL in r.errors[0]


def test_fallback_failure_raises_without_looping(calls):
    log, plan = calls
    plan[gw.HARD_MODEL] = RuntimeError("primary down")
    plan[gw.FALLBACK_MODEL] = RuntimeError("fallback down")
    with pytest.raises(gw.AllModelsFailed) as err:
        gw.explain_bug("x")
    assert log == [gw.HARD_MODEL, gw.FALLBACK_MODEL]  # exactly one hop, no loop
    assert "primary down" in str(err.value) and "fallback down" in str(err.value)


def test_failing_fallback_model_as_primary_does_not_retry_itself(calls, monkeypatch):
    log, plan = calls
    monkeypatch.setitem(gw.ROUTES, "easy", gw.FALLBACK_MODEL)
    plan[gw.FALLBACK_MODEL] = RuntimeError("down")
    with pytest.raises(gw.AllModelsFailed):
        gw.classify_sentiment("ok")
    assert log == [gw.FALLBACK_MODEL]


def test_unmapped_local_model_costs_zero():
    assert gw._cost("ollama/some-other-model", object()) == 0.0


def test_local_model_priced_at_reference_tier():
    resp = {"usage": {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}}
    small = gw._cost("ollama/llama3.2:3b", resp)  # flash-lite: $0.10 in + $0.40 out
    big = gw._cost("ollama/llama3.1:8b", resp)  # flash: $0.30 in + $2.50 out
    assert round(small, 2) == 0.50 and round(big, 2) == 2.80 and big > small


def test_hosted_cost_uses_litellm_price_map():
    resp = gw.litellm.ModelResponse(
        model="gemini/gemini-2.5-flash",
        choices=[{"message": {"role": "assistant", "content": "x"}}],
        usage={"prompt_tokens": 1000, "completion_tokens": 1000, "total_tokens": 2000},
    )
    assert gw._cost("gemini/gemini-2.5-flash", resp) > 0
