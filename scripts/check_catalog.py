"""Check the Markdown indexes locally without loading or running any connectors."""

from collections import Counter
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]


def check_index(section, markdown, expected, pattern):
    match = re.search(rf"^#+ {re.escape(section)} *$\n(.*?)(?=^#|\Z)", markdown, re.M | re.S)
    if not match:
        print(f"Missing section: {section}", file=sys.stderr)
        return False
    counts = Counter(re.findall(pattern, match[1]))
    errors = []
    for path in sorted(expected - counts.keys()):
        errors.append(f"missing link to {path}")
    for path, count in sorted(counts.items()):
        if path not in expected:
            errors.append(f"unexpected target {path}")
        if count > 1:
            errors.append(f"{count} links to {path}")
    for message in errors:
        print(f"{section}: {message}", file=sys.stderr)
    if not errors:
        print(f"{section}: {len(expected)} entries OK")
    return not errors


def main():
    connectors = ROOT / "connectors"
    skills = {
        path.relative_to(connectors).as_posix()
        for path in connectors.glob("*/SKILL.md")
        if path.parent.name != "_template" and path.is_file()
    }
    templates = {path.relative_to(ROOT).as_posix() for path in (ROOT / "templates").glob("*.md") if path.is_file()}
    catalog = (connectors / "README.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ok = check_index("Community connector skills", catalog, skills, r"\]\((?:\./)?([^()/\s]+/SKILL\.md)\)")
    for section in ("Template index", "Template catalog"):
        ok &= check_index(section, readme, templates, r"\]\((?:\./)?(templates/[^()/\s]+\.md)\)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
