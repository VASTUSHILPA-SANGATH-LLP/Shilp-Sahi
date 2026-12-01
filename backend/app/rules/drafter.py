import re
import uuid
from typing import Any

# Requirement cue patterns for prose-only clauses (ordered from strongest numeric comparison to general modal)
PROSE_OPERATOR_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bno\s+.*?\b(?:shall|should)\s+be\s+less\s+than\b|\b(?:shall|should)\s+(?:be\s+)?not\s+less\s+than\b|\bnot\s+less\s+than\b|\bminimum\b|\bat\s+least\b", re.I), ">="),
    (re.compile(r"\b(?:shall|should)\s+not\s+exceed\b|\bnot\s+more\s+than\b|\bmaximum\b|\bnot\s+exceed\b", re.I), "<="),
    (re.compile(r"\b(?:should\s+not|shall\s+not)\b", re.I), "present"),
    (re.compile(r"\b(?:shall|should)\b", re.I), "present"),
]


def extract_prose_requirement_cue(text: str, has_table: bool, has_figure: bool) -> dict[str, Any]:
    """Identify requirement operator cues from clean prose only.

    Never parses numbers from table/figure clauses and never invents/enters thresholds.
    """
    if has_table or has_figure:
        return {
            "operator": ">=",
            "matched_sentence": "",
            "notes": "Value is in a table or figure: enter manually from the page image.",
        }

    # Strip placeholder tokens defensively before scanning prose
    prose = re.sub(r"\[(?:Table|Figure):[^\]]*\]", "", text).strip()
    sentences = [re.sub(r"\s+", " ", s).strip() for s in re.split(r"(?<=[.;])\s+", prose) if s.strip()]

    # Priority scan: match stronger numeric comparison cues (>= / <=) across all sentences before generic modals
    for pat, op in PROSE_OPERATOR_PATTERNS:
        for sent in sentences:
            if pat.search(sent):
                clean_sent = sent[:360]
                return {
                    "operator": op,
                    "matched_sentence": clean_sent,
                    "notes": f"Drafted from prose requirement ({op} candidate; verify and enter threshold from page image): {clean_sent}",
                }

    return {
        "operator": ">=",
        "matched_sentence": "",
        "notes": f"Drafted from prose clause (verify and enter threshold from page image): {prose[:320]}",
    }


def build_draft_rule_from_clause(clause: dict[str, Any]) -> dict[str, Any]:
    """Build an unapproved DRAFT rule payload with threshold=None."""
    clause_no = str(clause["clause_no"])
    slug = re.sub(r"[^A-Za-z0-9]+", "_", clause_no).strip("_")
    rule_id = f"DRAFT_{slug}_{uuid.uuid4().hex[:6].upper()}"
    heading = (clause.get("heading") or "").strip()
    title = heading or f"Draft requirement from Clause {clause_no}"

    has_table = bool(clause.get("has_table"))
    has_figure = bool(clause.get("has_figure"))
    cue = extract_prose_requirement_cue(clause.get("text") or "", has_table, has_figure)

    source_obj = {
        "source_type": "NBC_2026",
        "volume": clause.get("volume") or "",
        "part": clause.get("part") or "",
        "section": clause.get("section") or "",
        "clause": clause_no,
        "page": int(clause["page_num"]),
        "has_table": has_table,
        "has_figure": has_figure,
    }

    return {
        "rule_id": rule_id,
        "title": title[:180],
        "source": source_obj,
        "applies_if": [],
        "target": {"entity": "building", "filter": []},
        "parameter": "tbd_parameter",
        "operator": cue["operator"],
        "threshold": None,
        "unit": None,
        "severity": "Major",
        "check_type": "visual_table" if (has_table or has_figure) else "numeric",
        "needs_human_review": True,
        "status": "DRAFT",
        "notes": cue["notes"],
    }
