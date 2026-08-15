"""Context-to-expression and streaming-subtitle helpers."""

from __future__ import annotations

import re

MOODS = (
    "IDLE", "SMILE", "LAUGH", "SAD", "CRY", "ANGRY", "DANCING",
    "HOT", "SYMPATHY", "ASKING", "EMOTIONAL",
)

_MOOD_PATTERNS = {
    "CRY": (r"\b(?:heartbroken|devastating|tragic|passed away|died|grief|crying)\b",),
    "SYMPATHY": (
        r"\b(?:i(?:'m| am) sorry|sorry to hear|understand how|that sounds difficult|frustrat(?:ed|ing)|unfortunately|regret)\b",
        r"\b(?:failed|failure|could not|unable to|problem|issue|error)\b",
    ),
    "ANGRY": (r"\b(?:furious|outrageous|unacceptable|threat|attack|danger|stop immediately|critical warning)\b",),
    "SAD": (
        r"\b(?:sad|bad news|disappoint(?:ed|ing)|lost|loss|miss you|lonely|hurt)\b",
        r"\b(?:not good|isn't good|is not good|can't help|cannot help)\b",
    ),
    "LAUGH": (r"\b(?:haha+|hehe+|lol|funny|hilarious|joke|made me laugh)\b",),
    "DANCING": (r"\b(?:celebrate|celebration|party|victory|we did it|let's dance)\b",),
    "EMOTIONAL": (r"\b(?:love|heart|proud of you|means a lot|deeply moved|thank you so much)\b",),
    "HOT": (r"\b(?:very hot|heat wave|overheating|temperature is high|burning hot)\b",),
    "SMILE": (r"\b(?:success|successful|completed|done|great|excellent|wonderful|good news|congratulations|welcome|hello|hi there|glad|happy|ready)\b",),
}

_MOOD_EMOJI = {
    "CRY": ("\U0001f62d", "\U0001f622"),
    "SYMPATHY": ("\U0001f91d", "\U0001fac2"),
    "ANGRY": ("\U0001f621", "\U0001f620"),
    "SAD": ("\U0001f614", "\U0001f61e", "\U0001f641"),
    "LAUGH": ("\U0001f602", "\U0001f923", "\U0001f606"),
    "DANCING": ("\U0001f389", "\U0001f38a", "\U0001f483", "\U0001f57a"),
    "EMOTIONAL": ("\u2764", "\U0001f496", "\U0001f60d", "\U0001f970"),
    "HOT": ("\U0001f975", "\U0001f525"),
    "SMILE": ("\U0001f600", "\U0001f603", "\U0001f604", "\U0001f60a", "\U0001f44d", "\u2705"),
}


def infer_mood(text: str = "", state: str = "IDLE", muted: bool = False) -> str:
    """Infer a stable avatar mood from spoken content and runtime state."""
    if muted:
        return "IDLE"
    normalized = re.sub(r"\s+", " ", text or "").strip().casefold()
    scores = {mood: 0 for mood in MOODS}
    weights = {
        "CRY": 10, "SYMPATHY": 8, "ANGRY": 9, "SAD": 7,
        "LAUGH": 8, "DANCING": 8, "EMOTIONAL": 7, "HOT": 6, "SMILE": 5,
    }
    for mood, patterns in _MOOD_PATTERNS.items():
        scores[mood] += sum(weights[mood] for pattern in patterns if re.search(pattern, normalized, re.I))
        if any(token in text for token in _MOOD_EMOJI.get(mood, ())):
            scores[mood] += weights[mood]

    if normalized.endswith("?") or re.match(
        r"^(?:what|why|when|where|who|which|how|would|could|shall|should|do you|can you)\b",
        normalized,
    ):
        scores["ASKING"] += 6
    if re.search(r"\b(?:thinking|checking|let me see|let me find|working on it|analyzing|processing)\b", normalized):
        scores["ASKING"] += 4
    best = max(scores, key=scores.get)
    if scores[best] > 0:
        return best
    state = (state or "IDLE").upper()
    if state in ("THINKING", "PROCESSING"):
        return "ASKING"
    if state == "SPEAKING":
        return "SMILE"
    return "IDLE"


def merge_subtitle_text(current: str, incoming: str) -> str:
    """Merge either delta-style or cumulative streaming transcript chunks."""
    current = re.sub(r"\s+", " ", current or "").strip()
    incoming = re.sub(r"\s+", " ", incoming or "").strip()
    if not incoming:
        return current
    if not current or incoming.startswith(current):
        return incoming
    if current.endswith(incoming):
        return current
    max_overlap = min(len(current), len(incoming), 160)
    for size in range(max_overlap, 0, -1):
        if current[-size:].casefold() == incoming[:size].casefold():
            return current + incoming[size:]
    separator = "" if incoming[0] in ",.!?:;)]}" or current[-1] in "([{/" else " "
    return current + separator + incoming


def visible_subtitle(text: str, limit: int = 360) -> str:
    """Keep the newest complete-looking subtitle segment on screen."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    tail = text[-limit:]
    boundary = re.search(r"(?:^|[.!?]\s+)(.+)$", tail)
    return "\u2026" + (boundary.group(1) if boundary else tail.lstrip())
