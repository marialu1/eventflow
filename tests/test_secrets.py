"""The repository must never contain real credentials."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = [r"gsk_[A-Za-z0-9]{20,}", r"sk-[A-Za-z0-9]{20,}", r"\b\d{9,10}:[A-Za-z0-9_-]{35}\b"]


def test_no_api_keys_in_source():
    hits = []
    for p in ROOT.rglob("*"):
        if p.is_file() and p.suffix in {".py", ".md", ".html", ".txt", ".sh", ".ini", ".toml", ".mako"} and ".git" not in p.parts and "node_modules" not in p.parts and p.name != "test_secrets.py":
            text = p.read_text(errors="ignore")
            for pat in PATTERNS:
                if re.search(pat, text):
                    hits.append(f"{p.relative_to(ROOT)} matches {pat}")
    assert not hits, hits
