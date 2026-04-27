from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

QUESTION_TYPES = {"question", "request", "invitation", "apology", "check-in"}
RESPONSE_TYPES = {"answer", "acceptance", "refusal", "acknowledgment", "repair", "backchannel"}
REPAIR_TYPES = {"self-repair", "other-repair", "repair", "clarification", "restart"}
DISPREFERRED_TYPES = {"refusal", "silence", "topic-shift", "hedge"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Group:
    id: str
    name: str
    privacy_mode: str = "local-only"
    created_at: str = field(default_factory=now_iso)


@dataclass
class Person:
    id: str
    display_name: str
    role_label: str = "member"
    consent_flag: bool = True


@dataclass
class Beat:
    order: int
    actor_id: str
    beat_type: str
    target_id: Optional[str] = None
    completed_pair_id: Optional[int] = None
    overlap_flag: bool = False
    repair_flag: bool = False
    transition_timing: str = "at-boundary"  # before-boundary, at-boundary, after-boundary
    note: str = ""

    def is_first_pair_part(self) -> bool:
        return self.beat_type in QUESTION_TYPES

    def is_second_pair_part(self) -> bool:
        return self.beat_type in RESPONSE_TYPES

    def is_repair(self) -> bool:
        return self.repair_flag or self.beat_type in REPAIR_TYPES


@dataclass
class FeltSense:
    person_id: str
    heard_score: int = 3
    rushed_score: int = 0
    confusion_score: int = 0
    repair_needed: bool = False

    def __post_init__(self) -> None:
        for field_name in ("heard_score", "rushed_score", "confusion_score"):
            value = getattr(self, field_name)
            if value < 0 or value > 5:
                raise ValueError(f"{field_name} must be between 0 and 5")


@dataclass
class Conversation:
    id: str
    group_id: str
    conversation_type: str
    topic_label: str
    duration_bucket: str = "15-30m"
    date: str = field(default_factory=now_iso)
    optional_notes: str = ""
    beats: list[Beat] = field(default_factory=list)
    felt_senses: list[FeltSense] = field(default_factory=list)

    def add_beat(self, beat: Beat) -> None:
        self.beats.append(beat)
        self.beats.sort(key=lambda b: b.order)

    def add_felt_sense(self, sense: FeltSense) -> None:
        self.felt_senses.append(sense)


@dataclass
class ConversationAnalysis:
    conversation_id: str
    turn_counts: dict[str, int]
    unfinished_pairs: list[Beat]
    repair_counts: dict[str, int]
    backchannel_counts: dict[str, int]
    overlap_events: list[Beat]
    likely_interruptions: list[Beat]
    enthusiasm_overlaps: list[Beat]
    missed_repair_invitations: list[Beat]
    listening_labor: dict[str, int]
    completion_rate: float
    warnings: list[str]

    @property
    def needs_repair_invitation(self) -> bool:
        return bool(self.unfinished_pairs or self.likely_interruptions or self.warnings)
