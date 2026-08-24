"""
Smart Resume Screener - API layer.

Run with:  uvicorn app.main:app --reload
Docs at:   http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app import matcher, models, parser, schemas
from app.database import get_db, init_db

app = FastAPI(
    title="Smart Resume Screener",
    description=(
        "Parses resumes, extracts structured skills/education/experience, "
        "and uses an LLM (with a deterministic rule-based fallback) to "
        "score candidate fit against a job description."
    ),
    version="1.0.0",
)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


# --------------------------------------------------------------------------
# Job descriptions
# --------------------------------------------------------------------------

@app.post("/api/jobs", response_model=schemas.JobDescriptionOut)
def create_job(payload: schemas.JobDescriptionCreate, db: Session = Depends(get_db)):
    parsed = parser.parse_job_description_text(payload.text, title_hint=payload.title)
    job = models.JobDescription(
        title=parsed["title"],
        required_skills=parsed["required_skills"],
        min_experience_years=parsed["min_experience_years"],
        raw_text=parsed["raw_text"],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@app.get("/api/jobs", response_model=list[schemas.JobDescriptionOut])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(models.JobDescription).order_by(models.JobDescription.id.desc()).all()


# --------------------------------------------------------------------------
# Resumes
# --------------------------------------------------------------------------

@app.post("/api/resumes/upload", response_model=schemas.CandidateOut)
async def upload_resume(file: UploadFile, db: Session = Depends(get_db)):
    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".pdf", ".txt", ".md"):
        raise HTTPException(400, f"Unsupported file type: {suffix}. Use .pdf or .txt")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        text = parser.extract_text_from_file(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not text.strip():
        raise HTTPException(422, "Could not extract any text from the uploaded file.")

    parsed = parser.parse_resume_text(text)
    candidate = models.Candidate(
        name=parsed["name"],
        email=parsed["email"],
        phone=parsed["phone"],
        skills=parsed["skills"],
        education=parsed["education"],
        experience_years=parsed["experience_years"],
        raw_text=parsed["raw_text"],
        source_filename=file.filename,
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


@app.get("/api/resumes", response_model=list[schemas.CandidateOut])
def list_candidates(db: Session = Depends(get_db)):
    return db.query(models.Candidate).order_by(models.Candidate.id.desc()).all()


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------

@app.post("/api/match", response_model=schemas.MatchOut)
def run_match(payload: schemas.MatchRequest, db: Session = Depends(get_db)):
    candidate = db.get(models.Candidate, payload.candidate_id)
    job = db.get(models.JobDescription, payload.job_id)
    if not candidate:
        raise HTTPException(404, "Candidate not found")
    if not job:
        raise HTTPException(404, "Job description not found")

    result = matcher.compute_match(
        resume_text=candidate.raw_text,
        jd_text=job.raw_text,
        resume_skills=candidate.skills or [],
        jd_skills=job.required_skills or [],
        prefer_llm=payload.use_llm,
    )

    match = models.MatchResult(
        candidate_id=candidate.id,
        job_id=job.id,
        score=result["score"],
        justification=result["justification"],
        matched_skills=result["matched_skills"],
        missing_skills=result["missing_skills"],
        method=result["method"],
    )
    db.add(match)
    db.commit()
    db.refresh(match)
    return match


@app.get("/api/jobs/{job_id}/shortlist", response_model=list[schemas.ShortlistEntry])
def shortlist(
    job_id: int,
    min_score: int = Query(1, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """Every match already computed for this job, best-fit first."""
    job = db.get(models.JobDescription, job_id)
    if not job:
        raise HTTPException(404, "Job description not found")

    matches = (
        db.query(models.MatchResult)
        .filter(models.MatchResult.job_id == job_id, models.MatchResult.score >= min_score)
        .order_by(models.MatchResult.score.desc())
        .all()
    )
    return [
        schemas.ShortlistEntry(
            candidate=schemas.CandidateOut.model_validate(m.candidate),
            score=m.score,
            justification=m.justification,
            method=m.method,
        )
        for m in matches
    ]
