# Turnwise

Turnwise is a local-first Python TUI for families, roommates, co-parents, and close groups who want to understand the micro-structure of everyday conversations without recording audio or storing transcripts. It translates conversation analysis concepts—turns, adjacency pairs, overlap, repair, backchannels, and listening labor—into practical repair opportunities and one small micro-experiment for the next conversation.

## What it does

- Logs privacy-preserving interaction beats instead of transcripts.
- Detects unfinished question/request/answer pairs.
- Distinguishes likely interruptions from friendly backchannel overlap.
- Shows who is carrying repair and listening labor.
- Suggests non-therapeutic format experiments such as “one question at a time” or “wait through silence.”
- Includes explicit safety boundaries: it is not therapy, abuse mediation, custody advice, or a tool for policing speech.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

## Usage

```bash
turnwise sample
turnwise export-sample
turnwise --store .turnwise/turns.json add-sample
turnwise --store .turnwise/turns.json dashboard
turnwise --store .turnwise/turns.json dashboard --json
turnwise scripts
turnwise privacy
turnwise safety
```

You can also run it as a module:

```bash
PYTHONPATH=src python3 -m turnwise sample
```

## Architecture

- `turnwise.models` defines groups, people, conversations, beats, and felt-sense checks.
- `turnwise.engine` contains the rule engine for adjacency-pair completion, overlap classification, repair labor, household summaries, and micro-experiment cards.
- `turnwise.storage` provides a simple JSON store for local-only data.
- `turnwise.app` renders a Rich-powered terminal dashboard and CLI/TUI entry point.

## Test

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .[dev]
pytest tests/ -q
```

## Privacy and safety

Turnwise intentionally avoids microphones, speech recognition, cloud sync, LLM transcript analysis, therapy claims, and hidden sentiment scoring. If threats, coercion, fear, or unsafe dynamics are present, stop using conversation-format experiments and seek trusted outside support.

Turnwise is also not a calendar, chore tracker, voting system, meeting recorder, or couples-therapy chatbot. It is a local terminal/TUI tool for structured beat notes and conversation-repair practice.
