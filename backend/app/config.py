"""Non-research settings: secrets and infrastructure, read from environment variables / .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://alignmentstack:alignmentstack@localhost:5433/alignmentstack_p002",
)

# Paper 002 must never write to Paper 001's databases ("alignmentstack", "alignmentstack_test"),
# which run on the same machine. Only these two database names are accepted.
PAPER_002_DATABASES = ("alignmentstack_p002", "alignmentstack_p002_test")


def database_name(url: str) -> str:
    from sqlalchemy.engine import make_url
    return make_url(url).database or ""


def check_paper_002_database(url: str) -> str:
    """Return the URL unchanged, or raise if it does not name a Paper 002 database."""
    name = database_name(url)
    if name not in PAPER_002_DATABASES:
        raise RuntimeError(f"Refusing to use database {name!r}: Paper 002 only uses {PAPER_002_DATABASES} "
                           "(Paper 001's databases must never be touched). Check DATABASE_URL in .env.")
    return url
DATA_DIR = Path(os.getenv("DATA_DIR", REPO_ROOT / "data"))


def openai_api_key() -> str:
    """Read the key only when a real call is made; never log or store it."""
    key = os.getenv("OPENAI_API_KEY", "")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not set (put it in .env)")
    return key


def openrouter_api_key() -> str:
    """Key for the judge (gpt-oss-120b via OpenRouter). Read only when a real call is made."""
    key = os.getenv("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set (put it in .env)")
    return key


# How often a run checks on a waiting OpenAI batch (seconds). Not research-critical.
RUN_POLL_SECONDS = float(os.getenv("RUN_POLL_SECONDS", "60"))
# Runs without the Batch API: generation requests in flight at once (speed only; not a research setting).
RUN_DIRECT_CONCURRENCY = int(os.getenv("RUN_DIRECT_CONCURRENCY", "5"))
