from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CandidateOut(BaseModel):
    id: int
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: list[str] = []
    education: list[dict] = []
    experience_years: Optional[float] = None
    source_filename: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class JobDescriptionCreate(BaseModel):
    title: Optional[str] = None
    text: str


class JobDescriptionOut(BaseModel):
    id: int
    title: Optional[str] = None
    required_skills: list[str] = []
    min_experience_years: Optional[float] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MatchRequest(BaseModel):
    candidate_id: int
    job_id: int
    use_llm: bool = True


class MatchOut(BaseModel):
    id: int
    candidate_id: int
    job_id: int
    score: int
    justification: str
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    method: str
    created_at: datetime

    class Config:
        from_attributes = True


class ShortlistEntry(BaseModel):
    candidate: CandidateOut
    score: int
    justification: str
    method: str
