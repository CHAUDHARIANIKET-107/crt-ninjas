"""Advanced NLP for legal text: segment a regulation into clauses and classify
each one using Gemini. This is the "relevant section identification" stage.
"""
import logging
from typing import Any

from services import vertex

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a senior regulatory-compliance analyst for a global bank. You read "
    "primary regulatory texts (laws, directives, technical standards, supervisory "
    "guidance) and extract structured, factual metadata. You never invent "
    "requirements that are not present in the text."
)

_ANALYSIS_PROMPT = """Analyse the following regulatory document.

Return a JSON object with this exact schema:
{{
  "title": string,                      // concise official title if inferable
  "summary": string,                    // 2-3 sentence plain-English summary
  "issuing_body": string,               // e.g. "European Commission", "FCA", "SEC"
  "jurisdiction": string,               // e.g. "EU", "UK", "US", "Global"
  "effective_date": string,             // ISO date or "" if not stated
  "regulation_type": string,            // e.g. "Directive", "Regulation", "Guidance"
  "topics": [string],                   // key subject areas (e.g. "AML", "Capital", "Data Privacy")
  "sections": [
    {{
      "heading": string,                // clause/article heading or short label
      "text": string,                   // the clause text (trimmed, <= 800 chars)
      "is_obligation": boolean,         // true if it imposes a requirement on firms
      "topic": string,                  // primary topic of this clause
      "obligation_summary": string      // one-line summary of what firms must do ("" if none)
    }}
  ]
}}

Rules:
- Split the document into 4-15 coherent sections/clauses.
- Set is_obligation=true only for clauses that create a duty, prohibition or requirement.
- Keep every field factual and grounded strictly in the source text.

DOCUMENT:
---
{document}
---
"""


def analyze_regulation(text: str) -> dict[str, Any]:
    """Run Gemini legal-text analysis and normalise the result."""
    # Cap extremely long inputs to keep within model context / cost budget.
    doc = text[:60000]
    prompt = _ANALYSIS_PROMPT.format(document=doc)
    result = vertex.generate_json(prompt, system_instruction=_SYSTEM)

    result.setdefault("sections", [])
    normalized_sections = []
    for i, section in enumerate(result.get("sections", [])):
        if not isinstance(section, dict):
            continue
        normalized_sections.append({
            "order": i,
            "heading": str(section.get("heading", f"Section {i + 1}")).strip(),
            "text": str(section.get("text", "")).strip(),
            "is_obligation": bool(section.get("is_obligation", False)),
            "topic": str(section.get("topic", "")).strip(),
            "obligation_summary": str(section.get("obligation_summary", "")).strip(),
        })
    result["sections"] = normalized_sections
    result.setdefault("topics", [])
    for field in ("title", "summary", "issuing_body", "jurisdiction",
                  "effective_date", "regulation_type"):
        result.setdefault(field, "")
    return result
