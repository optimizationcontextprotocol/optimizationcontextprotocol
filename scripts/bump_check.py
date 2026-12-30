"""The version-bump check for bases, parts and locks: it works out the bump a change needs and refuses a smaller one,
as buf and cargo-semver-checks do for schemas and code (basic/versioning.mdx, problem-definitions.mdx).

    python3 scripts/bump_check.py OLD_DIR NEW_DIR LOCK_DIR [OLD_LOCK_DIR]   compare two versions of one base or part
    python3 scripts/bump_check.py OLD_LOCK_DIR NEW_LOCK_DIR                 compare two versions of one lock
    python3 scripts/bump_check.py --self-test                               the check refuses what it must, on copies

`scripts/packages.py check` runs it on every pair of consecutive versions of a base, a part or a lock in the
repository. For locks, see lock_compare: the definition's version moves at least as far as its pins, and each pin
that moves is checked against the version the earlier lock pinned.

What it compares, for a base or a part:
- the documents, with what a patch may change set aside (titles, descriptions, the cases' `source` notes, a
  schema's `$comment` and `examples`, the version, the case list, the module's digest, and a part's base range,
  whose effect the answers show): any other difference changes what the package means. A field's `whenAbsent` and
  `whenEmpty`, a constraint's `location` and `penalty`, and a vendor data key's `definition` say what a value
  means, so changing them is not a patch;
- the module, by its digest;
- the cases: every old case kept, byte for byte or with only the entries of metrics the new version adds in its
  expected response (new cases may be added);
- the answers: every case of the lock that selects the package (for a base, every case), run through the
  Evaluator assembled with the old version and with the new one, compared as the definition check compares
  responses (issues by code, path and rule), on the metrics the old one defines. When the old version of a part
  is written for another base than the lock pins, each version runs under a lock written for it, OLD_LOCK_DIR or
  one found beside LOCK_DIR that pins it, and the part's own old cases are compared on what the old version
  defines; the base's changes are the lock's to judge.

The bump it requires:
- patch: only descriptions changed, or cases were added that the unchanged module passes, or a part's base range
  changed with its module, its declarations and every case's answer the same;
- before 1.0: minor for anything else;
- from 1.0: minor for a base whose document only adds optional input fields (each a new optional property
  with its field declaration), whose module is unchanged and whose every old case is answered the same: the
  base's module does not read the new fields, so they mean only what the parts that read them say. Major
  for anything else: an old case answered differently or removed, or a module or document changed in any
  other way. When every old case is still answered the same, the cases cannot show that nothing changed, only
  that nothing they test did: the check never approves a changed module on cases alone.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canonical import canonical, digest, file_digest  # noqa: E402
import assembler  # noqa: E402
import packages  # noqa: E402
from packages import pins  # noqa: E402

TEXT_KEYS = {"description", "title", "$comment"}
ORDER = {"none": 0, "patch": 1, "minor": 2, "major": 3}


def patch_shape(doc: dict) -> dict:
    """The document with what a patch may change set aside. A part's base range is set aside too: whether the part
    means the same under the new range is for its answers to show (compare)."""

    def strip(node, under_properties=False):
        if isinstance(node, list):
            return [strip(v) for v in node]
        if not isinstance(node, dict):
            return node
        out = {}
        for k, v in node.items():
            if not under_properties and k in ("const", "enum", "default"):
                out[k] = v
                continue
            if not under_properties and k == "examples" and isinstance(v, list):
                continue
            if not under_properties and k in TEXT_KEYS and (isinstance(v, str) or v is None):
                continue
            out[k] = strip(v, k in ("properties", "$defs", "patternProperties", "dependentSchemas", "definitions") and not under_properties)
        return out

    shape = {k: v for k, v in doc.items() if k not in ("version", "cases", "module")}
    if isinstance(doc.get("base"), dict):
        shape["base"] = {"id": doc["base"].get("id")}
    return strip(shape)


def added_optional_fields(old: dict, new: dict) -> bool:
    """Whether a base's new document differs from the old one only by optional input fields it adds: new
    properties, none required, each with a new entry in `inputFields`, and nothing else changed."""
    if old.get("kind") != "BasePackage":
        return False
    added = []

    def walk(a, b, path):
        if isinstance(a, dict) and isinstance(b, dict):
            if set(a) != set(b):
                return False
            for k in a:
                if k == "properties" and isinstance(a[k], dict) and isinstance(b[k], dict):
                    if not set(a[k]) <= set(b[k]):
                        return False
                    for name in set(b[k]) - set(a[k]):
                        if name in b.get("required", []):
                            return False
                        added.append(f"{path}/{name}")
                    if not all(walk(a[k][n], b[k][n], f"{path}/{n}") for n in a[k]):
                        return False
                elif not walk(a[k], b[k], f"{path}/-" if k == "items" else path):
                    return False
            return True
        return canonical(a) == canonical(b)

    if not walk(old["inputSchema"], new["inputSchema"], "") or not added:
        return False
    old_fields = {f["path"]: f for f in old["inputFields"]}
    new_fields = {f["path"]: f for f in new["inputFields"]}
    extra = set(new_fields) - set(old_fields)
    if any(canonical(old_fields[p]) != canonical(new_fields[p]) for p in old_fields if p in new_fields) or \
            set(old_fields) - set(new_fields) or not extra or not all(any(p == a or p.startswith(a + "/") for a in added) for p in extra):
        return False
    rest = lambda d: patch_shape({k: v for k, v in d.items() if k not in ("inputSchema", "inputFields")})  # noqa: E731
    return canonical(rest(old)) == canonical(rest(new))


def claimed(old_version: str, new_version: str) -> str:
    a = [int(x) for x in old_version.split("-")[0].split(".")]
    b = [int(x) for x in new_version.split("-")[0].split(".")]
    if b <= a:
        return "none"
    if b[0] > a[0]:
        return "major"
    return "minor" if b[1] > a[1] else "patch"


def selects(request: dict, kind: str, pid: str) -> bool:
    if kind == "base":
        return True
    return any(x["id"] == pid for x in request["objectives" if kind == "objective" else "constraints"])


def restricted(response: dict, metric_ids: set[str]) -> dict:
    """A response or an expected response with its metrics restricted to `metric_ids`, an earlier version's: the
    metrics a later version adds are set aside."""
    if not isinstance(response, dict) or not isinstance(response.get("metrics"), list):
        return response
    return {**response, "metrics": [m for m in response["metrics"] if m.get("id") in metric_ids]}


def compared(response: dict, metric_ids: set[str]) -> dict:
    """What the definition check compares of a whole response: issues by code, path and rule; metrics restricted to
    `metric_ids`."""
    shown = restricted(response, metric_ids)
    return {**shown, "issues": packages.issue_keys(shown.get("issues") or [])}


def package_part(kind: str, doc: dict, response: dict) -> dict:
    """What a base's or a part's case asserts of a response (packages.projection), issues by code, path and rule."""
    shown = packages.projection(kind, doc, response)
    return {**shown, "issues": packages.issue_keys(shown["issues"])}


def answer(evaluate, request, shape):
    if evaluate is None:
        return "not run: the Evaluator does not load"
    try:
        return canonical(shape(evaluate(packages.fresh(request))))
    except Exception as err:  # noqa: BLE001  an input the Evaluator's schemas would refuse first
        return f"error {type(err).__name__}"


def loaded(resolved):
    """The assembled Evaluator, or None when it does not load, such as parts written for a later base run on an
    earlier one: nothing can then show that an answer stayed the same."""
    try:
        return packages.load_evaluator(resolved)
    except Exception:  # noqa: BLE001
        return None


def definition_metric_ids(resolved) -> set[str]:
    """Every metric the definition a resolved lock builds defines: the base's and each part's."""
    return {m["id"] for _, doc, _ in resolved.packages() for m in doc.get("metrics", [])}


def old_cases_kept(old_cases: list[dict], old_folder: Path, new_cases: list[dict], new_folder: Path,
                   metric_ids: set[str]) -> tuple[list[str], list[str]]:
    """Each old case kept: the new version holds a case at the same path, byte for byte the old one, or equal to it
    as JSON once the entries of metrics the old version does not define (`metric_ids`, its own) are set aside from
    its expected response. Returns the old cases changed or removed, and those kept with added metrics."""
    by_path = {c["path"]: c for c in new_cases}
    gone, extended = [], []
    for c in old_cases:
        found = by_path.get(c["path"])
        if found is None:
            gone.append(c["path"])
        elif found["digest"] != c["digest"]:
            old_case = packages.read_json(old_folder / c["path"])
            new_case = packages.read_json(new_folder / c["path"])
            # Changing a definition. Only the top-level provenance note is metadata.
            old_case.pop("source", None)
            new_case.pop("source", None)
            if canonical(old_case) == canonical(new_case):
                continue
            if canonical(old_case) == canonical({**new_case, "expected": restricted(new_case["expected"], metric_ids)}):
                extended.append(c["path"])
            else:
                gone.append(c["path"])
    return gone, extended


def old_lock_for(old_dir: Path, lock_dir: Path, old_lock_dir) -> Path:
    if old_lock_dir is not None:
        return Path(old_lock_dir)
    found = sorted(packages.locks_pinning(old_dir, lock_dir), reverse=True,
                   key=lambda d: [int(x) for x in packages.read_json(d / "lock.json")["version"].split("-")[0].split(".")])
    if not found:
        kind, doc = packages.document(old_dir)
        raise ValueError(f"{kind} {doc['id']} {doc['version']} is written for base {doc['base']['version']}, which "
                         f"does not take the base the lock pins, and no lock pins it: give a lock that pins "
                         f"{doc['version']} too, to run it under its own base")
    return found[0]


def compare(old_dir: Path, new_dir: Path, lock_dir: Path, old_lock_dir: Path | None = None) -> dict:
    old_dir, new_dir, lock_dir = Path(old_dir), Path(new_dir), Path(lock_dir)
    kind, old = packages.document(old_dir)
    kind_new, new = packages.document(new_dir)
    if (kind, old["id"]) != (kind_new, new["id"]):
        raise ValueError("the two folders are not versions of one base or part")
    findings = []
    document_changed = canonical(patch_shape(old)) != canonical(patch_shape(new))
    if document_changed:
        findings.append("the document changes more than descriptions")
    if kind != "base" and old["base"]["version"] != new["base"]["version"]:
        findings.append(f"the base range {old['base']['version']} became {new['base']['version']}")
    module_changed = (old.get("module") or {}).get("digest") != (new.get("module") or {}).get("digest")
    if module_changed:
        findings.append("the module changed")
    removed, extended = old_cases_kept(old["cases"], old_dir, new["cases"], new_dir, packages.own_metric_ids(kind, old))
    if removed:
        findings.append(f"old cases changed or removed: {', '.join(removed)}")
    if extended:
        findings.append(f"old cases kept, with only the metrics the new version adds: {', '.join(extended)}")

    key = ("base", None) if kind == "base" else (kind, old["id"])
    after = packages.Resolved(lock_dir, overrides={key: new_dir})
    cases = []
    if kind == "base" or packages.caret(old["base"]["version"], after.lock["base"]["version"]):
        # One lock, the package swapped: the answers differ only by what the package changed.
        before = packages.Resolved(lock_dir, overrides={key: old_dir})
        ids = definition_metric_ids(before)
        shape = lambda response: compared(response, ids)  # noqa: E731
        for (k, _), doc, folder in before.packages():
            for c in doc["cases"]:
                case = packages.read_json(folder / c["path"])
                if (k, doc["id"] if k != "base" else None) == key or selects(case["request"], kind, old["id"]):
                    cases.append((c["path"], case))
        for label, case in before.combination_cases():
            if selects(case["request"], kind, old["id"]):
                cases.append((label, case))
        for c in new["cases"]:
            cases.append((c["path"], packages.read_json(new_dir / c["path"])))
    else:
        # The old version is not written for the base the lock pins: each version runs under its own base, on the
        # part's own old cases, compared on what the old version defines.
        before = packages.Resolved(old_lock_for(old_dir, lock_dir, old_lock_dir), overrides={key: old_dir})
        findings.append(f"each version run under its own base: {before.lock['base']['version']} and "
                        f"{after.lock['base']['version']}")
        shape = lambda response: package_part(kind, old, response)  # noqa: E731
        cases = [(c["path"], packages.read_json(old_dir / c["path"])) for c in old["cases"]]
    run_before, run_after = loaded(before), loaded(after)
    # A case whose request breaks a schema is confirmed by the schemas; the Evaluator is not run on it.
    changed = sorted({path for path, case in cases if not assembler.schema_case(case)
                      and answer(run_before, case["request"], shape) != answer(run_after, case["request"], shape)})
    if changed:
        findings.append(f"{len(changed)} case(s) answered differently: {', '.join(changed)}")

    major = int(old["version"].split(".")[0])
    if not (document_changed or module_changed or removed or changed):
        required = "patch" if canonical(old) != canonical(new) else "none"
    elif major == 0:
        required = "minor"
    elif added_optional_fields(old, new) and not (module_changed or removed or changed):
        required = "minor"
    else:
        required = "major"
        if not (changed or removed):
            findings.append("every old case is answered the same, which shows only that nothing the cases test "
                            "changed; the check does not approve a changed module or document on cases alone")
    bump = claimed(old["version"], new["version"])
    conflict = old["version"] == new["version"] and canonical(old) != canonical(new)
    if conflict:
        findings.append(f"IDENTITY_CONFLICT {kind} {old['id']} {old['version']}. Create a new component version.")
    accepted = ORDER[bump] >= ORDER[required] and (bump != "none" or required == "none") and not conflict
    return {"package": f"{kind} {old['id']}", "from": old["version"], "to": new["version"], "claimed": bump,
            "required": required, "accepted": accepted, "findings": findings, "casesRun": len(cases)}


def refusal(report: dict) -> str:
    if conflicts := [f for f in report["findings"] if f.startswith("IDENTITY_CONFLICT")]:
        return " ".join(conflicts)
    return (f"{report['package']} {report['from']} to {report['to']}: a {report['claimed']} bump, but the change "
            f"needs a {report['required']} one ({'; '.join(report['findings'])})")


def identity_conflicts(locks: list[dict]) -> list[str]:
    """Changing a definition. Compare all pins across definition IDs and intervening releases."""
    seen = {}
    problems = []
    for lock in locks:
        entries = [("assembler", lock["assembler"]), *pins(lock)]
        entries.extend((p["kind"], p) for p in lock.get("parts", []))
        for kind, pin in entries:
            namespace = "" if kind in ("base", "assembler") else lock["base"]["id"]
            key = (kind, namespace, pin["id"], pin["version"])
            proposed = pin["digest"]["sha256"]
            previous = seen.setdefault(key, proposed)
            if previous != proposed:
                problems.append(
                    f"IDENTITY_CONFLICT {kind} {namespace} {pin['id']} {pin['version']} "
                    f"has digests {previous} and {proposed}. Create a new component version."
                )
    return problems


def lock_compare(old: dict, new: dict, old_dir: Path | None = None, new_dir: Path | None = None, run=None) -> dict:
    """Two versions of one lock, that is of one assembled definition. The definition's version moves at least as
    far as its pins: a pin, or the assembler, moved by a patch is a patch; an added part is a minor version (a
    new choice, every old request means what it meant); so is the base moved by a minor version within a major
    version from 1.0, since from 1.0 the check accepts a base's minor version only when it adds optional input
    fields and leaves its module unchanged (compare); a pin or the assembler moved by more than that, a removed
    part, or a combination case changed or removed changes what old requests mean, a minor version before 1.0
    and a major one from 1.0. A new title or an added combination case alone is a patch. A combination case whose
    expected response gains only entries of metrics the old definition does not define, such as an added part's,
    is kept.

    Given the two locks' folders, it also checks each pin that moves: the base or part the new lock pins is
    compared (`run`, compare by default) with the version the old lock pinned, so a version is not trusted for
    what it claims; a refused pin refuses the lock."""
    if old["id"] != new["id"]:
        raise ValueError("the two locks are not versions of one definition")
    run = run or compare
    resolved = (packages.Resolved(old_dir), packages.Resolved(new_dir)) if old_dir is not None and new_dir is not None else None

    def keyed(lock):
        found = {(kind, p["id"]): p for kind, p in pins(lock)}
        found.update({(p["kind"], p["id"]): p for p in lock.get("parts", [])})
        return found

    before, after = keyed(old), keyed(new)
    findings, levels, refused = [], [], identity_conflicts([old, new])
    if old["version"] == new["version"] and canonical(old) != canonical(new):
        refused.append(f"IDENTITY_CONFLICT definition {old['id']} {old['version']}. Create a new definition version.")
    for key in sorted(before.keys() | after.keys()):
        if key not in after:
            findings.append(f"{key[0]} {key[1]} removed"); levels.append("meaning")
        elif key not in before:
            findings.append(f"{key[0]} {key[1]} added"); levels.append("minor")
        elif before[key]["digest"] != after[key]["digest"]:
            bump = claimed(before[key]["version"], after[key]["version"])
            findings.append(f"{key[0]} {key[1]} {before[key]['version']} to {after[key]['version']}")
            from_one = int(before[key]["version"].split(".")[0]) >= 1
            levels.append("patch" if bump == "patch" else
                          "minor" if bump == "minor" and key[0] == "base" and from_one else "meaning")
            if resolved and bump != "none" and key[0] in packages.DOC_NAME:
                folder_key = ("base", None) if key[0] == "base" else key
                report = run(resolved[0].folders[folder_key], resolved[1].folders[folder_key], new_dir, old_dir)
                if not report["accepted"]:
                    refused.append(f"the pinned {refusal(report)}")
    if old["assembler"]["digest"] != new["assembler"]["digest"]:
        bump = claimed(old["assembler"]["version"], new["assembler"]["version"])
        findings.append(f"assembler {old['assembler']['version']} to {new['assembler']['version']}")
        levels.append("patch" if bump == "patch" else "meaning")
    if resolved:
        gone, extended = old_cases_kept(old["cases"], Path(old_dir), new["cases"], Path(new_dir),
                                        definition_metric_ids(resolved[0]))
    else:
        kept = {(c["path"], c["digest"]["sha256"]) for c in new["cases"]}
        gone, extended = [c["path"] for c in old["cases"] if (c["path"], c["digest"]["sha256"]) not in kept], []
    if gone:
        findings.append(f"combination cases changed or removed: {', '.join(gone)}"); levels.append("meaning")
    if extended:
        findings.append(f"combination cases kept, with only the metrics the new version adds: {', '.join(extended)}")
    if not levels and canonical(old) != canonical(new):
        levels.append("patch")
    major = int(old["version"].split(".")[0])
    level = max(levels, key=lambda x: {"patch": 1, "minor": 2, "meaning": 3}[x], default="none")
    required = {"none": "none", "patch": "patch", "minor": "minor",
                "meaning": "minor" if major == 0 else "major"}[level]
    bump = claimed(old["version"], new["version"])
    accepted = ORDER[bump] >= ORDER[required] and (bump != "none" or required == "none") and not refused
    return {"package": f"definition {old['id']}", "from": old["version"], "to": new["version"], "claimed": bump,
            "required": required, "accepted": accepted, "findings": findings + refused}


def check_all() -> list[str]:
    """Every pair of consecutive versions of a base or a part, against a lock that pins the newer one (and, when
    the base changed under it, one that pins the older); and every pair of consecutive versions of a lock, with
    each pin that moves checked against the version the earlier lock pinned."""
    locks = [packages.read_json(d / "lock.json") | {"dir": d} for d in packages.all_locks()]
    pinned_by = {}  # a base's or part's folder -> the locks that pin it
    for lock in locks:
        roots = packages.lock_roots(lock["dir"], lock)
        for kind, pin in pins(lock):
            try:
                folder = packages.package_dir(kind, lock["base"]["id"], pin["id"], pin["version"], roots)
            except FileNotFoundError:
                continue  # `packages.py check` reports the missing document
            pinned_by.setdefault(folder.resolve(), []).append(lock["dir"])
    done = {}

    def run(old_dir, new_dir, lock_dir, old_lock_dir=None):
        key = tuple(str(Path(x).resolve()) if x else "" for x in (old_dir, new_dir, lock_dir, old_lock_dir))
        if key not in done:
            done[key] = compare(old_dir, new_dir, lock_dir, old_lock_dir)
        return done[key]

    by_id = {}
    for folder in packages.all_packages():
        kind, doc = packages.document(folder)
        by_id.setdefault((kind, doc["id"], str(folder.parent)), []).append((doc["version"], folder))
    problems = identity_conflicts(locks)
    for (kind, pid, _), versions in by_id.items():
        versions.sort(key=lambda v: [int(x) for x in v[0].split("-")[0].split(".")])
        for (old_version, old_dir), (new_version, new_dir) in zip(versions, versions[1:]):
            new_locks = pinned_by.get(new_dir.resolve())
            if not new_locks:
                continue  # `packages.py check` reports a version no lock pins
            old_locks = pinned_by.get(old_dir.resolve()) or [None]
            try:
                report = run(old_dir, new_dir, new_locks[0], old_locks[0])
            except (ValueError, FileNotFoundError, KeyError) as err:
                problems.append(f"{kind} {pid} {old_version} to {new_version}: not compared: {err}")
                continue
            if not report["accepted"]:
                problems.append(refusal(report))
    by_definition = {}
    for lock in locks:
        by_definition.setdefault(lock["id"], []).append(lock)
    for versions in by_definition.values():
        versions.sort(key=lambda x: [int(v) for v in x["version"].split("-")[0].split(".")])
        for old, new in zip(versions, versions[1:]):
            try:
                report = lock_compare({k: v for k, v in old.items() if k != "dir"}, {k: v for k, v in new.items() if k != "dir"},
                                      old["dir"], new["dir"], run)
            except (ValueError, FileNotFoundError, KeyError) as err:
                problems.append(f"definition {old['id']} {old['version']} to {new['version']}: not compared: {err}")
                continue
            if not report["accepted"]:
                problems.append(refusal(report))
    return problems


def self_test() -> list[str]:
    """On a copy of scheduling.shifts' min_rest part: a changed meaning is refused as a patch and accepted as a
    minor before 1.0; from 1.0 a changed module whose old cases all pass still needs a major version; a new
    description alone is a patch."""
    failures = []
    source = packages.ROOT / "problems" / "scheduling.shifts"
    lock_dir = source / "0.3.0"
    part = source / "constraints" / "min_rest" / "0.1.0"
    with tempfile.TemporaryDirectory() as tmp:
        def variant(version: str, edit) -> Path:
            folder = Path(tmp) / version
            shutil.copytree(part, folder)
            doc = packages.read_json(folder / "constraint.json")
            doc["version"] = version
            edit(folder, doc)
            if doc.get("module"):
                doc["module"]["digest"] = file_digest((folder / doc["module"]["path"]).read_bytes())
            packages.write_json(folder / "constraint.json", doc)
            return folder

        def meaning(folder, doc):
            # Rest is now measured from the start of the earlier shift: every short rest gets longer.
            module = folder / doc["module"]["path"]
            text = module.read_text(encoding="utf-8")
            module.write_text(text.replace('later["start"] - earlier["end"]', 'later["start"] - earlier["start"]'), encoding="utf-8")

        def wording(folder, doc):
            doc["description"] = doc["description"] + " Shifts in the history count."

        def silent(folder, doc):
            module = folder / doc["module"]["path"]
            module.write_text(module.read_text(encoding="utf-8") + "\n# A comment: the module's bytes change, its answers do not.\n", encoding="utf-8")

        def absent(folder, doc):
            doc["parameterFields"][0]["whenAbsent"] = "No rest is required."

        def located(folder, doc):
            doc["location"] = "The later of the two shifts."

        expectations = [
            ("0.1.1", meaning, False, "a changed meaning as a patch"),
            ("0.2.0", meaning, True, "a changed meaning as a minor, before 1.0"),
            ("0.1.2", wording, True, "a new description as a patch"),
            ("0.1.3", absent, False, "a changed whenAbsent as a patch"),
            ("0.1.4", located, False, "a changed location as a patch"),
        ]
        for version, edit, accepted, what in expectations:
            report = compare(part, variant(version, edit), lock_dir)
            if report["accepted"] != accepted:
                failures.append(f"bump check self-test: {what} was {'accepted' if report['accepted'] else 'refused'}")
        # From 1.0: the same part at 1.0.0 and 1.1.0 whose module changed but answers every case the same.
        old = variant("1.0.0", lambda folder, doc: None)
        report = compare(old, variant("1.1.0", silent), lock_dir)
        if report["accepted"]:
            failures.append("bump check self-test: from 1.0, a changed module was approved on cases alone")
        report = compare(old, variant("2.0.0", silent), lock_dir)
        if not report["accepted"]:
            failures.append("bump check self-test: from 1.0, a changed module was refused as a major version")

        # From 1.0: a base that adds an optional input field, its module unchanged, is a minor version.
        base_dir = source / "base" / "0.3.0"

        def base_variant(version, edit):
            folder = Path(tmp) / f"base-{version}"
            shutil.copytree(base_dir, folder)
            doc = packages.read_json(folder / "base.json")
            doc["version"] = version
            edit(folder, doc)
            doc["module"]["digest"] = file_digest((folder / doc["module"]["path"]).read_bytes())
            packages.write_json(folder / "base.json", doc)
            return folder

        def skills(folder, doc):
            employee = doc["inputSchema"]["properties"]["employees"]["items"]["properties"]
            employee["skills"] = {"type": "array", "items": {"type": "string", "minLength": 1}}
            doc["inputFields"].append({"path": "/employees/-/skills", "description": "What the employee is trained for.",
                                       "unit": None, "presence": "optional", "requiredBy": [], "requiredWhenSoft": [],
                                       "whenAbsent": "No skills.", "whenEmpty": "No skills."})

        def skills_and_module(folder, doc):
            skills(folder, doc)
            module = folder / doc["module"]["path"]
            module.write_text(module.read_text(encoding="utf-8") + "\n# reads the new field\n", encoding="utf-8")

        base_one = base_variant("1.0.0", lambda folder, doc: None)
        if not compare(base_one, base_variant("1.1.0", skills), lock_dir)["accepted"]:
            failures.append("bump check self-test: from 1.0, a base adding an optional field was refused as a minor version")
        if compare(base_one, base_variant("1.2.0", skills_and_module), lock_dir)["accepted"]:
            failures.append("bump check self-test: from 1.0, a base adding a field and changing its module was accepted as a minor version")

    # Locks: the definition's version moves at least as far as its pins.
    lock = packages.read_json(lock_dir / "lock.json")


    vectors = json.loads(Path(__file__).with_name("versioning.json").read_text())
    for key, value, allowed in vectors["schema"]:
        assert (patch_shape({"inputSchema": {key: value}}) == patch_shape({"inputSchema": {}})) == allowed
    for key, before, after in vectors["literals"]:
        assert patch_shape({"inputSchema": {key: before}}) != patch_shape({"inputSchema": {key: after}})
    for range_text, version, taken in vectors["caret"]:
        assert packages.caret(range_text, version) == taken, (range_text, version)
    for role, fresh, allowed in vectors["locks"]:
        candidate = json.loads(json.dumps(lock))
        candidate["version"] = "0.4.0"
        pin = candidate[role][0] if isinstance(candidate[role], list) else candidate[role]
        pin["digest"]["sha256"] = "f" * 64
        if fresh:
            pin["version"] = "0.9.0"
        report = lock_compare(lock, candidate)
        assert report["accepted"] == allowed
        assert ("IDENTITY_CONFLICT" in str(report["findings"])) != allowed

    def lock_variant(version, edit):
        new = json.loads(json.dumps(lock))
        new["version"] = version
        edit(new)
        return new

    def moved(version):
        def edit(new):
            pin = next(p for p in new["constraints"] if p["id"] == "min_rest")
            pin["version"], pin["digest"] = version, {"sha256": "0" * 64}
        return edit

    def added(new):
        new["constraints"].append({"id": "com.example/max_hours_per_week", "version": "0.1.0", "digest": {"sha256": "0" * 64}})

    def removed(new):
        new["constraints"] = [p for p in new["constraints"] if p["id"] != "min_rest"]

    def assembler_moved(version):
        def edit(new):
            new["assembler"] = {**new["assembler"], "version": version, "digest": {"sha256": "1" * 64}}
        return edit

    lock_expectations = [
        ("0.3.1", moved("0.2.0"), False, "a pin moved by a minor version, in a patch of the definition"),
        ("0.4.0", moved("0.2.0"), True, "a pin moved by a minor version, in a minor version before 1.0"),
        ("0.3.1", moved("0.1.1"), True, "a pin moved by a patch, in a patch of the definition"),
        ("0.3.1", added, False, "an added part, in a patch of the definition"),
        ("0.4.0", added, True, "an added part, in a minor version"),
        ("0.3.1", removed, False, "a removed part, in a patch of the definition"),
        ("0.3.1", assembler_moved("0.3.0"), False, "an assembler moved by a minor version, in a patch of the definition"),
        ("0.4.0", assembler_moved("0.3.0"), True, "an assembler moved by a minor version, in a minor version before 1.0"),
    ]
    for version, edit, accepted, what in lock_expectations:
        report = lock_compare(lock, lock_variant(version, edit))
        if report["accepted"] != accepted:
            failures.append(f"bump check self-test: {what} was {'accepted' if report['accepted'] else 'refused'}")
    at_one = lock_variant("1.0.0", lambda new: None)
    one_removed = lock_variant("1.1.0", removed)
    one_removed["base"] = at_one["base"]
    if lock_compare(at_one, one_removed)["accepted"]:
        failures.append("bump check self-test: from 1.0, a removed part was accepted in a minor version of the definition")

    # From 1.0: a base pin moved by a minor version (which the base's own check accepts only for added optional
    # fields, its module unchanged) is a minor version of the definition; a part pin moved so is not.
    def pinned(kind, version):
        def edit(new):
            pin = new["base"] if kind == "base" else next(p for p in new["constraints"] if p["id"] == "min_rest")
            pin["version"], pin["digest"] = version, file_digest(f"{kind} {version}".encode("utf-8"))
        return edit

    base_at_one = lock_variant("1.0.0", pinned("base", "1.0.0"))
    if not lock_compare(base_at_one, lock_variant("1.1.0", pinned("base", "1.1.0")))["accepted"]:
        failures.append("bump check self-test: from 1.0, a base pin moved by a minor version was refused in a minor version of the definition")
    if lock_compare(base_at_one, lock_variant("1.0.1", pinned("base", "1.1.0")))["accepted"]:
        failures.append("bump check self-test: a base pin moved by a minor version was accepted in a patch of the definition")
    part_at_one = lock_variant("1.0.0", pinned("constraint", "1.0.0"))
    if lock_compare(part_at_one, lock_variant("1.1.0", pinned("constraint", "1.1.0")))["accepted"]:
        failures.append("bump check self-test: from 1.0, a part pin moved by a minor version was accepted in a minor version of the definition")
    with tempfile.TemporaryDirectory() as tmp:
        failures += layout_tests(Path(tmp))
    return failures


def layout_tests(tmp: Path) -> list[str]:
    """On copies of scheduling.shifts laid out as a definition's folders: a part whose only change is its base range
    is a patch when its answers stay the same under each base; a lock's moved pins are checked, so a pin's claimed
    version is not trusted; and a metric a new version adds leaves old cases and combination cases kept."""
    failures = []
    source = packages.ROOT / "problems" / "scheduling.shifts"
    lock_030 = source / "0.3.0"
    template = packages.read_json(lock_030 / "lock.json")
    repo_base, min_rest = source / "base" / "0.3.0", source / "constraints" / "min_rest" / "0.1.0"

    def version_of(src: Path, home: Path, version: str, edit=None, base_range=None) -> Path:
        kind, doc = packages.document(src)
        rest = Path("base") if kind == "base" else Path(packages.KIND_FOLDER[kind]) / doc["id"]
        folder = home / "scheduling.shifts" / rest / version
        shutil.copytree(src, folder)
        doc["version"] = version
        if base_range:
            doc["base"]["version"] = base_range
        if edit:
            edit(folder, doc)
        packages.write_json(folder / packages.DOC_NAME[kind], doc)
        packages.seal_package(folder, check=False)
        return folder

    def lock_at(home: Path, version: str, base: Path, objectives=(), constraints=(), combinations=None) -> Path:
        folder = home / "scheduling.shifts" / version
        folder.mkdir(parents=True)
        if combinations:
            shutil.copytree(combinations, folder / "combinations")

        def pin(f):
            _, doc = packages.document(f)
            return {"id": doc["id"], "version": doc["version"], "digest": digest(doc)}

        packages.write_json(folder / "lock.json", {**template, "version": version, "base": pin(base), "cases": [],
                                                   "objectives": [pin(f) for f in objectives],
                                                   "constraints": [pin(f) for f in constraints]})
        packages.seal_lock(folder, check=False)
        return folder

    def meaning(folder, doc):
        module = folder / doc["module"]["path"]
        module.write_text(module.read_text(encoding="utf-8").replace('later["start"] - earlier["end"]', 'later["start"] - earlier["start"]'), encoding="utf-8")

    def later_ends(folder, doc):  # every shift ends an hour later: rests are shorter
        module = folder / doc["module"]["path"]
        module.write_text(module.read_text(encoding="utf-8").replace('"end": base + end + (1440', '"end": base + end + 60 + (1440'), encoding="utf-8")

    def expect(what, report, accepted, required=None):
        if report["accepted"] != accepted or (required and report["required"] != required):
            failures.append(f"bump check self-test: {what} was {'accepted' if report['accepted'] else 'refused'}, "
                            f"needing a {report['required']} version ({'; '.join(report['findings'])})")

    # A part re-released for a new base, its module, declarations and answers the same: a patch.
    home = tmp / "range"
    lock_040 = lock_at(home, "0.4.0", version_of(repo_base, home, "0.4.0"), (),
                       [version_of(min_rest, home, "0.1.1", base_range="^0.4.0")])
    expect("a part whose only change is its base range, as a patch", compare(min_rest, home / "scheduling.shifts/constraints/min_rest/0.1.1", lock_040), True, "patch")
    expect("a part whose base range and module changed, as a patch",
           compare(min_rest, version_of(min_rest, home, "0.1.2", meaning, "^0.4.0"), lock_040), False, "minor")
    lock_050 = lock_at(home, "0.5.0", version_of(repo_base, home, "0.5.0", later_ends), (),
                       [version_of(min_rest, home, "0.1.3", base_range="^0.5.0")])
    expect("a part whose base range changed and whose case the new base answers differently, as a patch",
           compare(min_rest, home / "scheduling.shifts/constraints/min_rest/0.1.3", lock_050), False, "minor")
    try:
        packages.Resolved(lock_040, overrides={("constraint", "min_rest"): min_rest})
        failures.append("bump check self-test: a part was pinned with a base its range does not take")
    except ValueError as err:
        if "min_rest 0.1.0 is written for base" not in str(err):
            failures.append(f"bump check self-test: the refusal names another version of the part: {err}")

    # A lock's moved pin is checked against the version the earlier lock pinned.
    home = tmp / "pins"
    others = [packages.package_dir(k, "scheduling.shifts", p["id"], p["version"]) for k, p in pins(template) if k == "constraint" and p["id"] != "min_rest"]
    objectives = [packages.package_dir("objective", "scheduling.shifts", p["id"], p["version"]) for p in template["objectives"]]
    old = (template, lock_030)
    for version, part_version, accepted in (("0.3.1", "0.1.1", False), ("0.4.0", "0.2.0", True)):
        new_dir = lock_at(home, version, repo_base, objectives, [version_of(min_rest, home, part_version, meaning)] + others, lock_030 / "combinations")
        report = lock_compare(old[0], packages.read_json(new_dir / "lock.json"), old[1], new_dir)
        expect(f"a lock pinning a part whose changed meaning claims {part_version}, in a {claimed('0.3.0', version)} version", report, accepted)
    if lock_compare(old[0], packages.read_json(home / "scheduling.shifts/0.3.1/lock.json"))["accepted"] is not True:
        failures.append("bump check self-test: without the locks' folders, the pins' versions are no longer taken as claimed")

    # From 1.0: a base that changes its module and claims a minor version is refused in the lock too.
    home = tmp / "one"
    part_one = version_of(min_rest, home, "1.0.0", base_range="^1.0.0")
    one = lock_at(home, "1.0.0", version_of(repo_base, home, "1.0.0"), (), [part_one])

    def skills(folder, doc):
        employee = doc["inputSchema"]["properties"]["employees"]["items"]["properties"]
        employee["skills"] = {"type": "array", "items": {"type": "string", "minLength": 1}}
        doc["inputFields"].append({"path": "/employees/-/skills", "description": "What the employee is trained for.",
                                   "unit": None, "presence": "optional", "requiredBy": [], "requiredWhenSoft": [],
                                   "whenAbsent": "No skills.", "whenEmpty": "No skills."})

    def skills_and_rule(folder, doc):
        skills(folder, doc)
        later_ends(folder, doc)

    for version, edit, accepted in (("1.1.0", skills, True), ("1.2.0", skills_and_rule, False)):
        new_dir = lock_at(home, version, version_of(repo_base, home, version, edit), (), [part_one])
        expect(f"from 1.0, a lock whose base {version} {'only adds an optional field' if accepted else 'also changes its module'}, as a minor version",
               lock_compare(packages.read_json(one / "lock.json"), packages.read_json(new_dir / "lock.json"), one, new_dir), accepted)

    # A metric a new version adds: old cases kept with the metric's entries added are kept.
    home = tmp / "metric"

    def short_rests(folder, doc):
        module = folder / doc["module"]["path"]
        module.write_text(module.read_text(encoding="utf-8").replace(
            "METRICS = {}", 'METRICS = {"short_rests": lambda view, parameters: {"value": len(measure(view, {"minutes": 660})["locations"]), "reason": None}}'), encoding="utf-8")
        doc["metrics"] = [{"id": "short_rests", "description": "Rests shorter than 11 hours.", "unit": "1",
                           "direction": None, "tolerance": {"relative": 0, "absolute": 0}}]

    part = version_of(min_rest, home, "0.2.0", short_rests)
    new_dir = lock_at(home, "0.4.0", repo_base, objectives, [part] + others, lock_030 / "combinations")
    evaluate = packages.load_evaluator(packages.Resolved(new_dir))
    for case_file in (part / "cases").glob("*.json"):
        case = packages.read_json(case_file)
        if not assembler.schema_case(case):
            case["expected"]["metrics"] = packages.projection("constraint", packages.document(part)[1], evaluate(packages.fresh(case["request"])))["metrics"]
        packages.write_json(case_file, case)
    for case_file in (new_dir / "combinations").glob("*.json"):
        case = packages.read_json(case_file)
        if case["expected"]["metrics"]:
            case["expected"]["metrics"] = evaluate(packages.fresh(case["request"]))["metrics"]
        packages.write_json(case_file, case)
    packages.seal_package(part, check=False)
    packages.seal_lock(new_dir, check=False)
    report = compare(min_rest, part, new_dir)
    expect("a part that adds a metric, its old cases listing it", report, True, "minor")
    if any(f.startswith("old cases changed") for f in report["findings"]):
        failures.append("bump check self-test: old cases that only list an added metric were counted as changed")
    report = lock_compare(template, packages.read_json(new_dir / "lock.json"), lock_030, new_dir)
    if any(f.startswith("combination cases changed") for f in report["findings"]):
        failures.append("bump check self-test: combination cases that only list an added metric were counted as changed")
    changed = new_dir / "combinations" / "ranked.json"
    case = packages.read_json(changed)
    case["expected"]["metrics"][0]["value"] += 1
    packages.write_json(changed, case)
    packages.seal_lock(new_dir, check=False)
    report = lock_compare(template, packages.read_json(new_dir / "lock.json"), lock_030, new_dir)
    if not any(f.startswith("combination cases changed") for f in report["findings"]):
        failures.append("bump check self-test: a combination case whose number changed was counted as kept")
    return failures


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        failures = self_test()
        print("\n".join(failures) or "bump check self-test: a patch is refused for a changed meaning or meaning text; from 1.0, a base may add an optional field in a minor version and a changed module needs a major one; a part whose only change is its base range is a patch when its answers stay the same under each base; a definition's version moves at least as far as its pins and its assembler, each moved pin checked against the earlier one, and from 1.0 a base pin's minor version is a minor version of the definition; a metric a new version adds leaves old cases and combination cases kept")
        return 1 if failures else 0
    if len(argv) == 2 and all((Path(a) / "lock.json").is_file() for a in argv):
        old, new = (Path(a) for a in argv)
        report = lock_compare(packages.read_json(old / "lock.json"), packages.read_json(new / "lock.json"), old, new)
        verdict = "accepted" if report["accepted"] else f"refused: the change needs a {report['required']} version"
        print(f"{report['package']} {report['from']} to {report['to']}: a {report['claimed']} bump; {verdict}")
        for finding in report["findings"]:
            print(f"  {finding}")
        return 0 if report["accepted"] else 1
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    report = compare(*(Path(a) for a in argv))
    verdict = "accepted" if report["accepted"] else f"refused: the change needs a {report['required']} version"
    print(f"{report['package']} {report['from']} to {report['to']}: a {report['claimed']} bump; {verdict}")
    for finding in report["findings"]:
        print(f"  {finding}")
    print(f"  {report['casesRun']} cases run against both")
    return 0 if report["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
