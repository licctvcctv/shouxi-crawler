from __future__ import annotations

import re


ALLOWED_BUCKETS = frozenset(
    [f"MS{score}" for score in range(60, 71)]
    + ["UNCD", "AU58", "AU55", "AU53", "AU50", "AUD", "XF45", "XF40", "XFD", "VF35", "VF30"]
)
DETAIL_RE = re.compile(r"\b(UNC|AU|XF|VF)\s*DETAILS?", re.I)
NUMERIC_GRADE_RE = re.compile(r"\b(MS|AU|XF|VF)\s*(\d{2})\b", re.I)


def clean_text(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def normalize_grade_text(*parts: object) -> str:
    return clean_text(" ".join(clean_text(part) for part in parts if clean_text(part))).replace("-", " ").upper()


def bucket_from_grade(
    level: object,
    score: object,
    text: object = "",
    *,
    include_vf_details: bool = False,
) -> str | None:
    haystack = normalize_grade_text(level, score, text)
    details = DETAIL_RE.search(haystack)
    if details:
        prefix = details.group(1).upper()
        if prefix == "VF" and not include_vf_details:
            return None
        bucket = "UNCD" if prefix == "UNC" else f"{prefix}D"
        return bucket if bucket in ALLOWED_BUCKETS or include_vf_details else None

    numeric = NUMERIC_GRADE_RE.search(haystack)
    if not numeric:
        return None
    bucket = f"{numeric.group(1).upper()}{numeric.group(2)}"
    return bucket if bucket in ALLOWED_BUCKETS else None


def grade_text_from_parts(level: object, score: object, text: object = "", *, include_vf_details: bool = False) -> str | None:
    bucket = bucket_from_grade(level, score, text, include_vf_details=include_vf_details)
    if bucket in {"UNCD", "AUD", "XFD", "VFD"}:
        return {
            "UNCD": "UNC Details",
            "AUD": "AU Details",
            "XFD": "XF Details",
            "VFD": "VF Details",
        }[bucket]
    return bucket
