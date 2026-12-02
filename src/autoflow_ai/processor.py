"""Document cleaning, structured extraction, and AI-assisted classification."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any


CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "finance_invoice": ("invoice", "payment", "amount due", "billing", "tax", "receipt", "remittance"),
    "it_support": ("outage", "server", "api error", "login", "bug", "timeout", "database", "crash"),
    "hr_onboarding": ("onboarding", "offer letter", "resume", "candidate", "interview", "payroll"),
    "operations_procurement": ("vendor", "purchase order", "shipment", "inventory", "contract", "sla"),
}

URGENCY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "high": ("urgent", "critical", "immediately", "asap", "overdue", "outage", "blocked"),
    "medium": ("soon", "follow-up", "review", "pending", "deadline", "request"),
    "low": ("fyi", "archive", "monthly", "summary", "informational"),
}


@dataclass(frozen=True)
class ProcessedDocument:
    """Structured output produced from raw document text."""

    title: str
    cleaned_text: str
    category: str
    urgency: str
    confidence: float
    emails: list[str] = field(default_factory=list)
    amounts: list[str] = field(default_factory=list)
    dates: list[str] = field(default_factory=list)
    action_items: list[str] = field(default_factory=list)
    summary: str = ""
    analysis_mode: str = "local_nlp"

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "cleaned_text": self.cleaned_text,
            "category": self.category,
            "urgency": self.urgency,
            "confidence": self.confidence,
            "emails": self.emails,
            "amounts": self.amounts,
            "dates": self.dates,
            "action_items": self.action_items,
            "summary": self.summary,
            "analysis_mode": self.analysis_mode,
        }


def clean_text(raw_text: str) -> str:
    """Normalize whitespace, strip control artifacts, and standardize line breaks."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Document text cannot be empty.")
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def extract_entities(cleaned_text: str) -> dict[str, list[str]]:
    """Extract emails, currency amounts, dates, and action-oriented sentences."""
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", cleaned_text)))
    amounts = re.findall(r"(?:USD|INR|Rs\.?|\$|€)\s?\d[\d,]*(?:\.\d{1,2})?", cleaned_text, flags=re.IGNORECASE)
    dates = re.findall(
        r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
        r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4})\b",
        cleaned_text,
        flags=re.IGNORECASE,
    )

    action_verbs = ("please", "approve", "review", "resolve", "verify", "send", "update", "investigate", "schedule")
    sentences = re.split(r"(?<=[.!?])\s+|\n+", cleaned_text)
    action_items = [
        s.strip()
        for s in sentences
        if len(s.strip()) > 10 and any(verb in s.lower() for verb in action_verbs)
    ][:5]

    return {
        "emails": emails,
        "amounts": amounts,
        "dates": dates,
        "action_items": action_items,
    }


def _score_keywords(text_lower: str, keyword_map: dict[str, tuple[str, ...]], default_label: str) -> tuple[str, float]:
    best_label = default_label
    best_hits = 0
    total_hits = 0

    for label, terms in keyword_map.items():
        hits = sum(1 for term in terms if term in text_lower)
        total_hits += hits
        if hits > best_hits:
            best_hits = hits
            best_label = label

    if best_hits == 0:
        return default_label, 0.50
    confidence = round(min(0.98, 0.60 + 0.35 * (best_hits / max(1, total_hits))), 2)
    return best_label, confidence


def _try_external_ai_summary(cleaned_text: str) -> dict[str, str] | None:
    """Optional AI API enrichment via OpenAI-compatible endpoint if OPENAI_API_KEY is configured."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None

    endpoint = os.environ.get("AUTOFLOW_AI_ENDPOINT", "https://api.openai.com/v1/chat/completions")
    model = os.environ.get("AUTOFLOW_AI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Summarize the business document in 2 concise sentences and return JSON with key 'summary'.",
            },
            {"role": "user", "content": cleaned_text[:3000]},
        ],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        if isinstance(parsed, dict) and parsed.get("summary"):
            return {"summary": str(parsed["summary"]).strip()}
    except (urllib.error.URLError, KeyError, ValueError, TimeoutError):
        return None
    return None


def _local_summary(cleaned_text: str, category: str, urgency: str) -> str:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", cleaned_text) if s.strip()]
    lead = " ".join(sentences[:2])
    if len(lead) > 220:
        lead = lead[:217].rstrip() + "..."
    return f"[{category} | urgency={urgency}] {lead}"


def process_document(title: str, raw_text: str, use_external_ai: bool = True) -> ProcessedDocument:
    """Clean raw text, extract structured fields, classify intent, and generate a summary."""
    if not title or not title.strip():
        raise ValueError("Document title cannot be empty.")

    cleaned = clean_text(raw_text)
    lower = cleaned.lower()
    entities = extract_entities(cleaned)
    category, cat_conf = _score_keywords(lower, CATEGORY_KEYWORDS, "general_operations")
    urgency, _ = _score_keywords(lower, URGENCY_KEYWORDS, "medium")

    ai_result = _try_external_ai_summary(cleaned) if use_external_ai else None
    if ai_result:
        summary = ai_result["summary"]
        mode = "external_ai_api"
    else:
        summary = _local_summary(cleaned, category, urgency)
        mode = "local_nlp"

    return ProcessedDocument(
        title=title.strip(),
        cleaned_text=cleaned,
        category=category,
        urgency=urgency,
        confidence=cat_conf,
        emails=entities["emails"],
        amounts=entities["amounts"],
        dates=entities["dates"],
        action_items=entities["action_items"],
        summary=summary,
        analysis_mode=mode,
    )
