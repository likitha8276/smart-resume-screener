# Smart Resume Screener

Parses resumes (PDF/text), extracts structured skills/education/experience,
and uses an LLM to score candidate fit against a job description — with a
deterministic rule-based fallback when no AI service is available.

## Architecture

```
                        ┌────────────────────────┐
   PDF / TXT resume ───▶│  parser.py              │
                        │  - extract_text_from_*  │
   Job description  ───▶│  - extract_skills/edu/  │
   (pasted text)        │    experience (regex)   │
                        └───────────┬─────────────┘
                                    │ structured JSON
                                    ▼
                        ┌────────────────────────┐
                        │  database.py/models.py  │  SQLite via SQLAlchemy
                        │  Candidate / Job /       │  (swap DATABASE_URL for
                        │  MatchResult tables      │   Postgres/MySQL in prod)
                        └───────────┬─────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │  matcher.py             │
                        │  1. try Claude API      │──▶ semantic score + reasons
                        │     (compute_match)     │
                        │  2. on any failure,     │──▶ keyword-overlap score
                        │     fall back to        │    (no network needed)
                        │     rule-based scorer   │
                        └───────────┬─────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │  main.py (FastAPI)      │  REST API:
                        │  /api/jobs              │  create + list jobs
                        │  /api/resumes/upload    │  upload + parse resumes
                        │  /api/match             │  score one candidate
                        │  /api/jobs/{id}/shortlist│ ranked, justified list
                        └───────────┬─────────────┘
                                    │
                                    ▼
                        ┌────────────────────────┐
                        │ frontend/dashboard.py   │  Streamlit UI (optional)
                        │ Upload JD → Upload      │  — talks to the API only,
                        │ resumes → view ranked   │  no direct DB access
                        │ shortlist with reasons  │
                        └────────────────────────┘
```

**Design principle:** `parser.py` and `matcher.py` are pure/testable —
they take text in, return structured dicts out, with zero FastAPI/DB
coupling. That's what `tests/` exercises directly, and what
`demo/run_pipeline.py` runs standalone (no server, no network) to prove the
core logic end-to-end.

## Project layout

```
app/
  main.py         FastAPI app: routes + startup
  database.py     SQLAlchemy engine/session
  models.py       ORM tables: Candidate, JobDescription, MatchResult
  schemas.py      Pydantic request/response models
  parser.py       File → text → structured resume/JD fields
  matcher.py       LLM scoring + rule-based fallback
  skills_data.py  Editable skill taxonomy used by both parser and matcher
frontend/
  dashboard.py    Streamlit UI (3 tabs: JD, resumes, shortlist)
sample_data/
  sample_resume.txt
  sample_job_description.txt
demo/
  run_pipeline.py Standalone demo — no server/DB/network required
tests/
  test_parser.py
  test_matcher.py
requirements.txt
.env.example
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                # then add your ANTHROPIC_API_KEY (optional)
```

## Running it

**1. Prove the core logic works, no server needed:**
```bash
python demo/run_pipeline.py
```

**2. Run the tests:**
```bash
python tests/test_parser.py
python tests/test_matcher.py
# or, if you installed pytest:
pytest tests/ -v
```

**3. Start the API:**
```bash
uvicorn app.main:app --reload
# docs + try-it-out UI at http://127.0.0.1:8000/docs
```

**4. (Optional) start the dashboard, in a second terminal:**
```bash
streamlit run frontend/dashboard.py
```

## API walkthrough

```bash
# 1. Create a job description
curl -X POST http://127.0.0.1:8000/api/jobs \
  -H "Content-Type: application/json" \
  -d '{"title": "Backend Engineer", "text": "Looking for a Python/FastAPI engineer..."}'

# 2. Upload a resume
curl -X POST http://127.0.0.1:8000/api/resumes/upload \
  -F "file=@sample_data/sample_resume.txt"

# 3. Score candidate #1 against job #1
curl -X POST http://127.0.0.1:8000/api/match \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": 1, "job_id": 1, "use_llm": true}'

# 4. Get the ranked, justified shortlist
curl http://127.0.0.1:8000/api/jobs/1/shortlist?min_score=5
```

## LLM usage

**Model:** Claude (`claude-sonnet-5` by default, overridable via `CLAUDE_MODEL`).

**Why an LLM instead of pure keyword matching:** keyword overlap can't tell
the difference between a resume that *lists* "machine learning" as a buzzword
and one that *demonstrates* it through a real project. The LLM reads both
documents in context and reasons about depth of experience, not just
presence of a term.

**System prompt** (`app/matcher.py::MATCH_SYSTEM_PROMPT`, abridged):
> You are a precise, unbiased technical recruiter... Be skeptical of
> buzzword-stuffing: only credit a skill if the resume demonstrates it...
> Score based on: (1) required skill overlap, (2) depth of relevant
> project/work experience, (3) seniority/education fit. Respond with ONLY a
> JSON object... `{"score": 1-10, "justification": "...", "matched_skills":
> [...], "missing_skills": [...]}`

**User prompt template:**
```
JOB DESCRIPTION:
{jd_text}
---
CANDIDATE RESUME:
{resume_text}
---
Rate this candidate's fit for the role on a 1-10 scale and return the JSON
object described in your instructions.
```

Forcing structured JSON output (rather than free text) means the API layer
can store `score`, `justification`, `matched_skills`, and `missing_skills`
as first-class, queryable fields instead of parsing prose.

**Fallback behavior:** `matcher.compute_match()` tries the LLM first and
catches *any* exception — missing API key, network error, malformed JSON,
rate limit — and transparently degrades to `match_with_fallback()`, a
deterministic keyword-overlap scorer (`score = round(1 + 9 * overlap_ratio)`).
Every `MatchResult` records which `method` actually produced it, so you can
audit how many scores were LLM-sourced vs. fallback-sourced.

## Extending it

- **Add skills:** edit `app/skills_data.py` — both extraction and fallback
  scoring pick it up automatically.
- **Swap databases:** set `DATABASE_URL` (e.g. `postgresql://...`) — the
  SQLAlchemy models are DB-agnostic.
- **Batch scoring:** `POST /api/match` is per-candidate by design (keeps the
  LLM call visible/debuggable per request); wrap it in a loop — the
  dashboard's "Run matching for all candidates" button already does this.

## Deliverables checklist

- [x] GitHub-ready repo structure with clear commit boundaries per module
- [x] README with architecture diagram + full LLM prompt text (this file)
- [x] Backend API (FastAPI) — resumes, jobs, matching, shortlist endpoints
- [x] Optional frontend dashboard (Streamlit)
- [x] Database storage for parsed resumes (SQLAlchemy/SQLite, swappable)
- [x] Semantic matching & scoring via LLM with graceful fallback
- [x] Tests for the parsing and scoring logic
- [ ] 2-3 min demo video — record yourself walking through: upload JD →
      upload 2-3 resumes → run matching → show the ranked shortlist with
      justifications in the dashboard, then show `/docs` for the API view.
