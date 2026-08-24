"""
parser.py
---------
Two layers, kept deliberately separate:

1. File -> raw text        (extract_text_from_file)
   Needs pdfplumber for PDFs. Guarded import so the rest of the module
   (and its unit tests) work with zero extra dependencies.

2. Raw text -> structured data (parse_resume_text / parse_job_description_text)
   Pure stdlib (re, json). No I/O. Fully unit-testable offline.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from app.skills_data import SKILL_TAXONOMY

try:
    import pdfplumber  # optional, only needed for .pdf uploads
except ImportError:  # pragma: no cover
    pdfplumber = None


# --------------------------------------------------------------------------
# Layer 1: file -> text
# --------------------------------------------------------------------------

def extract_text_from_file(path: str | Path) -> str:
    """Extract raw text from a .pdf or .txt resume/JD file."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".txt" or suffix == ".md":
        return path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".pdf":
        if pdfplumber is None:
            raise RuntimeError(
                "pdfplumber is not installed. Run `pip install pdfplumber` "
                "to enable PDF parsing (see requirements.txt)."
            )
        text_chunks = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text_chunks.append(page_text)
        return "\n".join(text_chunks)

    raise ValueError(f"Unsupported file type: {suffix}. Use .pdf or .txt")


# --------------------------------------------------------------------------
# Layer 2: text -> structured fields (pure functions, no I/O)
# --------------------------------------------------------------------------

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?\d{10}")
CGPA_RE = re.compile(r"(?:cgpa|gpa)\s*[:\-]?\s*(\d\.\d{1,2})\s*(?:/\s*(\d+))?", re.I)
DEGREE_RE = re.compile(
    r"\b(B\.?\s?Tech|M\.?\s?Tech|B\.?\s?E|M\.?\s?E|B\.?\s?Sc|M\.?\s?Sc|"
    r"MBA|MCA|BCA|Ph\.?D|Bachelor(?:'s)?|Master(?:'s)?)\b",
    re.I,
)
YEAR_RANGE_RE = re.compile(r"(19|20)\d{2}\s*[-–—]\s*(?:(19|20)\d{2}|present|ongoing)", re.I)

SECTION_HEADERS = ["education", "experience", "projects", "skills", "certifications"]


def extract_email(text: str) -> Optional[str]:
    match = EMAIL_RE.search(text)
    return match.group(0) if match else None


def extract_phone(text: str) -> Optional[str]:
    match = PHONE_RE.search(text)
    return match.group(0) if match else None


def extract_skills(text: str, taxonomy: list[str] = SKILL_TAXONOMY) -> list[str]:
    """
    Match resume/JD text against the canonical skill taxonomy.
    Case-insensitive, word-boundary aware (so "r" doesn't match inside "react").
    Returns skills in taxonomy order (deterministic, easy to test/diff).
    """
    text_lower = text.lower()
    found = []
    for skill in taxonomy:
        # escape regex special chars in skill names like "c++"
        pattern = r"(?<![a-z0-9])" + re.escape(skill.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, text_lower):
            found.append(skill)
    return found


def extract_education(text: str) -> list[dict]:
    """
    Returns a list of {degree, cgpa, years} dicts. Best-effort — resumes are
    inconsistently formatted, so this favors precision over recall and is
    meant to support (not replace) the LLM-based matching step.
    """
    results = []
    degree_matches = DEGREE_RE.finditer(text)
    for m in degree_matches:
        window = text[m.start(): m.start() + 200]
        cgpa_match = CGPA_RE.search(window)
        year_match = YEAR_RANGE_RE.search(window)
        results.append({
            "degree": m.group(0).strip(),
            "cgpa": cgpa_match.group(1) if cgpa_match else None,
            "years": year_match.group(0) if year_match else None,
        })
    return results


def extract_experience_years(text: str) -> Optional[float]:
    """
    Looks for an explicit 'X years of experience' style phrase. Returns None
    if not found — absence is meaningful for students/freshers and should
    not be guessed at.
    """
    match = re.search(r"(\d+(?:\.\d+)?)\+?\s*years?\s+(?:of\s+)?experience", text, re.I)
    return float(match.group(1)) if match else None


def split_sections(text: str) -> dict[str, str]:
    """
    Naive section splitter based on common resume headers (all-caps or
    title-case lines matching SECTION_HEADERS). Used to scope skill/keyword
    search to relevant parts of the doc when needed.
    """
    lines = text.split("\n")
    sections: dict[str, list[str]] = {}
    current = "header"
    sections[current] = []
    for line in lines:
        stripped = line.strip()
        lowered = stripped.lower().rstrip(":")
        if lowered in SECTION_HEADERS or any(
            lowered == h or lowered.startswith(h) for h in SECTION_HEADERS
        ):
            current = lowered
            sections[current] = []
            continue
        sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def parse_resume_text(text: str, name_hint: Optional[str] = None) -> dict:
    """Main entry point: raw resume text -> structured candidate profile."""
    return {
        "name": name_hint or _guess_name(text),
        "email": extract_email(text),
        "phone": extract_phone(text),
        "skills": extract_skills(text),
        "education": extract_education(text),
        "experience_years": extract_experience_years(text),
        "raw_text": text,
    }


def parse_job_description_text(text: str, title_hint: Optional[str] = None) -> dict:
    """Main entry point: raw JD text -> structured job requirements."""
    return {
        "title": title_hint or _guess_title(text),
        "required_skills": extract_skills(text),
        "min_experience_years": extract_experience_years(text),
        "raw_text": text,
    }


def _guess_name(text: str) -> Optional[str]:
    """First non-empty line is usually the candidate's name on most resumes."""
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped and not EMAIL_RE.search(stripped) and len(stripped.split()) <= 5:
            return stripped
    return None


def _guess_title(text: str) -> Optional[str]:
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped:
            return stripped[:80]
    return None
