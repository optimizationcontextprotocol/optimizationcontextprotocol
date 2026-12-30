"""Canonical JSON (RFC 8785, JSON Canonicalization Scheme) and SHA-256 digests over it, for the repository's
scripts. The implementation is the assembler's (scripts/assembler.py), which carries it so that it is one
self-contained file a lock can pin; this module re-exports it and adds a parser that refuses repeated member
names.

- Objects: members sorted by their names as UTF-16 code units; no whitespace.
- Strings: escaped as ECMAScript's JSON.stringify does (", \\, and U+0000..U+001F; the rest as UTF-8).
- Numbers: IEEE 754 doubles, written as ECMAScript's Number.prototype.toString writes them, so 1, 1.0,
  1e0 and 10e-1 all become "1". An integer that a double cannot hold exactly is refused, as I-JSON
  (RFC 7493) requires; so are NaN and the infinities.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembler import _number, canonical, digest, file_digest, utf16  # noqa: E402,F401


def canonical_bytes(value: Any) -> bytes:
    return canonical(value).encode("utf-8")


def load(text: str | bytes) -> Any:
    """Parse JSON, refusing repeated member names (I-JSON, RFC 7493), so a digest names one meaning."""

    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError(f"duplicate member name {k!r}")
            out[k] = v
        return out

    return json.loads(text, object_pairs_hook=pairs)
