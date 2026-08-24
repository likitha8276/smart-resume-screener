import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.parser import (  # noqa: E402
    extract_email,
    extract_experience_years,
    extract_phone,
    extract_skills,
    parse_job_description_text,
    parse_resume_text,
)

SAMPLE_RESUME = (
    Path(__file__).resolve().parent.parent / "sample_data" / "sample_resume.txt"
).read_text()

SAMPLE_JD = (
    Path(__file__).resolve().parent.parent / "sample_data" / "sample_job_description.txt"
).read_text()


def test_extract_email():
    assert extract_email(SAMPLE_RESUME) == "jordan.rivera.dev@example.com"


def test_extract_phone():
    assert extract_phone("Call me at +1 5551234567 anytime") is not None


def test_extract_skills_matches_known_taxonomy_terms():
    skills = extract_skills(SAMPLE_RESUME)
    assert "python" in skills
    assert "fastapi" in skills
    assert "postgresql" in skills


def test_extract_skills_no_false_positive_r_inside_react():
    # "r" is a taxonomy skill; must not match inside "react"
    skills = extract_skills("We use React heavily.")
    assert "r" not in skills
    assert "react" in skills


def test_extract_experience_years_absent_for_student_resume():
    assert extract_experience_years(SAMPLE_RESUME) is None


def test_extract_experience_years_present():
    assert extract_experience_years("Candidate has 3 years of experience") == 3.0


def test_parse_resume_text_shape():
    parsed = parse_resume_text(SAMPLE_RESUME)
    assert parsed["name"] == "Jordan Rivera"
    assert parsed["email"]
    assert isinstance(parsed["skills"], list) and len(parsed["skills"]) > 5
    assert isinstance(parsed["education"], list)


def test_parse_job_description_text_shape():
    parsed = parse_job_description_text(SAMPLE_JD, title_hint="Backend Engineer")
    assert parsed["title"] == "Backend Engineer"
    assert "python" in parsed["required_skills"]
    assert "fastapi" in parsed["required_skills"]


if __name__ == "__main__":
    # allow `python tests/test_parser.py` without pytest installed
    import inspect
    import sys as _sys

    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL {name}: {e}")
    if failures:
        _sys.exit(1)
    print(f"\nAll tests passed.")
