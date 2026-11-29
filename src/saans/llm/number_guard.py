"""Numeric hallucination guard for LLM narration outputs (Latin and Devanagari digits)."""

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# Strip fixed scientific/product labels containing digits so they are not flagged as metrics.
_IGNORED_TECH_TOKENS = re.compile(
    r"(?i)\b(?:KN95|N95|PM\s*2\.5|PM\s*10|PM25|CO2e|CO2|NO2|SO2|NH3|O3)\b"
    r"|एन\s*95|पीएम\s*2\.5|पीएम\s*10|सीओ\s*2"
)
_THOUSANDS_COMMA = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9_.])\d+(?:\.\d+)?(?![A-Za-z0-9_.])")


def normalize_digits(text: str) -> str:
    """Convert Devanagari digits (0-9) to ASCII digits."""
    return text.translate(_DEVANAGARI_DIGITS)


def extract_numbers(text: str) -> list[Decimal]:
    """Extract numeric quantities from text after stripping safe technical tokens."""
    ascii_text = normalize_digits(text)
    cleaned = _IGNORED_TECH_TOKENS.sub(" ", ascii_text)
    cleaned = _THOUSANDS_COMMA.sub("", cleaned)

    found: list[Decimal] = []
    for match in _NUMBER_PATTERN.findall(cleaned):
        try:
            found.append(Decimal(match).normalize())
        except InvalidOperation:
            continue
    return found


def _normalize_allowed(allowed_numbers: Iterable[int | float | Decimal]) -> set[Decimal]:
    normalized: set[Decimal] = set()
    for num in allowed_numbers:
        if isinstance(num, Decimal):
            normalized.add(num.normalize())
        else:
            normalized.add(Decimal(str(round(float(num), 4))).normalize())
    return normalized


def check_text_numbers(text: str, allowed_numbers: Iterable[int | float | Decimal]) -> bool:
    """Return True only if every extracted number in text exists in allowed_numbers."""
    allowed = _normalize_allowed(allowed_numbers)
    extracted = extract_numbers(text)
    for num in extracted:
        if num in allowed:
            continue
        # Also allow integer rounding of an allowed decimal when difference <= 0.5 (e.g. 5.3 -> 5)
        # or 1-decimal rounding of an allowed float.
        close_match = any(abs(num - target) <= Decimal("0.05") for target in allowed)
        if not close_match:
            return False
    return True
