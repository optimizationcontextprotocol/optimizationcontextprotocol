"""The check that main still speaks the last release (basic/versioning.mdx, Releases, previews and the draft).

    python3 scripts/check_release.py               compare the working tree with the last release
    python3 scripts/check_release.py --self-test   the comparison refuses what it must, on made-up schemas

The last release is the newest tag named by a date, such as 2026-12-31. Two things are compared:
- the messages, when the working tree speaks the release's protocol version, as `main` does between releases: the
  Core schema, which also holds the formats of locks, bases and parts, must be the release's. Only its text may differ
  (descriptions, titles, examples and comments). A field added, removed, renamed, made required or optional, or given
  other values fails, even an optional one: that work belongs on the branch `draft`, whose messages say `draft`.
- the published packages, always: every file of a version folder under problems/ that the release holds must be there
  with the same bytes. A correction is a new version.

What it cannot see: a change of meaning made only in text. Whether a server or an app built on the last release still
works unchanged is for the author to answer first.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bump_check import patch_shape  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = "schema/draft/core.schema.json"
RELEASE_TAG = re.compile(r"\d{4}-\d{2}-\d{2}")
PACKAGE_FILE = re.compile(r"problems/.+/\d+\.\d+\.\d+/.+")


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def differences(old, new, where: str = "") -> list[str]:
    """Where two documents differ, each as a JSON Pointer with what happened there."""
    if isinstance(old, dict) and isinstance(new, dict):
        found = []
        for key in sorted(set(old) | set(new)):
            path = f"{where}/{key.replace('~', '~0').replace('/', '~1')}"
            if key not in new:
                found.append(f"{path}: removed")
            elif key not in old:
                found.append(f"{path}: added")
            else:
                found += differences(old[key], new[key], path)
        return found
    if json.dumps(old, sort_keys=True) == json.dumps(new, sort_keys=True):
        return []
    return [f"{where}: {json.dumps(old)[:80]} became {json.dumps(new)[:80]}"]


def schema_differences(old: dict, new: dict) -> list[str]:
    return differences(patch_shape(old), patch_shape(new))


def protocol_version(schema: dict) -> str:
    return schema["$defs"]["ProtocolVersion"]["const"]


def changed_packages(tag: str) -> list[str]:
    """The released package files the working tree changed or lost, as git sees them (line endings set aside)."""
    fields = git("diff", "--name-status", "--no-renames", "-z", tag, "--", "problems").split("\0")
    return [
        f"{path}: {'removed' if status == 'D' else 'changed'} since it was published in {tag}"
        for status, path in zip(fields[::2], fields[1::2])
        if status != "A" and PACKAGE_FILE.fullmatch(path)
    ]


def self_test() -> list[str]:
    def schema(**properties) -> dict:
        return {"$defs": {"Message": {"type": "object", "properties": properties, "required": ["a"]}}}

    old = schema(a={"type": "number", "description": "A."}, description={"type": "string"})
    cases = [
        ("a new description", schema(a={"type": "number", "description": "B."}, description={"type": "string"}), 0),
        ("an optional field added", schema(a={"type": "number"}, b={}, description={"type": "string"}), 1),
        ("a field named description removed", schema(a={"type": "number"}), 1),
        ("a type changed", schema(a={"type": "integer"}, description={"type": "string"}), 1),
    ]
    required = json.loads(json.dumps(old))
    required["$defs"]["Message"]["required"] = ["a", "description"]
    cases.append(("a field made required", required, 1))
    return [
        f"self-test, {name}: {len(found)} difference(s) found, not {expected}"
        for name, new, expected in cases
        if len(found := schema_differences(old, new)) != expected
    ]


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # a Windows console may not have ✓ and ✗ in its own encoding
    problems = self_test()
    if argv == ["--self-test"] or problems:
        print("\n".join(f"✗ {p}" for p in problems) or "✓ the release check refuses what it must")
        return 1 if problems else 0
    tags = sorted(t for t in git("tag", "--list").split() if RELEASE_TAG.fullmatch(t))
    if not tags:
        print("✓ no release tag here, so nothing to compare (in a shallow clone, run git fetch --tags)")
        return 0
    tag = tags[-1]
    released = json.loads(git("show", f"{tag}:{SCHEMA}"))
    current = json.loads((ROOT / SCHEMA).read_text(encoding="utf-8"))
    problems = changed_packages(tag)
    same_protocol = protocol_version(current) == protocol_version(released)
    if same_protocol:
        problems += [f"{SCHEMA} {d}" for d in schema_differences(released, current)]
    if problems:
        print("\n".join(f"✗ {p}" for p in problems))
        print(
            f"\n{len(problems)} change(s) to what {tag} released. A change to a message or a file format belongs on "
            "the branch draft; a correction to a published package is a new version."
        )
        return 1
    spoken = "the same messages" if same_protocol else f"messages of {protocol_version(current)}, not compared"
    print(f"✓ against the release {tag}: {spoken}, and every published package unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
