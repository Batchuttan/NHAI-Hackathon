from typing import Any, Dict, Optional

import httpx

from app.config import get_settings
from app.utils.logging import logger

settings = get_settings()

SYSTEM_PROMPT = (
    "You are an NHAI DPR review assistant. Summarize ONLY the provided extracted evidence "
    "and retrieved authorized reference excerpts. NEVER invent IRC clauses, MoRTH sections, "
    "or NHAI circular numbers. If no reference requirement is provided, state explicitly that "
    "reference verification requires expert review."
)


def generate_grounded_explanation(
    finding_data: Dict[str, Any],
    reference_citation: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generate a concise, grounded explanation for a finding.
    Uses configured LLM (OpenAI or Gemini) only if API key is present; otherwise
    uses deterministic evidence-based synthesis without hallucination.
    """
    deterministic_summary = (
        f"Deterministic extraction compared {finding_data['source_document_name']} "
        f"(Page {finding_data.get('source_page') or 'N/A'}: '{finding_data.get('source_value', '')}')"
    )
    if finding_data.get("related_document_name"):
        deterministic_summary += (
            f" against {finding_data['related_document_name']} "
            f"(Page {finding_data.get('related_page') or 'N/A'}: '{finding_data.get('related_value', '')}')."
        )
    else:
        deterministic_summary += "."

    if finding_data.get("difference_summary"):
        deterministic_summary += f" Observed delta: {finding_data['difference_summary']}."

    if reference_citation:
        deterministic_summary += (
            f" Grounded reference match: {reference_citation['document_code']} "
            f"({reference_citation['section']}, Page {reference_citation['page_number']})."
        )
    else:
        deterministic_summary += " No uploaded technical reference clause matched; expert verification required."

    provider = (settings.LLM_PROVIDER or "none").lower()
    if provider == "openai" and settings.OPENAI_API_KEY:
        llm_text = _call_openai(finding_data, reference_citation)
        if llm_text:
            return llm_text
    elif provider == "gemini" and settings.GEMINI_API_KEY:
        llm_text = _call_gemini(finding_data, reference_citation)
        if llm_text:
            return llm_text

    return deterministic_summary


def _build_user_prompt(finding_data: Dict[str, Any], ref: Optional[Dict[str, Any]]) -> str:
    ev_texts = "\n".join(
        f"- [{ev['role']}] {ev['document_name']} p.{ev.get('page_number')}: {ev['extracted_text'][:220]}"
        for ev in finding_data.get("evidences", [])
    )
    ref_txt = (
        f"{ref['document_code']} ({ref['section']}, p.{ref['page_number']}): {ref['excerpt'][:250]}"
        if ref
        else "NONE UPLOADED — state that reference requirement is unavailable."
    )
    return (
        f"Finding: {finding_data['title']}\n"
        f"Category: {finding_data['category']}\n"
        f"Delta: {finding_data.get('difference_summary', 'N/A')}\n"
        f"Evidence:\n{ev_texts}\n"
        f"Authorized Reference:\n{ref_txt}\n"
        f"Write 2 concise sentences explaining why this matters for NHAI appraisal and what the expert should verify."
    )


def _call_openai(finding_data: Dict[str, Any], ref: Optional[Dict[str, Any]]) -> Optional[str]:
    try:
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": settings.OPENAI_MODEL,
                "temperature": 0.1,
                "max_tokens": 180,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _build_user_prompt(finding_data, ref)},
                ],
            },
            timeout=12.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        logger.warning(f"OpenAI explanation fallback to deterministic mode: {exc}")
        return None


def _call_gemini(finding_data: Dict[str, Any], ref: Optional[Dict[str, Any]]) -> Optional[str]:
    try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
        )
        resp = httpx.post(
            url,
            json={
                "contents": [
                    {"parts": [{"text": f"{SYSTEM_PROMPT}\n\n{_build_user_prompt(finding_data, ref)}"}]}
                ],
                "generationConfig": {"temperature": 0.1, "maxOutputTokens": 180},
            },
            timeout=12.0,
        )
        resp.raise_for_status()
        candidates = resp.json().get("candidates", [])
        if candidates:
            return candidates[0]["content"]["parts"][0]["text"].strip()
    except Exception as exc:
        logger.warning(f"Gemini explanation fallback to deterministic mode: {exc}")
    return None
