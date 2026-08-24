
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import matcher, parser  # noqa: E402

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def main():
    resume_text = (SAMPLE_DIR / "sample_resume.txt").read_text()
    jd_text = (SAMPLE_DIR / "sample_job_description.txt").read_text()

    candidate = parser.parse_resume_text(resume_text)
    job = parser.parse_job_description_text(jd_text, title_hint="Backend Engineer")

    print("=" * 70)
    print("PARSED CANDIDATE")
    print("=" * 70)
    print(json.dumps({k: v for k, v in candidate.items() if k != "raw_text"}, indent=2))

    print("\n" + "=" * 70)
    print("PARSED JOB DESCRIPTION")
    print("=" * 70)
    print(json.dumps({k: v for k, v in job.items() if k != "raw_text"}, indent=2))

    # prefer_llm=True but with no ANTHROPIC_API_KEY set this will cleanly
    # degrade to the rule-based fallback — demonstrating that behavior.
    result = matcher.compute_match(
        resume_text=candidate["raw_text"],
        jd_text=job["raw_text"],
        resume_skills=candidate["skills"],
        jd_skills=job["required_skills"],
        prefer_llm=True,
    )

    print("\n" + "=" * 70)
    print(f"MATCH RESULT (method={result['method']})")
    print("=" * 70)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
