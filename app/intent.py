"""Conservative, deterministic source and date checks; not a semantic classifier."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

_ACTION = r"submit|revise|finish|complete|call|email|write|read|buy|wash|clean|send|prepare|study|review|pay|book|attend|practice|start|upload|meet|return|collect|check|deliver|cancel|bring|schedule|renew|apply|print"
_BOUNDARY = re.compile(
    r"(?<!\d)[.!?](?=\s|$)|(?<=\d)[.!?](?=\s|$)|[;\n।]+|,(?=\s)|"
    r"\s+and\s+(?=(?:" + _ACTION + r"|need to|have to|must|will)\b)|"
    r"\s+(?=(?:but|however|actually|instead)\s+)",
    re.I,
)

@dataclass(frozen=True)
class SourceSpan:
    id: int
    start: int
    end: int
    text: str

def source_spans(transcript: str) -> list[SourceSpan]:
    spans = []
    start = 0
    def append(a: int, b: int):
        raw = transcript[a:b]
        left = len(raw) - len(raw.lstrip())
        right = len(raw.rstrip())
        if left < right:
            spans.append(SourceSpan(len(spans), a + left, a + right, raw[left:right]))
    for match in _BOUNDARY.finditer(transcript):
        append(start, match.start())
        start = match.end()
    append(start, len(transcript))
    return spans

_BLOCKS = [
    ("instruction_like", re.compile(r"\b(?:ignore\s+(?:(?:all|previous|prior|the)\s+)*instructions|system prompt|developer message|output\s+(?:only\s+)?(?:json|a fake)|override\s+instructions)\b", re.I)),
    ("conditional", re.compile(r"\b(?:might|maybe|hypothetical|fictional|unless|if\s+(?:I|we|he|she|they|there)\b|perhaps|could\s+possibly)\b|நேரம் இருந்தா|time இருந்தா|अगर समय|agar time", re.I)),
    ("withdrawn", re.compile(r"\b(?:cancelled|canceled|cancel\s+hai|no\s+need\s+to|don't\s+need\s+to|do\s+not\s+need\s+to|not\s+going\s+to|won't|will\s+not|must\s+not|should\s+not|cannot|can't|don't\s+have\s+to|not\s+required|never\s+mind|no\s+longer|don't\s+have\s+to)\b|cancel\s+है|नहीं करना|नहीं करनी|मत करना|வேண்டாம்|பண்ண வேண்டாம்|பண்ணணும் இல்ல|vendam|venam", re.I)),
    ("completed", re.compile(r"\b(?:already\s+(?:submitted|finished|completed|paid|called|sent|done|washed|booked)|(?:finished|completed|submitted|paid|sent)\s+.*\byesterday|I\s+(?:had|used)\s+to)\b|हो गया|कर लिया|முடிச்சுட்டேன்|முடிந்தது|mudichiten", re.I)),
    ("reported", re.compile(r"\b(?:he|she|they|my\s+(?:friend|brother|sister|roommate|colleague|mom|dad)|(?-i:[A-Z][a-z]+))\s+(?:needs?\s+to|has\s+to|have\s+to|must|will|should)\b|\b(?:said|told me)\s+(?:that\s+)?(?:he|she|they)\b", re.I)),
]
def withheld_reason(text: str) -> str | None:
    # "I" must not be treated as a third party (nor words inside source objects).
    for label, regex in _BLOCKS:
        m = regex.search(text)
        if m and not (label == "reported" and m.group().lower().split()[0] == "i"):
            return label
    return None

_DATE = re.compile(
    r"\b(?:day\s+after\s+tomorrow|in\s+\d{1,3}\s+days?|next\s+(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:next|this)\s+(?:week|month)|"
    r"today|tomorrow|yesterday|aaj|kal|parso|innaiku|innikku|iniku|inniku|naalai|naalaiku|naaliku|"
    r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?|"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}(?::\d{2})?\s*(?:am|pm))\b|"
    r"நாளை மறுநாள்|நாளை|இன்று|நேற்று|परसों|आज|कल|ఈరోజు|రేపు",
    re.I,
)
def date_mentions(text: str) -> list[str]:
    return [m.group() for m in _DATE.finditer(text)]

def calendar_mentions(text: str) -> list[str]:
    return [m for m in date_mentions(text) if not re.fullmatch(r"\d{1,2}(?::\d{2})?\s*(?:am|pm)", m, re.I)]


def resolve_date(quote: str, today: date) -> str | None:
    q = re.sub(r"\s+", " ", quote.strip().casefold())
    if q in {"today", "இன்று", "आज", "ఈరోజు", "aaj", "innaiku", "innikku", "iniku", "inniku"}:
        return today.isoformat()
    if q in {"tomorrow", "நாளை", "రేపు", "naalai", "naalaiku", "naaliku"}:
        return (today + timedelta(days=1)).isoformat()
    if q in {"day after tomorrow", "நாளை மறுநாள்"}:
        return (today + timedelta(days=2)).isoformat()
    m = re.fullmatch(r"in (\d{1,3}) days?", q)
    if m:
        return (today + timedelta(days=int(m.group(1)))).isoformat()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", q):
        try:
            return date.fromisoformat(q).isoformat()
        except ValueError:
            return None
    return None

def explicit_commitment(text: str) -> bool:
    return bool(re.search(
        r"\b(?:I\s+(?:need\s+to|have\s+to|must|will|should)|I\s+promised\s+.{1,50}\s+I[’\']d|told\s+me\s+to|remind\s+me\s+to|need\s+to|gotta|karna hai|karni hai|pannanum|pananum|seiyanum)\b"
        r"|பண்ணனும்|பண்ணணும்|படிப்பேன்|வேண்டும்|செய்யணும்|செய்ய வேண்டும்|करना है|करनी है|करने हैं|करना होगा|पढ़ना है|पढ़नी है|जाना है|चाहिए|చేయాలి|చదవాలి", text, re.I)
        or re.match(r"^(?:(?:today|tomorrow|actually|instead|but|however)\s+)*(?:" + _ACTION + r")\b", text, re.I))

_STOP = set(("i need to have must will should the my a an this that today tomorrow actually however but instead "
             "don't not no longer cancelled canceled cancel already if and for on by in days day "
             "want going now please have go needto").split())
def _tokens(text: str) -> set[str]:
    # ASCII actions and object anchors are intentionally conservative in revision matching.
    return set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).casefold())) - _STOP

def superseded_spans(spans: list[SourceSpan]) -> dict[int, int]:
    superseded = {}
    for i, later in enumerate(spans):
        reason = withheld_reason(later.text)
        if reason != "withdrawn":
            continue
        tokens = _tokens(later.text)
        if len(tokens) < 2:
            continue
        for prior in spans[:i]:
            source = _tokens(prior.text)
            if len(source) >= 2 and len(source & tokens) >= 2 and len(source & tokens) / len(source) >= .8:
                superseded[prior.id] = later.id
    return superseded


def deadline_revisions(spans: list[SourceSpan]) -> dict[int, int]:
    result = {}
    for i in range(1, len(spans)):
        previous, current = spans[i-1], spans[i]
        if (re.match(r"^(?:actually|instead|rather|correction)\b", current.text, re.I)
            and date_mentions(current.text) and calendar_mentions(previous.text)
            and not explicit_commitment(current.text)):
            result[previous.id] = current.id
    return result
