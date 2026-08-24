"""
Canonical skill / keyword taxonomy.

This list drives both:
  1. Structured skill extraction from resumes (parser.py)
  2. The rule-based fallback matcher used when no LLM key is configured
     or the LLM call fails (matcher.py)

Keeping this as a flat, editable Python list (rather than hard-coding it
inside parser logic) means new skills can be added without touching any
extraction code.
"""

SKILL_TAXONOMY = [
    # Languages
    "python", "java", "c++", "c", "javascript", "typescript", "go", "golang",
    "rust", "sql", "r", "scala", "kotlin", "swift", "php", "ruby", "matlab",
    # Web / backend frameworks
    "fastapi", "flask", "django", "spring", "spring boot", "node.js", "nodejs",
    "express", "react", "angular", "vue", "next.js", "rest api", "graphql",
    "streamlit", "gin",
    # Databases
    "postgresql", "postgres", "mysql", "mongodb", "sqlite", "redis",
    "elasticsearch", "cassandra", "oracle", "dynamodb", "sqlalchemy",
    # Data / ML / AI
    "pandas", "numpy", "scikit-learn", "sklearn", "pytorch", "tensorflow",
    "keras", "machine learning", "deep learning", "nlp",
    "natural language processing", "computer vision", "llm", "genai",
    "generative ai", "sentence-transformers", "clip", "isolation forest",
    "matplotlib", "seaborn", "plotly", "statistical analysis", "data analysis",
    "data science", "data visualization",
    # Core CS
    "data structures", "algorithms", "dsa", "oop",
    "object-oriented programming", "dbms", "operating systems",
    "computer networks", "system design",
    # Cloud / DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "jenkins",
    "terraform", "git", "github", "gitlab", "render", "heroku", "linux",
    # Tools
    "postman", "figma", "jupyter notebook", "vs code", "jira",
]
