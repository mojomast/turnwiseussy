from __future__ import annotations

import argparse
import json
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from .engine import analyze_conversation, analyze_household, micro_script_library, privacy_boundaries, suggest_micro_experiments, safety_guidance
from .models import Beat, Conversation, FeltSense, Group, Person
from .storage import JsonStore

console = Console()


class TurnwiseApp:
    """Small Rich-based TUI facade used by the console entry point and tests."""

    TITLE = "Turnwise"

    def __init__(self, store_path: str = ".turnwise/turns.json") -> None:
        self.store_path = store_path

    def run(self) -> int:
        render_analysis(sample_conversation())
        return 0


# Backward-compatible name left by the scaffold's test template.
MyprojectApp = TurnwiseApp


def sample_conversation() -> Conversation:
    c = Conversation(id="sample-homework", group_id="house", conversation_type="check-in", topic_label="homework")
    c.add_beat(Beat(1, "parent", "question", target_id="teen"))
    c.add_beat(Beat(2, "teen", "silence", target_id="parent"))
    c.add_beat(Beat(3, "parent", "question", target_id="teen", overlap_flag=True, transition_timing="before-boundary"))
    c.add_beat(Beat(4, "teen", "answer", target_id="parent", completed_pair_id=3))
    c.add_beat(Beat(5, "parent", "other-repair", target_id="teen", repair_flag=True))
    c.add_beat(Beat(6, "parent", "other-repair", target_id="teen", repair_flag=True))
    c.add_beat(Beat(7, "sibling", "backchannel", target_id="teen"))
    c.add_beat(Beat(8, "parent", "other-repair", target_id="teen", repair_flag=True))
    c.add_felt_sense(FeltSense("teen", heard_score=2, rushed_score=4, confusion_score=2, repair_needed=True))
    c.add_felt_sense(FeltSense("parent", heard_score=3, rushed_score=1, confusion_score=1, repair_needed=False))
    return c


def render_analysis(conversation: Conversation) -> None:
    analysis = analyze_conversation(conversation)
    console.print(Panel.fit(f"[bold]Turnwise[/bold] — {conversation.topic_label} ({conversation.conversation_type})", subtitle="privacy-preserving beat analysis"))
    table = Table(title="Turn Ecology")
    table.add_column("Metric")
    table.add_column("Value")
    table.add_row("Turns", json.dumps(analysis.turn_counts, sort_keys=True))
    table.add_row("Adjacency completion", f"{analysis.completion_rate:.0%}")
    table.add_row("Unfinished pairs", str(len(analysis.unfinished_pairs)))
    table.add_row("Likely interruptions", str(len(analysis.likely_interruptions)))
    table.add_row("Supportive overlaps", str(len(analysis.enthusiasm_overlaps)))
    table.add_row("Missed repair invitations", str(len(analysis.missed_repair_invitations)))
    table.add_row("Listening labor", json.dumps(analysis.listening_labor, sort_keys=True))
    console.print(table)
    if analysis.warnings:
        console.print("[bold yellow]Repair opportunities[/bold yellow]")
        for warning in analysis.warnings:
            console.print(f" • {warning}")
    console.print("[bold cyan]Try one micro-experiment[/bold cyan]")
    for exp in suggest_micro_experiments(analysis)[:5]:
        console.print(f" • [bold]{exp.trigger_pattern}[/bold]: {exp.suggested_script}")
    console.print(f"[dim]{safety_guidance()}[/dim]")


def export_json(conversation: Conversation) -> str:
    analysis = analyze_conversation(conversation)
    return json.dumps({
        "conversation_id": analysis.conversation_id,
        "turn_counts": analysis.turn_counts,
        "completion_rate": analysis.completion_rate,
        "unfinished_pairs": [b.order for b in analysis.unfinished_pairs],
        "likely_interruptions": [b.order for b in analysis.likely_interruptions],
        "enthusiasm_overlaps": [b.order for b in analysis.enthusiasm_overlaps],
        "missed_repair_invitations": [b.order for b in analysis.missed_repair_invitations],
        "listening_labor": analysis.listening_labor,
        "warnings": analysis.warnings,
        "privacy": privacy_boundaries(),
        "micro_experiments": [e.__dict__ for e in suggest_micro_experiments(analysis)],
    }, indent=2)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Turnwise local-first conversation analysis TUI")
    p.add_argument("--store", default=".turnwise/turns.json", help="JSON store path")
    sub = p.add_subparsers(dest="command")
    sub.add_parser("sample", help="show a demo household conversation analysis")
    add = sub.add_parser("add-sample", help="save the demo conversation to the local store")
    add.add_argument("--group", default="Family")
    dash = sub.add_parser("dashboard", help="summarize all stored conversations")
    dash.add_argument("--json", action="store_true")
    exp = sub.add_parser("export-sample", help="export sample analysis as JSON")
    exp.add_argument("--json", action="store_true", default=True)
    sub.add_parser("safety", help="print safety boundaries")
    sub.add_parser("scripts", help="show reusable micro-script cards")
    sub.add_parser("privacy", help="show local-first privacy boundaries")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cmd = args.command or "sample"
    if cmd == "sample":
        render_analysis(sample_conversation())
        return 0
    if cmd == "export-sample":
        print(export_json(sample_conversation()))
        return 0
    if cmd == "safety":
        console.print(safety_guidance())
        return 0
    if cmd == "scripts":
        for exp in micro_script_library():
            console.print(f"[bold]{exp.trigger_pattern}[/bold]: {exp.suggested_script}\n[dim]{exp.rationale}[/dim]")
        return 0
    if cmd == "privacy":
        print(json.dumps(privacy_boundaries(), indent=2))
        return 0
    store = JsonStore(args.store)
    if cmd == "add-sample":
        store.put_group(Group("house", getattr(args, "group", "Family")))
        for person in (Person("parent", "Parent"), Person("teen", "Teen"), Person("sibling", "Sibling")):
            store.put_person(person)
        store.put_conversation(sample_conversation())
        console.print(f"Saved sample conversation to {args.store}")
        return 0
    if cmd == "dashboard":
        summary = analyze_household(store.conversations())
        if getattr(args, "json", False):
            print(json.dumps(summary, indent=2))
        else:
            console.print(Panel.fit("Turnwise Household Dashboard"))
            for key, value in summary.items():
                console.print(f"[bold]{key}[/bold]: {value}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
