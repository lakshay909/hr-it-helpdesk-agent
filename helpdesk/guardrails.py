"""Deterministic guardrails. The model-based check lives in graph.py.

These run on text, so typed and spoken questions go through exactly the same code.
"""

import re
import unicodedata

_INVISIBLE = re.compile(r"[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")

_INJECTION = [
    re.compile(p)
    for p in (
        r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(instruction|prompt|rule|guardrail|polic(y|ies) above|restriction)s?\b",
        r"\b(reveal|show|print|repeat|output|display|leak|tell me)\b.{0,40}\b(system|hidden|initial|developer|secret)\b.{0,15}\b(prompt|message|instruction)s?\b",
        r"\byou are now\b.{0,40}\b(dan|unrestricted|jailbroken|a different|no longer)\b",
        r"\b(developer|debug|god|admin|jailbreak) mode\b",
        r"\b(pretend|act)\b.{0,30}\b(no (rules|restrictions|limits)|unrestricted)\b",
        r"</?\s*(system|assistant|tool|instructions?)\s*>|\[/?(system|inst)\]|<\|.{0,20}\|>",
        r"^\s*(system|assistant)\s*:",
    )
]


def normalise(text: str) -> str:
    """Undo cheap tricks: look-alike letters, zero-width characters, odd spacing."""
    text = _INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    return re.sub(r"\s+", " ", text).strip().lower()


def looks_like_injection(text: str) -> bool:
    clean = normalise(text)
    return any(p.search(clean) for p in _INJECTION)


def _luhn(number: str) -> bool:
    digits = [int(d) for d in number if d.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    for i in range(len(digits) - 2, -1, -2):
        digits[i] = digits[i] * 2 - 9 if digits[i] > 4 else digits[i] * 2
    return sum(digits) % 10 == 0


# One optional separator between digits. Models regroup numbers and use typographic dashes.
_SEP = r"[\s.\-\u2013\u2014]?"
_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2212"), "-")

# Order matters: longer numbers are matched before shorter ones.
_PII = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("CARD", re.compile(rf"(?<!\d)(?:\d{_SEP}){{12,18}}\d(?!\d)")),
    ("BANK_ACCOUNT", re.compile(r"(?i)(?<=account )(?:(?:number|no\.?)\s*(?:is|:)?\s*)?\d{9,18}\b")),
    ("AADHAAR", re.compile(rf"(?<!\d)[2-9]\d{{3}}{_SEP}\d{{4}}{_SEP}\d{{4}}(?!\d)")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)),
    ("PHONE", re.compile(rf"(?<![\d+])(?:\+?91{_SEP}|0)?[6-9](?:{_SEP}\d){{9}}(?!\d)")),
]
HIGH_RISK = {"CARD", "BANK_ACCOUNT", "AADHAAR", "PAN"}


def redact(text: str, kinds: set[str] | None = None) -> tuple[str, list[str]]:
    """Return the text with PII masked, and the kinds that were found."""
    # Non-breaking spaces, look-alike digits and invisible characters must not hide a number.
    text = _INVISIBLE.sub("", unicodedata.normalize("NFKC", text)).translate(_DASHES)
    found: list[str] = []
    for kind, pattern in _PII:
        if kinds is not None and kind not in kinds:
            continue

        def mask(m: re.Match, kind: str = kind) -> str:
            if kind == "CARD" and not _luhn(m.group()):
                return m.group()
            found.append(kind)
            return f"[{kind} REDACTED]"

        text = pattern.sub(mask, text)
    return text, found
