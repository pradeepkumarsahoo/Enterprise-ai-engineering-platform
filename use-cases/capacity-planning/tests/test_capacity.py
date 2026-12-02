# Author: Pradeep Sahoo
"""Tests for use case 6: capacity planning."""
from pathlib import Path

import pytest

from ecc_core.audit import AuditLog
from ecc_core.cli import main as ecc
from ecc_core.llm import ClaudeClient, fake_anthropic
from ecc_core.plugin import context_for
from ecc_core.sources import read_data

from ecc_capacity import ClaudeDrafter, MockDrafter, get_drafter
from ecc_capacity.drafting import validate
from ecc_capacity.forecast import Limits, fit, forecast, week_key, week_start
from ecc_capacity.review import decide, evaluate, run, status
from ecc_capacity.sources import CapacityData

REPO = Path(__file__).resolve().parents[3]
CONFIG = str(REPO / "config" / "product.toml")
CTX = context_for("capacity", CONFIG)
DIR = CTX.path("capacity_dir")
LABELS = read_data(DIR / "labels.json")
DIRECTORY = read_data(CTX.source("team_directory"))


@pytest.fixture(scope="module")
def data():
    return CapacityData.load(DIR)


@pytest.fixture(scope="module")
def plan(data):
    return forecast(data)


# ------------------------------------------------------------------ forecast, in code

def test_bands_first_constraint_and_proposal_sizes_match_labels(plan):
    assert {s.service: s.band for s in plan.services} == LABELS["bands"]
    assert plan.first_constraint == LABELS["first_constraint"]
    assert {p.service: p.units_to for p in plan.proposals if p.kind == "scale_up"} == LABELS["proposal_units"]
    assert {p.service: p.units_to for p in plan.proposals if p.kind == "rightsize"} == LABELS["rightsizing_units"]


def test_forecast_formula(plan, data):
    s = next(s for s in plan.services if s.service == "loyalty-ledger")
    # past event EU only (55% of traffic), new event all regions (100%)
    assert s.uplift == pytest.approx(1 + (2300 / 1304.4 - 1) / 0.55, abs=0.01)
    assert s.forecast_rps == pytest.approx(s.baseline_rps * s.uplift, abs=2)
    assert s.headroom == pytest.approx((2600 - s.forecast_rps) / 2600, abs=1e-3)


def test_missing_event_week_is_unknown_not_ok(plan):
    pg = next(s for s in plan.services if s.service == "partner-gateway")
    assert pg.band == "unknown" and pg.forecast_rps is None and pg.headroom is None
    assert any("partner-gateway" in u for u in plan.unknowns)
    assert any("US, APAC have no promotion history" in u for u in plan.unknowns)


def test_proposals_reach_target_headroom_and_apply_before_the_event(plan):
    for p in plan.proposals:
        assert p.headroom_after >= Limits().headroom_target - 1e-9
        if p.kind == "scale_up":
            assert p.apply_by < plan.event["start"] and p.monthly_cost_usd > 0
        else:
            assert p.monthly_cost_usd < 0 and not p.apply_by


def test_proposals_are_capped_at_max_units(data):
    tight = Limits(headroom_target=0.9)
    p = next(p for p in forecast(data, tight).proposals if p.service == "loyalty-ledger")
    assert p.capped and p.units_to == data.capacity["loyalty-ledger"]["max_units"]


def test_every_record_cited_exists(plan):
    known = {e.id for e in plan.evidence}
    assert all(set(s.evidence) <= known for s in plan.services)
    assert all(p.evidence and set(p.evidence) <= known for p in plan.proposals)


def test_helpers():
    assert fit([(0, 1), (1, 3), (2, 5)]) == pytest.approx((2.0, 1.0))
    assert week_key(week_start("2026-W49")) == "2026-W49"
    assert week_key(week_start("2026-W41")) == "2026-W41"


def test_unknown_event_is_an_error(data):
    with pytest.raises(ValueError):
        forecast(data, Limits(event="PROMO-NOPE"))


# ------------------------------------------------------------------ drafting and validation

def test_mock_draft_passes_validation(plan):
    text, rejected = validate(MockDrafter().draft(plan), plan)
    assert not rejected and text["summary"] and set(text["proposals"]) == {p.id for p in plan.proposals}


def test_validation_rejects_invented_figures_unknown_ids_and_no_evidence(plan):
    pid = plan.proposals[0].id
    raw = {"summary": "Peak will be 9999 rps.", "could_not_establish": ["Traffic may rise 47%."],
           "proposals": [{"id": "PROP-made-up", "rationale": "x", "evidence": ["P1"]},
                         {"id": pid, "rationale": "fine", "evidence": ["P999"]}]}
    text, rejected = validate(raw, plan)
    assert text == {"summary": "", "could_not_establish": [], "proposals": {}}
    assert len(rejected) == 4 and any("9999" in r for r in rejected)


def test_claude_drafter_request_shape(plan):
    calls = {}
    payload = MockDrafter().draft(plan)
    out = ClaudeDrafter(ClaudeClient(client=fake_anthropic(payload, calls))).draft(plan)
    assert out == payload and calls["output_config"]["format"]["type"] == "json_schema"
    assert "capacity planner" in calls["system"] and "<evidence_records>" in calls["messages"][0]["content"]


# ------------------------------------------------------------------ run, approvals, evaluation

def test_run_writes_reports_and_changes_nothing(data, tmp_path):
    r = run(data, MockDrafter(), tmp_path)
    assert (tmp_path / "report.html").read_text(encoding="utf-8").count("<svg") == 1
    assert "Nothing has been scaled" in (tmp_path / "report.md").read_text(encoding="utf-8")
    assert r["chart"]["loyalty-ledger"]["values"][-1] is not None
    done = [e for e in AuditLog(tmp_path / "audit.jsonl").entries() if e["action"] == "capacity.forecast.completed"]
    assert done[0]["detail"]["changes_applied"] == 0


def test_approval_rules(data, tmp_path):
    run(data, MockDrafter(), tmp_path)
    for by in ("agent:capacity-planner", "dana.owner", "jo.lead", "nobody"):   # agent, wrong team, left, unknown
        with pytest.raises(ValueError):
            decide(tmp_path, "PROP-loyalty-ledger", by, True, DIRECTORY)
    with pytest.raises(ValueError):
        decide(tmp_path, "PROP-nope", "noor.lead", True, DIRECTORY)
    entry = decide(tmp_path, "PROP-loyalty-ledger", "noor.lead", True, DIRECTORY, "ok")
    assert entry["decision"] == "approve" and entry["applied"] is False
    with pytest.raises(ValueError):
        decide(tmp_path, "PROP-loyalty-ledger", "noor.lead", False, DIRECTORY)
    states = {p["id"]: p["state"] for p in status(tmp_path)["proposals"]}
    assert states["PROP-loyalty-ledger"] == "approved by noor.lead"
    assert states["PROP-promotion-engine"] == "awaiting platform approval"


def test_new_forecast_needs_new_decisions(data, tmp_path):
    run(data, MockDrafter(), tmp_path)
    decide(tmp_path, "PROP-loyalty-ledger", "noor.lead", True, DIRECTORY)
    run(data, MockDrafter(), tmp_path, Limits(headroom_target=0.3))      # different sizes: new plan ID
    assert all(p["state"] == "awaiting platform approval" for p in status(tmp_path)["proposals"])


def test_evaluate_passes_gates(data, tmp_path):
    ev = evaluate(run(data, MockDrafter(), tmp_path), LABELS, CTX.gates)
    assert ev["passed"] and ev["metrics"]["band_accuracy"] == 1.0


# ------------------------------------------------------------------ configuration and CLI

def test_settings_match_defaults_and_drafter_choice():
    assert Limits(**CTX.settings) == Limits()
    assert get_drafter("mock").name == "mock"
    with pytest.raises(ValueError):
        get_drafter("nope")


def test_cli_end_to_end(tmp_path, capsys):
    w = str(tmp_path / "c")
    assert ecc(["--config", CONFIG, "capacity", "--workdir", w, "evaluate"]) == 0
    assert ecc(["--config", CONFIG, "capacity", "--workdir", w, "decide", "PROP-loyalty-ledger", "--by", "dana.owner"]) == 2
    assert ecc(["--config", CONFIG, "capacity", "--workdir", w, "decide", "PROP-loyalty-ledger", "--by", "noor.lead"]) == 0
    assert ecc(["--config", CONFIG, "capacity", "--workdir", w, "status"]) == 0
    assert "Capacity evaluation" in capsys.readouterr().out
