from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from .models import Beat, Conversation, ConversationAnalysis, DISPREFERRED_TYPES


@dataclass
class MicroExperiment:
    trigger_pattern: str
    suggested_script: str
    rationale: str
    safety_note: str = "Use only with willing participants; do not use Turnwise to police speech or force disclosure."


def _felt_rushed(conversation: Conversation, person_id: str | None) -> int:
    if person_id is None:
        return 0
    scores = [f.rushed_score for f in conversation.felt_senses if f.person_id == person_id]
    return max(scores) if scores else 0


def classify_overlap(conversation: Conversation, beat: Beat) -> str:
    """Classify an overlap using only structured local beat data."""
    if not beat.overlap_flag:
        return "none"
    if beat.transition_timing == "before-boundary" or _felt_rushed(conversation, beat.target_id) >= 3:
        return "likely-interruption"
    if beat.beat_type == "backchannel" or beat.transition_timing in {"at-boundary", "after-boundary"}:
        return "enthusiasm-or-support"
    return "ambiguous-overlap"


def _missed_repair_invitations(beats: list[Beat]) -> list[Beat]:
    missed: list[Beat] = []
    acknowledging = {"acknowledgment", "repair", "self-repair", "other-repair", "backchannel", "answer"}
    for index, beat in enumerate(beats[:-1]):
        if beat.beat_type not in DISPREFERRED_TYPES:
            continue
        nxt = beats[index + 1]
        if nxt.beat_type not in acknowledging:
            missed.append(beat)
    return missed


def analyze_conversation(conversation: Conversation) -> ConversationAnalysis:
    beats = sorted(conversation.beats, key=lambda b: b.order)
    turn_counts: Counter[str] = Counter()
    previous_actor: str | None = None
    for beat in beats:
        if beat.actor_id != previous_actor:
            turn_counts[beat.actor_id] += 1
        previous_actor = beat.actor_id
    repair_counts: Counter[str] = Counter(b.actor_id for b in beats if b.is_repair())
    backchannels: Counter[str] = Counter(b.actor_id for b in beats if b.beat_type == "backchannel")
    overlap_events = [b for b in beats if b.overlap_flag]
    likely_interruptions = [b for b in overlap_events if classify_overlap(conversation, b) == "likely-interruption"]
    enthusiasm_overlaps = [b for b in overlap_events if classify_overlap(conversation, b) == "enthusiasm-or-support"]
    missed_repairs = _missed_repair_invitations(beats)

    second_parts = {b.completed_pair_id for b in beats if b.completed_pair_id is not None and b.is_second_pair_part()}
    first_parts = [b for b in beats if b.is_first_pair_part()]
    unfinished = [b for b in first_parts if b.order not in second_parts]
    completion_rate = 1.0 if not first_parts else (len(first_parts) - len(unfinished)) / len(first_parts)

    listening_labor: Counter[str] = Counter()
    for actor, count in repair_counts.items():
        listening_labor[actor] += count * 2
    for actor, count in backchannels.items():
        listening_labor[actor] += count
    for f in conversation.felt_senses:
        if f.repair_needed:
            listening_labor[f.person_id] += 1

    warnings: list[str] = []
    total_labor = sum(listening_labor.values())
    if total_labor:
        actor, value = listening_labor.most_common(1)[0]
        if value >= 3 and value / total_labor >= 0.6:
            warnings.append(f"Repair/listening labor is concentrated on {actor}.")
    for actor, count in repair_counts.items():
        if count >= 3:
            warnings.append(f"{actor} performed three or more repairs; watch for correction spirals.")
    if len(likely_interruptions) >= 2:
        warnings.append("Multiple overlaps look like interruptions before transition points.")
    if any(f.repair_needed and f.heard_score <= 2 for f in conversation.felt_senses):
        warnings.append("Someone reports not feeling heard and needing repair; pause optimization and invite consent.")
    if missed_repairs:
        warnings.append("A silence, refusal, or topic shift was followed without acknowledgment; it may be a missed repair invitation.")

    return ConversationAnalysis(
        conversation_id=conversation.id,
        turn_counts=dict(turn_counts),
        unfinished_pairs=unfinished,
        repair_counts=dict(repair_counts),
        backchannel_counts=dict(backchannels),
        overlap_events=overlap_events,
        likely_interruptions=likely_interruptions,
        enthusiasm_overlaps=enthusiasm_overlaps,
        missed_repair_invitations=missed_repairs,
        listening_labor=dict(listening_labor),
        completion_rate=completion_rate,
        warnings=warnings,
    )


def suggest_micro_experiments(analysis: ConversationAnalysis) -> list[MicroExperiment]:
    suggestions: list[MicroExperiment] = []
    if analysis.unfinished_pairs:
        suggestions.append(MicroExperiment(
            "unfinished_adjacency_pair",
            "Ask one question, then wait through a full breath before expanding it.",
            "Questions and requests need a second pair part before the topic moves on.",
        ))
    if analysis.likely_interruptions:
        suggestions.append(MicroExperiment(
            "before_boundary_overlap",
            "Try a backchannel-only minute: mm-hm, nod, or 'take your time' without adding a new point.",
            "Overlap before a natural handoff often feels like floor stealing, even when meant as enthusiasm.",
        ))
    if analysis.completion_rate < 0.75:
        suggestions.append(MicroExperiment(
            "low_pair_completion",
            "Name the pair: 'I asked a request; can you give me a yes, no, or later?'",
            "Explicit pair labels make the expected response easier without escalating pressure.",
        ))
    if analysis.missed_repair_invitations:
        suggestions.append(MicroExperiment(
            "missed_repair_invitation",
            "Acknowledge before moving on: 'I hear the no/silence; do you want time, a shorter question, or a restart?'",
            "Dispreferred responses often need acknowledgment before another demand or explanation.",
        ))
    if analysis.listening_labor:
        top = max(analysis.listening_labor, key=analysis.listening_labor.get)
        total = sum(analysis.listening_labor.values())
        if total and analysis.listening_labor[top] / total >= 0.6:
            suggestions.append(MicroExperiment(
                "labor_concentration",
                f"Let someone other than {top} summarize first, while {top} only confirms or corrects.",
                "Conversation repair is healthier when translation and smoothing do not always fall to one person.",
            ))
    if analysis.repair_counts and max(analysis.repair_counts.values()) >= 3:
        suggestions.append(MicroExperiment(
            "correction_spiral",
            "Use a self-repair opener: 'That came out wrong; let me restart' before correcting someone else.",
            "Self-repair usually lands softer than repeated other-repair.",
        ))
    safety = MicroExperiment(
        "safety_boundary",
        "If there are threats, coercion, or fear, stop using format experiments and seek trusted outside support.",
        "Turnwise is not therapy, custody advice, or abuse mediation.",
        "Safety beats conversational optimization.",
    )
    suggestions.append(safety)
    return suggestions[:5] + [safety] if len(suggestions) > 6 else suggestions


def micro_script_library() -> list[MicroExperiment]:
    """Static cards users can try without therapy claims or generated advice."""
    return [
        MicroExperiment("repair_opener", "That came out wrong; let me restart.", "Self-repair lowers defensiveness."),
        MicroExperiment("preference_softening", "I can’t say yes, but I can do a smaller/later version.", "Refusals land better with a path forward."),
        MicroExperiment("one_question", "One question at a time: answer this first, then I’ll ask the next.", "Stacked questions break adjacency pairs."),
        MicroExperiment("wait_silence", "I’m going to wait; you don’t have to answer instantly.", "Silence can be processing, not refusal."),
        MicroExperiment("ack_before_disagree", "I understand the part about __; I disagree about __.", "Acknowledgment before disagreement preserves the pair."),
        MicroExperiment("backchannel_only", "For one minute I’ll only nod or say mm-hm while you finish.", "Support the floor without taking it."),
    ]


def privacy_boundaries() -> dict[str, object]:
    return {
        "local_first": True,
        "audio_recording": False,
        "speech_recognition": False,
        "cloud_sync": False,
        "llm_analysis": False,
        "transcripts_required": False,
        "stores": "structured beats, felt-sense scores, optional user notes only",
    }


def analyze_household(conversations: list[Conversation]) -> dict[str, object]:
    analyses = [analyze_conversation(c) for c in conversations]
    topic_completion: defaultdict[str, list[float]] = defaultdict(list)
    labor: Counter[str] = Counter()
    interruption_topics: Counter[str] = Counter()
    for c, a in zip(conversations, analyses):
        topic_completion[c.topic_label].append(a.completion_rate)
        labor.update(a.listening_labor)
        if a.likely_interruptions:
            interruption_topics[c.topic_label] += len(a.likely_interruptions)
    return {
        "conversation_count": len(conversations),
        "average_completion_by_topic": {k: round(sum(v) / len(v), 3) for k, v in topic_completion.items()},
        "listening_labor": dict(labor),
        "overlap_hotspots": dict(interruption_topics),
        "privacy": privacy_boundaries(),
        "safety": safety_guidance(),
    }


def safety_guidance() -> str:
    return (
        "Turnwise is not couples therapy, abuse mediation, custody advice, or a scoring system. "
        "Do not use it to police children or partners. If threats, coercive control, or fear are present, prioritize safety and trusted human support."
    )
