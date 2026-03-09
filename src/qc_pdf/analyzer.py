from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from statistics import median
from typing import Any


PAGE_NUM_RE = re.compile(r"\b\d{1,4}\b")
TOC_LINE_RE = re.compile(r"^(?P<title>.+?)\s*\.{2,}\s*(?P<page>\d{1,4})\s*$")


@dataclass
class PageFeatures:
    page_index: int
    word_count: int
    line_count: int
    char_count: int
    avg_word_len: float
    digit_ratio: float
    punct_ratio: float
    whitespace_ratio: float


@dataclass
class Issue:
    issue_type: str
    severity: str
    message: str
    page: int | None = None
    details: dict[str, Any] | None = None


def _safe_extract_text(page: Any) -> str:
    text = page.extract_text() or ""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _extract_page_number_candidate(text: str) -> int | None:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    candidates = lines[:2] + lines[-2:]
    for line in candidates:
        if line.isdigit():
            return int(line)
        match = PAGE_NUM_RE.search(line)
        if match and len(line) <= 18:
            return int(match.group())
    return None


def _build_features(text: str, page_index: int) -> PageFeatures:
    words = re.findall(r"\b\w+\b", text)
    chars = len(text)
    lines = [ln for ln in text.splitlines() if ln.strip()]

    digits = sum(ch.isdigit() for ch in text)
    punct = sum(ch in r".,;:!?()[]{}\"'/-_" for ch in text)
    whitespace = sum(ch.isspace() for ch in text)

    return PageFeatures(
        page_index=page_index,
        word_count=len(words),
        line_count=len(lines),
        char_count=chars,
        avg_word_len=(sum(len(w) for w in words) / len(words)) if words else 0.0,
        digit_ratio=(digits / chars) if chars else 0.0,
        punct_ratio=(punct / chars) if chars else 0.0,
        whitespace_ratio=(whitespace / chars) if chars else 0.0,
    )


def _detect_widow_orphan(text: str) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) < 3:
        return False
    return len(lines[0].split()) <= 2 or len(lines[-1].split()) <= 2


def _parse_toc_entries(pages_text: list[str]) -> list[tuple[str, int]]:
    toc_entries: list[tuple[str, int]] = []
    for text in pages_text[: min(20, len(pages_text))]:
        if "contents" not in text.lower() and "table of contents" not in text.lower():
            continue
        for raw in text.splitlines():
            match = TOC_LINE_RE.match(raw.strip())
            if match:
                toc_entries.append((match.group("title").strip().lower(), int(match.group("page"))))
    return toc_entries


def _check_toc_consistency(toc_entries: list[tuple[str, int]], pages_text: list[str]) -> list[Issue]:
    issues: list[Issue] = []
    searchable_pages = [txt.lower() for txt in pages_text]
    for title, expected_page in toc_entries:
        if expected_page <= 0 or expected_page > len(searchable_pages):
            issues.append(Issue("toc_page_out_of_range", "warning", f"TOC entry '{title}' points to out-of-range page {expected_page}."))
            continue
        if title[:20] not in searchable_pages[expected_page - 1]:
            found_page = next((idx + 1 for idx, txt in enumerate(searchable_pages) if title[:20] in txt), None)
            issues.append(Issue("toc_mismatch", "warning", f"TOC title '{title}' not found on expected page {expected_page}.", page=expected_page, details={"found_page": found_page}))
    return issues


def _mad(values: list[float]) -> float:
    med = median(values)
    deviations = [abs(v - med) for v in values]
    return median(deviations)


def _detect_anomalies(features: list[PageFeatures], threshold: float = 3.5) -> list[int]:
    if len(features) < 5:
        return []
    vectors = [
        [
            float(f.word_count),
            float(f.line_count),
            float(f.char_count),
            f.avg_word_len,
            f.digit_ratio,
            f.punct_ratio,
            f.whitespace_ratio,
        ]
        for f in features
    ]

    cols = list(zip(*vectors))
    meds = [median(col) for col in cols]
    mads = [_mad(list(col)) or 1e-9 for col in cols]

    anomalous_pages: list[int] = []
    for i, row in enumerate(vectors):
        robust_distance = 0.0
        for j, value in enumerate(row):
            z = 0.6745 * (value - meds[j]) / mads[j]
            robust_distance += z * z
        if math.sqrt(robust_distance) > threshold:
            anomalous_pages.append(i + 1)
    return anomalous_pages


def analyze_pdf(pdf_path: str | Path, contamination: float = 0.08) -> dict[str, Any]:
    del contamination
    try:
        from pypdf import PdfReader
    except ModuleNotFoundError as exc:
        raise RuntimeError("Missing dependency 'pypdf'. Install it offline (wheel) before running qc-pdf.") from exc

    pdf_path = Path(pdf_path)
    reader = PdfReader(str(pdf_path))

    pages_text = [_safe_extract_text(page) for page in reader.pages]
    features = [_build_features(text, idx + 1) for idx, text in enumerate(pages_text)]
    issues: list[Issue] = []

    for idx, text in enumerate(pages_text, start=1):
        if not text.strip():
            issues.append(Issue("empty_page", "error", f"Page {idx} has no extractable text.", page=idx))
        elif _detect_widow_orphan(text):
            issues.append(Issue("widow_or_orphan_suspected", "warning", f"Page {idx} may contain a widow/orphan line.", page=idx))

    page_nums = [_extract_page_number_candidate(text) for text in pages_text]
    for idx in range(1, len(page_nums)):
        if page_nums[idx - 1] is not None and page_nums[idx] is not None and page_nums[idx] - page_nums[idx - 1] not in {0, 1}:
            issues.append(Issue("page_number_sequence", "warning", f"Page-number jump between PDF pages {idx} and {idx + 1}: {page_nums[idx - 1]} -> {page_nums[idx]}.", page=idx + 1))

    toc_entries = _parse_toc_entries(pages_text)
    issues.extend(_check_toc_consistency(toc_entries, pages_text))

    for page_idx in _detect_anomalies(features):
        issues.append(Issue("anomalous_page", "warning", f"Page {page_idx} flagged as structurally anomalous.", page=page_idx))

    quality_status = "pass" if not issues else "review_required"
    return {
        "file": str(pdf_path),
        "pages": len(pages_text),
        "quality_status": quality_status,
        "issues": [asdict(i) for i in issues],
        "features": [asdict(f) for f in features],
        "toc_entries_detected": [{"title": t, "page": p} for t, p in toc_entries],
    }


def save_report(report: dict[str, Any], output_path: str | Path) -> None:
    Path(output_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
