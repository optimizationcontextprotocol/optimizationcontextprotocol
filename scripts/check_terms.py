"""Check that the Korean pages keep OCP's terms in English.

A term the specification defines is written in English on every page (AGENTS.md, Rules), so that a reader finds the
same word in the page, the schema and the code. This fails on a Korean translation of one.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KOREAN = [ROOT / "docs" / "ko"]

# A translation, and the term to write. A solution is also written in English; its translation, 해, is too short a
# word to look for.
TERMS = {
    "문제 정의": "Problem Definition",
    "목적 ?함수": "objective",
    "제약 ?조건": "constraint",
    "지표": "metric",
    "베이스": "base",
    "파트(?!너)": "part",
    "케이스": "case",
    "인스턴스": "instance",
    "평가기": "Evaluator",
    "바인딩": "binding",
    "인증서": "certificate",
    "다이제스트": "digest",
    "지문": "fingerprint",
    "확장 ?기능": "Extension",
    "레지스트리": "Registry",
}
PATTERNS = [(re.compile(rf"(?<![가-힣]){translation}"), term) for translation, term in TERMS.items()]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows console may not have Korean in its own encoding
    pages = sorted(page for folder in KOREAN for page in folder.rglob("*.mdx"))
    problems = [
        f"✗ {page.relative_to(ROOT).as_posix()}:{number}: '{found[0]}' is the term '{term}': write it in English"
        for page in pages
        for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1)
        for pattern, term in PATTERNS
        if (found := pattern.search(line))
    ]
    print("\n".join(problems) or f"✓ terms: {len(pages)} Korean pages keep the terms in English")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
