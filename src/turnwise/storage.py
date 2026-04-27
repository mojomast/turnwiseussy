from __future__ import annotations

import json
from pathlib import Path
from .models import Beat, Conversation, FeltSense, Group, Person


class JsonStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = {"groups": {}, "people": {}, "conversations": {}}
        if self.path.exists():
            self.data = json.loads(self.path.read_text())

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True))

    def put_group(self, group: Group) -> None:
        self.data["groups"][group.id] = group.__dict__
        self.save()

    def put_person(self, person: Person) -> None:
        self.data["people"][person.id] = person.__dict__
        self.save()

    def put_conversation(self, conversation: Conversation) -> None:
        obj = {
            "id": conversation.id,
            "group_id": conversation.group_id,
            "conversation_type": conversation.conversation_type,
            "topic_label": conversation.topic_label,
            "duration_bucket": conversation.duration_bucket,
            "date": conversation.date,
            "optional_notes": conversation.optional_notes,
            "beats": [b.__dict__ for b in conversation.beats],
            "felt_senses": [f.__dict__ for f in conversation.felt_senses],
        }
        self.data["conversations"][conversation.id] = obj
        self.save()

    def conversations(self) -> list[Conversation]:
        out = []
        for obj in self.data.get("conversations", {}).values():
            c = Conversation(
                id=obj["id"], group_id=obj["group_id"], conversation_type=obj["conversation_type"],
                topic_label=obj["topic_label"], duration_bucket=obj.get("duration_bucket", "15-30m"),
                date=obj.get("date", ""), optional_notes=obj.get("optional_notes", ""),
            )
            c.beats = [Beat(**b) for b in obj.get("beats", [])]
            c.felt_senses = [FeltSense(**f) for f in obj.get("felt_senses", [])]
            out.append(c)
        return out
