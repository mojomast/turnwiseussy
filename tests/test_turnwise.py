import json
import pytest
from turnwise.app import export_json, main, sample_conversation
from turnwise.engine import analyze_conversation, analyze_household, safety_guidance, suggest_micro_experiments
from turnwise.models import Beat, Conversation, FeltSense
from turnwise.storage import JsonStore


def test_sample_has_eight_beats():
    assert len(sample_conversation().beats) == 8

def test_turn_counts_detect_parent_floor_holding():
    a = analyze_conversation(sample_conversation())
    assert a.turn_counts["parent"] == 4

def test_unfinished_first_pair_detected():
    a = analyze_conversation(sample_conversation())
    assert [b.order for b in a.unfinished_pairs] == [1]

def test_completed_pair_rate_partial():
    a = analyze_conversation(sample_conversation())
    assert 0 < a.completion_rate < 1

def test_repair_labor_concentration_warning():
    a = analyze_conversation(sample_conversation())
    assert any("concentrated" in w for w in a.warnings)

def test_three_repairs_warning():
    a = analyze_conversation(sample_conversation())
    assert any("three or more repairs" in w for w in a.warnings)

def test_likely_interruption_uses_before_boundary():
    a = analyze_conversation(sample_conversation())
    assert [b.order for b in a.likely_interruptions] == [3]

def test_overlap_not_always_interruption():
    c = Conversation("c", "g", "story", "joke")
    c.add_beat(Beat(1, "a", "story"))
    c.add_beat(Beat(2, "b", "backchannel", overlap_flag=True, transition_timing="at-boundary"))
    assert analyze_conversation(c).likely_interruptions == []

def test_felt_sense_bounds():
    with pytest.raises(ValueError):
        FeltSense("a", heard_score=6)

def test_micro_experiments_include_waiting():
    scripts = [e.suggested_script for e in suggest_micro_experiments(analyze_conversation(sample_conversation()))]
    assert any("wait" in s.lower() for s in scripts)

def test_micro_experiments_include_safety():
    scripts = [e.suggested_script for e in suggest_micro_experiments(analyze_conversation(sample_conversation()))]
    assert any("threats" in s.lower() for s in scripts)

def test_safety_guidance_mentions_not_therapy():
    assert "not couples therapy" in safety_guidance()

def test_export_json_valid():
    data = json.loads(export_json(sample_conversation()))
    assert data["conversation_id"] == "sample-homework"

def test_export_json_micro_experiments_list():
    data = json.loads(export_json(sample_conversation()))
    assert isinstance(data["micro_experiments"], list)

def test_household_summary_counts_conversations():
    summary = analyze_household([sample_conversation()])
    assert summary["conversation_count"] == 1

def test_household_summary_tracks_topic_completion():
    summary = analyze_household([sample_conversation()])
    assert "homework" in summary["average_completion_by_topic"]

def test_json_store_roundtrip(tmp_path):
    path = tmp_path / "turns.json"
    store = JsonStore(path)
    store.put_conversation(sample_conversation())
    loaded = JsonStore(path).conversations()
    assert loaded[0].beats[0].beat_type == "question"

def test_cli_export_sample_outputs_json(capsys):
    assert main(["export-sample"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "turn_counts" in data

def test_cli_dashboard_json_empty_store(tmp_path, capsys):
    assert main(["--store", str(tmp_path/"s.json"), "dashboard", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["conversation_count"] == 0

def test_cli_add_sample_then_dashboard(tmp_path, capsys):
    store = tmp_path / "s.json"
    assert main(["--store", str(store), "add-sample"]) == 0
    capsys.readouterr()
    assert main(["--store", str(store), "dashboard", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["conversation_count"] == 1

def test_default_cli_sample(capsys):
    assert main([]) == 0
    assert "Turnwise" in capsys.readouterr().out

def test_backchannels_count_as_listening_labor():
    a = analyze_conversation(sample_conversation())
    assert a.listening_labor["sibling"] == 1

def test_completion_rate_full_when_no_first_parts():
    c = Conversation("c", "g", "story", "dinner")
    c.add_beat(Beat(1, "a", "story"))
    assert analyze_conversation(c).completion_rate == 1.0

def test_second_pair_completes_matching_order():
    c = Conversation("c", "g", "request", "chores")
    c.add_beat(Beat(1, "a", "request", target_id="b"))
    c.add_beat(Beat(2, "b", "acceptance", target_id="a", completed_pair_id=1))
    assert analyze_conversation(c).unfinished_pairs == []

def test_repair_needed_low_heard_warning():
    c = Conversation("c", "g", "apology", "tone")
    c.add_felt_sense(FeltSense("a", heard_score=1, repair_needed=True))
    assert any("not feeling heard" in w for w in analyze_conversation(c).warnings)
