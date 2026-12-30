"""Bases, parts and locks: seal their digests, resolve a lock, build the Problem Definition package it pins with
the assembler it pins (scripts/assembler.py), and check every base, part and lock. Python standard library only.

    python3 scripts/packages.py seal              fill every module, case, pin and assembler digest
    python3 scripts/packages.py assemble          build every lock's package beside it
    python3 scripts/packages.py check             what `npm run check` runs; writes nothing

Layout (problem-definitions.mdx, "Bases, parts and locks"), under problems/ and examples/definitions/, or, for an
example with scripts of its own such as examples/definitions/bin-packing/, under the folder above its lock's
`{definition id}/{version}/`:

    {base id}/base/{version}/base.json, base.py, cases/
    {base id}/constraints/{part id}/{version}/constraint.json, measure.py, cases/
    {base id}/objectives/{part id}/{version}/objective.json, measure.py, cases/
    {definition id}/{version}/lock.json, combinations/ (the lock's combination cases), and beside them the
        assembled definition.json, evaluator.py and cases/

A part ID with a vendor prefix, `com.example/max_hours_per_week`, is two folders. Digests: a pin names a
document, by the SHA-256 of its RFC 8785 form; a path names a file, by the SHA-256 of its bytes; the lock's
`assembler` names scripts/assembler.py by its bytes.

`check` refuses, and exits 1, when:
- a module, a case, a pin or the assembler does not match its digest, a part's base range does not take the
  pinned base, or a lock pins a part of a kind, or a document uses a required extension, this tool does not
  know;
- building a lock again with the assembler it pins does not give the published package (assembly is a
  reproducible build: the same assembler and lock always give the same package): evaluator.py, the pinned
  assembler's output, byte for byte; definition.json and the cases equal as JSON values, in their RFC 8785 form,
  with the digests definition.json gives its files set aside, since they are of the files' bytes as written;
- a base's or a part's case selects anything but that part, or its input has a field of another part, or the
  assembled Evaluator of a lock that pins the package does not give the case's expected answer for what the
  package defines (validity, issues by code, path and rule, the package's metrics, its constraint entries),
  numbers within the definition's agreement tolerances;
- a lock's combination case selects fewer than two parts (one, when the lock pins only one), or the Evaluator does
  not give its whole expected response, the combined objective included, within the same tolerances; or a lock pins two parts or more and one
  is in none of its combination cases;
- a case that states its input and selection admit no plan (`expected.infeasible`) is not accepted, carries a
  plan that keeps every hard instance, gives neither or both of a conflict set and a reason, or names a member
  that is not a hard instance of its selection; or its conflict set does not hold when every solution of its
  input that the base's module lists (`solutions`) is tried, or is not minimal when it says so;
- a part breaks the input rules: a public part adds only optional fields and no vendor data key; a vendor
  part adds no field and only keys under its own prefix; no two pinned parts add the same field or key; and
  the assembled Evaluator answers every case the same with vendor data added under a key no part declares,
  and with each declared key, holding a value its schema accepts or one it refuses, added to a request that
  does not select the part that reads it;
- a package changed under the same version, or with too small a version bump (see bump_check);
- a definition package (definition.json) without a lock beside it is not a version published whole before the first release,
  as problems/published-whole.json lists them by ID, version and digest; or a lock is the same version, or a
  patch, of a version published whole: built from a lock, definition.json gains its lock, which a patch may not
  add, so the next version of a definition published whole is at least a new minor version
  (problem-definitions.mdx, "Versions published whole").
"""

from __future__ import annotations

import copy
import json
import re
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembler  # noqa: E402
from canonical import canonical, digest, file_digest, load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ROOTS = [ROOT / "problems", ROOT / "examples" / "definitions"]
ASSEMBLER = Path(__file__).resolve().parent / "assembler.py"
DOC_NAME = {"base": "base.json", "constraint": "constraint.json", "objective": "objective.json"}
KIND_FOLDER = {"constraint": "constraints", "objective": "objectives"}
VENDOR_DATA_REF = "https://optimizationcontextprotocol.io/schemas/draft/core.json#/$defs/VendorData"
# The one ID grammar of `{vendor-prefix}/{name}` (core.ts, VendorId).
VENDOR_ID = re.compile(r"^([a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+)/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")
NOISE_KEY = "org.example.check/noise"
PUBLISHED_WHOLE = ROOT / "problems" / "published-whole.json"


def read_json(path: Path):
    return load(path.read_text(encoding="utf-8"))


def dumps(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(value), encoding="utf-8", newline="\n")


def relative(path: Path) -> str:
    """A path as messages give it: from the repository's root, or whole when it is elsewhere."""
    resolved = Path(path).resolve()
    return (resolved.relative_to(ROOT) if resolved.is_relative_to(ROOT) else resolved).as_posix()


# --- Finding documents -----------------------------------------------------------------------------------


def package_dir(kind: str, base_id: str, pid: str | None, version: str, roots: list[Path] = ROOTS) -> Path:
    """The folder of a base or a part, in the first root that has it."""
    tail = Path(base_id) / "base" / version if kind == "base" else Path(base_id) / KIND_FOLDER[kind] / pid / version
    for root in roots:
        if (root / tail / DOC_NAME[kind]).exists():
            return root / tail
    raise FileNotFoundError(f"no {kind} {pid or base_id} {version} under {', '.join(relative(r) for r in roots)}")


def lock_roots(lock_dir: Path, lock: dict) -> list[Path]:
    """Where a lock's base and parts are found: the folder above its `{definition id}/{version}/`, then ROOTS. An
    example with scripts of its own, such as examples/definitions/bin-packing/, keeps its documents in its folder."""
    own = Path(lock_dir).resolve().parents[len(lock["id"].split("/"))]
    return [own] + [r for r in ROOTS if r.resolve() != own]


def all_packages() -> list[Path]:
    found = []
    for root in ROOTS:
        for name in DOC_NAME.values():
            found += [p.parent for p in root.rglob(name) if "cases" not in p.parent.parts]
    return sorted(found)


def all_locks() -> list[Path]:
    return sorted(p.parent for root in ROOTS for p in root.rglob("lock.json"))


def locks_pinning(folder: Path, near: Path) -> list[Path]:
    """The locks that pin the base or part in `folder`, found where a lock at `near` finds its documents: the
    folder above its `{definition id}/{version}/`, then ROOTS."""
    kind, doc = document(folder)
    near_lock = read_json(Path(near) / "lock.json")
    found = []
    for root in lock_roots(near, near_lock):
        for lock_dir in sorted(p.parent for p in root.rglob("lock.json")):
            lock = read_json(lock_dir / "lock.json")
            if lock["base"]["id"] != near_lock["base"]["id"] or lock_dir in found:
                continue
            for k, pin in pins(lock):
                if k != kind or pin["id"] != doc["id"] or pin["version"] != doc["version"]:
                    continue
                try:
                    there = package_dir(kind, lock["base"]["id"], pin["id"], pin["version"], lock_roots(lock_dir, lock))
                except FileNotFoundError:
                    continue
                if there.resolve() == Path(folder).resolve():
                    found.append(lock_dir)
    return found


def document(folder: Path) -> tuple[str, dict]:
    for kind, name in DOC_NAME.items():
        if (folder / name).exists():
            return kind, read_json(folder / name)
    raise FileNotFoundError(f"{relative(folder)} has no base or part document")


# --- Sealing ----------------------------------------------------------------------------------------------


def listed_cases(folder: Path, subfolder: str) -> list[dict]:
    """Every case file in a subfolder, in name order, with the SHA-256 of its bytes and its layer."""
    files = sorted((folder / subfolder).glob("*.json")) if (folder / subfolder).exists() else []
    return [{"path": f"{subfolder}/{p.name}", "digest": file_digest(p.read_bytes()), "layer": read_json(p)["layer"]}
            for p in files]


def seal_package(folder: Path, check: bool) -> list[str]:
    """A base's or a part's module and case digests: the SHA-256 of each file's bytes."""
    kind, doc = document(folder)
    stale = []
    if doc.get("module"):
        found = file_digest((folder / doc["module"]["path"]).read_bytes())
        if doc["module"]["digest"] != found:
            stale.append(relative(folder / doc["module"]["path"]))
            doc["module"]["digest"] = found
    cases = listed_cases(folder, "cases")
    if cases != doc["cases"]:
        stale.append(f"{relative(folder / DOC_NAME[kind])} (cases)")
        doc["cases"] = cases
    if stale and not check:
        write_json(folder / DOC_NAME[kind], doc)
    return stale


def seal_lock(folder: Path, check: bool) -> list[str]:
    """A lock's pins (the SHA-256 of each pinned document's RFC 8785 form), its assembler (of the assembler's
    bytes) and its combination cases (of each file's bytes)."""
    lock = read_json(folder / "lock.json")
    stale = []
    base_id = lock["base"]["id"]
    roots = lock_roots(folder, lock)
    for kind, pin in pins(lock):
        want = digest(read_json(package_dir(kind, base_id, pin["id"], pin["version"], roots) / DOC_NAME[kind]))
        if pin["digest"] != want:
            stale.append(f"{relative(folder / 'lock.json')}: {kind} {pin['id']} {pin['version']}")
            pin["digest"] = want
    want = {"id": assembler.ID, "version": assembler.VERSION, "digest": file_digest(ASSEMBLER.read_bytes())}
    if lock["assembler"] != want:
        stale.append(f"{relative(folder / 'lock.json')}: assembler")
        lock["assembler"] = want
    cases = listed_cases(folder, "combinations")
    if cases != lock["cases"]:
        stale.append(f"{relative(folder / 'lock.json')} (cases)")
        lock["cases"] = cases
    if stale and not check:
        write_json(folder / "lock.json", lock)
    return stale


def pins(lock: dict):
    yield "base", lock["base"]
    for p in lock["objectives"]:
        yield "objective", p
    for p in lock["constraints"]:
        yield "constraint", p


# --- Resolving a lock ---------------------------------------------------------------------------------------


def version_key(version: str) -> tuple[list[int], list[tuple]]:
    """A version's numbers, and its pre-release identifiers in SemVer's order: numbers by value, before words."""
    numbers, _, pre = version.partition("-")
    return [int(x) for x in numbers.split(".")], \
        [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in pre.split(".") if pre]


def caret(range_text: str, version: str) -> bool:
    """npm's and Cargo's caret ranges, which allow changes that do not modify the left-most non-zero part:
    ^1.2.0 is >=1.2.0 <2.0.0; ^0.3.0 is >=0.3.0 <0.4.0; ^0.0.3 is >=0.0.3 <0.0.4, that is 0.0.3 only. A pre-release
    is taken only by a range that names one of the same x.y.z: ^0.3.0-beta.1 takes 0.3.0-beta.2, and ^0.3.0 does
    not. Without a caret, one exact version."""
    if not range_text.startswith("^"):
        return range_text == version
    (want, want_pre), (have, have_pre) = version_key(range_text[1:]), version_key(version)
    if have_pre and not (want_pre and have == want and have_pre >= want_pre):
        return False
    if have < want:
        return False
    fixed = next((n for n, part in enumerate(want) if part > 0), 2) + 1  # up to the left-most non-zero part
    return have[:fixed] == want[:fixed]


def required_extensions(label: str, doc: dict) -> list[str]:
    """This tool knows no extension, so a document that requires one is refused; an optional one changes nothing."""
    return [f"{label} requires the extension {key}, which this tool does not know"
            for key, ext in (doc.get("extensions") or {}).items() if ext.get("required")]


class Resolved:
    """A lock with its documents, module sources and case files, every digest checked."""

    def __init__(self, lock_dir: Path, overrides: dict | None = None):
        """overrides: {(kind, id): folder} used in place of a pin, unchecked (the version-bump check)."""
        self.lock_dir = Path(lock_dir)
        self.lock = read_json(self.lock_dir / "lock.json")
        self.digest = digest(self.lock)
        overrides = overrides or {}
        base_id = self.lock["base"]["id"]
        self.folders, self.docs, self.sources = {}, {}, {}
        problems = required_extensions("the lock", self.lock)
        # Core defines no other part kind, and every pinned part is part of the definition: refused.
        problems += [f"the lock pins a part of kind {other['kind']}, which this tool does not know"
                     for other in self.lock["parts"]]
        pinned = self.lock["assembler"]
        if (pinned["id"], pinned["version"]) != (assembler.ID, assembler.VERSION) or \
                pinned["digest"] != file_digest(ASSEMBLER.read_bytes()):
            problems.append(f"the lock pins the assembler {pinned['id']} {pinned['version']} "
                            f"({pinned['digest']['sha256'][:12]}), which this tool does not have")
        self.assembler_source = ASSEMBLER.read_text(encoding="utf-8")
        roots = lock_roots(self.lock_dir, self.lock)
        for kind, pin in pins(self.lock):
            key = ("base", None) if kind == "base" else (kind, pin["id"])
            folder = overrides.get(key) or package_dir(kind, base_id, pin["id"], pin["version"], roots)
            doc = read_json(folder / DOC_NAME[kind])
            # A document used in place of its pin is named by its own version, not the pin's.
            label = f"{kind} {pin['id']} {doc['version'] if key in overrides else pin['version']}"
            if key not in overrides and (digest(doc) != pin["digest"] or doc["version"] != pin["version"] or doc["id"] != pin["id"]):
                problems.append(f"{label}: the document does not match the lock's pin")
            if kind != "base" and (doc["base"]["id"] != base_id or not caret(doc["base"]["version"], self.lock["base"]["version"])):
                problems.append(f"{label} is written for base {doc['base']['id']} {doc['base']['version']}; the lock pins {base_id} {self.lock['base']['version']}")
            problems += required_extensions(label, doc)
            if doc.get("module"):
                if doc["module"]["runtime"] != assembler.RUNTIME:
                    problems.append(f"{label}: unknown module runtime {doc['module']['runtime']}")
                data = (folder / doc["module"]["path"]).read_bytes()
                if file_digest(data) != doc["module"]["digest"]:
                    problems.append(f"{relative(folder / doc['module']['path'])}: does not match its digest")
                self.sources[key] = data.decode("utf-8")
            for c in doc["cases"]:
                if file_digest((folder / c["path"]).read_bytes()) != c["digest"]:
                    problems.append(f"{relative(folder / c['path'])}: does not match its digest")
            self.folders[key], self.docs[key] = folder, doc
        for c in self.lock["cases"]:
            if file_digest((self.lock_dir / c["path"]).read_bytes()) != c["digest"]:
                problems.append(f"{relative(self.lock_dir / c['path'])}: does not match its digest")
        if problems:
            raise ValueError("; ".join(problems))
        self.base = self.docs[("base", None)]
        self.objectives = [self.docs[("objective", p["id"])] for p in self.lock["objectives"]]
        self.constraints = [self.docs[("constraint", p["id"])] for p in self.lock["constraints"]]

    def packages(self):
        """(key, document, folder) for the base, then each objective, then each constraint, in the lock's order."""
        keys = [("base", None)] + [("objective", d["id"]) for d in self.objectives] + [("constraint", d["id"]) for d in self.constraints]
        return [(k, self.docs[k], self.folders[k]) for k in keys]

    def documents(self):
        return {"base": self.base, "objectives": self.objectives, "constraints": self.constraints}

    def module_sources(self):
        return {("base" if k[0] == "base" else f"{k[0]}:{k[1]}"): v for k, v in self.sources.items()}

    def combination_cases(self):
        """(label, case) for each of the lock's combination cases."""
        return [(relative(self.lock_dir / c["path"]), read_json(self.lock_dir / c["path"])) for c in self.lock["cases"]]

    def case_list(self):
        """What assembler.build takes: (package, file name, case) for every case, in the package's order."""
        out = []
        for (kind, _), doc, folder in self.packages():
            for entry in doc["cases"]:
                out.append(({"kind": kind, "id": doc["id"], "version": doc["version"]}, Path(entry["path"]).name,
                            read_json(folder / entry["path"])))
        lock = {"kind": "lock", "id": self.lock["id"], "version": self.lock["version"]}
        for entry in self.lock["cases"]:
            out.append((lock, Path(entry["path"]).name, read_json(self.lock_dir / entry["path"])))
        return out

    def build(self) -> dict[str, str]:
        return assembler.build(self.lock, self.documents(), self.module_sources(), self.case_list(), self.assembler_source)


def evaluator_namespace(resolved: Resolved) -> dict:
    """The assembled Evaluator's globals in this process, exactly as evaluator.py runs it: `evaluate`, and the
    base's module as `_base`."""
    namespace = {"__name__": "ocp_bundle"}
    source = assembler.evaluator_text(resolved.lock, resolved.documents(), resolved.module_sources(), resolved.assembler_source)
    exec(compile(source, "<evaluator.py>", "exec"), namespace)
    return namespace


def load_evaluator(resolved: Resolved):
    """The assembled Evaluator in this process, exactly as evaluator.py runs it."""
    return evaluator_namespace(resolved)["evaluate"]


def fresh(request):
    return json.loads(json.dumps(request))


# --- A package's cases --------------------------------------------------------------------------------------


def own_metric_ids(kind: str, doc: dict) -> set[str]:
    ids = {m["id"] for m in doc["metrics"]}
    if kind == "objective":
        ids.add(doc["metric"])
    return ids


def projection(kind: str, doc: dict, response: dict) -> dict:
    """What a base's or a part's case expects of a response: what that package defines."""
    ids = own_metric_ids(kind, doc)
    return {
        "valid": response["valid"],
        "metrics": [m for m in response["metrics"] if m["id"] in ids],
        "constraints": response["constraints"],
        "issues": response["issues"],
    }


def issue_keys(issues):
    return sorted(canonical({"code": i["code"], "path": i["path"], "rule": i.get("rule")}) for i in issues)


def within(expected, got, tolerance: dict) -> bool:
    """Equal, with numbers within the tolerance (problem-definitions.mdx, "Tolerances")."""
    if isinstance(expected, bool) or isinstance(got, bool):
        return expected is got
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        return abs(expected - got) <= max(tolerance["absolute"], tolerance["relative"] * max(abs(expected), abs(got)))
    if isinstance(expected, list) and isinstance(got, list):
        return len(expected) == len(got) and all(within(e, g, tolerance) for e, g in zip(expected, got))
    if isinstance(expected, dict) and isinstance(got, dict):
        return expected.keys() == got.keys() and all(within(expected[k], got[k], tolerance) for k in expected)
    return expected == got


def agrees(name: str, expected, got, definition: dict, request: dict) -> bool:
    """Whether one field of a response agrees with the expected one: each metric and constraint entry, in order,
    within its own agreement tolerance or the definition's, and the combined objective within its form's."""
    default = definition["tolerance"]
    if name == "combinedObjective":
        forms = {f["form"]: f for f in definition["combinedObjectiveForms"]}
        form = forms["lexicographic"] if isinstance(expected, list) else definition["combinedObjective"]
        return within(expected, got, form.get("tolerance") or default)
    own = {d["id"]: d.get("tolerance") or default for d in definition[name]}
    if name == "constraints":
        own = {c["instanceId"]: own.get(c["id"], default) for c in request["constraints"]}
    key = "id" if name == "metrics" else "instanceId"
    return len(expected) == len(got) and all(within(e, g, own.get(e.get(key), default)) for e, g in zip(expected, got))


def expectation_differs(expected: dict, got: dict, definition: dict, request: dict) -> str | None:
    """Where a response differs from what a case expects: validity, issues by code, path and rule, and each of the
    metrics, the constraint entries and the combined objective that the expectation has, numbers within the
    agreement tolerances of the definition."""
    if expected["valid"] != got["valid"]:
        return f"valid is {got['valid']}, expected {expected['valid']}"
    if issue_keys(expected["issues"]) != issue_keys(got["issues"]):
        return f"issues {issue_keys(got['issues'])}, expected {issue_keys(expected['issues'])}"
    for name in ("metrics", "constraints", "combinedObjective"):
        if name in expected and canonical(expected[name]) != canonical(got[name]) and \
                not agrees(name, expected[name], got[name], definition, request):
            return f"{name} differ: {canonical(got[name])}, expected {canonical(expected[name])}"
    return None


schema_case = assembler.schema_case


def selection_problem(kind: str, doc: dict, request: dict, known: set[str]) -> str | None:
    """A base's case selects no part; a part's selects that part only, or nothing (to show what the part's own
    fields and metrics mean when it is not selected)."""
    chosen = [o["id"] for o in request["objectives"]] + [c["id"] for c in request["constraints"]]
    if kind == "base":
        # It may select an ID no part has, to show how an unknown ID is answered.
        parts = sorted({x for x in chosen if x in known})
        return f"a base case selects {', '.join(parts)}" if parts else None
    others = sorted({x for x in chosen if x != doc["id"]})
    if others:
        return f"a {kind} case selects {', '.join(others)}"
    return None


def present(value, path: str) -> bool:
    """Whether an input has the field at a pointer (`-` for any array item)."""
    steps = [s for s in path.strip("/").split("/") if s]

    def walk(node, rest):
        if not rest:
            return True
        step, tail = rest[0], rest[1:]
        if step == "-":
            return isinstance(node, list) and any(walk(item, tail) for item in node)
        return isinstance(node, dict) and step in node and walk(node[step], tail)

    return walk(value, steps)


# --- Assembly ------------------------------------------------------------------------------------------------


def assembled_files(resolved: Resolved) -> tuple[dict[str, str], list[str]]:
    """The assembled package's files {name: text}, and every case whose expectation fails."""
    files = resolved.build()
    evaluate = load_evaluator(resolved)
    definition = json.loads(files["definition.json"])
    failures = []
    known = {d["id"] for d in resolved.objectives + resolved.constraints}
    for (kind, _), doc, folder in resolved.packages():
        for entry in doc["cases"]:
            case = read_json(folder / entry["path"])
            label = relative(folder / entry["path"])
            problem = selection_problem(kind, doc, case["request"], known)
            if problem:
                failures.append(f"{label}: {problem}")
            if schema_case(case):
                continue
            answer = projection(kind, doc, evaluate(fresh(case["request"])))
            differs = expectation_differs(case["expected"], answer, definition, case["request"])
            if differs:
                failures.append(f"{label}: {differs}")
    covered = set()
    for label, case in resolved.combination_cases():
        chosen = {o["id"] for o in case["request"]["objectives"]} | {c["id"] for c in case["request"]["constraints"]}
        covered |= chosen & known
        if len(chosen & known) < min(2, len(known)):  # a definition with one part has nothing to combine
            failures.append(f"{label}: a combination case selects at least two parts")
        if schema_case(case):
            failures.append(f"{label}: a combination case is run, so it cannot break a schema")
            continue
        differs = expectation_differs(case["expected"], evaluate(fresh(case["request"])), definition, case["request"])
        if differs:
            failures.append(f"{label}: {differs}")
    for pid in sorted(known - covered) if len(known) > 1 else ():
        failures.append(f"{relative(resolved.lock_dir / 'lock.json')}: {pid} is in none of the lock's combination cases")
    return files, failures


def assemble(lock_dir: Path, check: bool) -> list[str]:
    """Write, or with check compare, the assembled package beside the lock. Returns what is stale."""
    files, failures = assembled_files(Resolved(lock_dir))
    stale = []
    existing = {f"cases/{p.name}" for p in (lock_dir / "cases").glob("*.json")} if (lock_dir / "cases").exists() else set()
    for name in sorted(existing - set(files)):
        stale.append(f"{relative(lock_dir / name)} is not assembled from the lock")
        if not check:
            (lock_dir / name).unlink()
    for name, text in files.items():
        path = lock_dir / name
        if not path.exists() or path.read_bytes() != text.encode("utf-8"):
            if check and path.exists() and name.endswith(".json") and same_document(path.read_text(encoding="utf-8"), text):
                continue  # the same JSON value, written in another spelling
            stale.append(f"{relative(path)} differs from the assembly")
            if not check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode("utf-8"))
    return failures + (stale if check else [])


def same_document(published: str, assembled: str) -> bool:
    """Whether two JSON files of a package hold the same document: equal in their RFC 8785 form, with the
    digests definition.json gives its files (the Evaluator's and each case's, of their bytes) set aside."""
    def shape(value):
        if isinstance(value, dict) and value.get("kind") == "ProblemDefinition":
            value = copy.deepcopy(value)
            for entry in [value.get("evaluator") or {}, *(value.get("cases") or [])]:
                entry.pop("digest", None)
        return canonical(value)
    try:
        return shape(load(published)) == shape(load(assembled))
    except ValueError:
        return False


# --- Cases that admit no plan --------------------------------------------------------------------------------

MOST_SOLUTIONS = 100_000  # the most solutions the check tries for one case's input


def infeasible_problems(resolved: Resolved, namespace: dict, cases: list[tuple[str, dict]]) -> list[str]:
    """A case that states its input and selection admit no plan (`expected.infeasible`, problem-definitions.mdx,
    "Cases that admit no plan"): its request is accepted, and a plan it carries breaks a hard instance it selects;
    it gives a conflict set or, without one, a reason; every member is an instance its selection has hard; and,
    trying every solution of its input that the base's module lists (`solutions`), none that keeps the rules
    satisfies every member, each within its satisfiedWithin, and, when the set says minimal, leaving out any one
    member admits one."""
    evaluate, base = namespace["evaluate"], namespace["_base"]
    satisfied_within = {d["id"]: d["satisfiedWithin"] for d in resolved.constraints}
    problems = []
    for label, case in cases:
        claim = case["expected"].get("infeasible")
        if claim is None:
            continue
        request, expected = case["request"], case["expected"]
        if not expected["valid"]:
            problems.append(f"{label}: states that no plan exists, so its request must be accepted (valid)")
            continue
        hard = {(c.get("instanceId") or c["id"]): c for c in request["constraints"] if c.get("hardness") == "hard"}
        if "solution" in request and all(e["violation"] is not None and e["instanceId"] in hard and
                                         e["violation"] <= satisfied_within[hard[e["instanceId"]]["id"]]
                                         for e in expected["constraints"] if e["instanceId"] in hard):
            problems.append(f"{label}: its own plan keeps every hard instance, so a plan exists")
        if (claim["conflictSet"] is None) == (claim["reason"] is None):
            problems.append(f"{label}: gives a conflict set or a reason why not, one of them")
            continue
        if claim["conflictSet"] is None:
            continue
        members = claim["conflictSet"]["instances"]
        unknown = [m for m in members if m not in hard]
        if unknown:
            problems.append(f"{label}: conflict set member(s) {', '.join(unknown)} are not hard instances of its selection")
            continue
        if not hasattr(base, "solutions"):
            problems.append(f"{label}: the base's module lists no solutions (`solutions`), so the check cannot try "
                            "them; give a reason instead of a conflict set")
            continue
        _, view = base.check_input(fresh(request["input"]))
        listed = []
        for solution in base.solutions(view):
            listed.append(solution)
            if len(listed) > MOST_SOLUTIONS:
                break
        if len(listed) > MOST_SOLUTIONS:
            problems.append(f"{label}: its input has more than {MOST_SOLUTIONS} solutions to try; give a reason "
                            "instead of a conflict set")
            continue

        def admits(instances):
            chosen = [hard[m] for m in instances]
            for solution in listed:
                answer = evaluate(fresh({"input": request["input"], "objectives": [], "constraints": chosen,
                                         "solution": solution}))
                if answer["valid"] and all(e["violation"] is not None and e["violation"] <= satisfied_within[c["id"]]
                                           for e, c in zip(answer["constraints"], chosen)):
                    return True
            return False

        if admits(members):
            problems.append(f"{label}: a solution of its input keeps the rules and every member of its conflict set")
        elif claim["conflictSet"]["minimal"]:
            for m in members:
                if not admits([x for x in members if x != m]):
                    problems.append(f"{label}: its conflict set is not minimal: without {m}, no solution keeps the rest")
    return problems


# --- Input rules for parts ------------------------------------------------------------------------------------


def prefix(identifier: str) -> str | None:
    found = VENDOR_ID.match(identifier)
    return found.group(1) if found else None


def input_rule_problems(resolved: Resolved) -> list[str]:
    problems = []
    for doc in resolved.objectives + resolved.constraints:
        vendor = prefix(doc["id"])
        label = f"{doc['id']} {doc['version']}"
        if "/" in doc["id"] and not vendor:
            problems.append(f"{label}: a vendor part's ID is a VendorId, {{vendor-prefix}}/{{name}}")
        if vendor and doc["input"]["fields"]:
            problems.append(f"{label}: a vendor part adds no input field; its data goes in vendor data under its prefix")
        if not vendor and doc["input"]["vendorData"]:
            problems.append(f"{label}: a public part adds no vendor data key")
        for vd in doc["input"]["vendorData"]:
            if prefix(vd["key"]) != vendor:
                problems.append(f"{label}: vendor data key {vd['key']} is not under the part's prefix {vendor}")
        for add in doc["input"]["fields"]:
            parent, name = assembler._parent(resolved.base["inputSchema"], add["path"])
            if name in parent.get("required", []):
                problems.append(f"{label}: {add['path']} would be required; a part adds only optional fields")
        own = {f["path"] for f in doc["inputFields"]}
        added = {a["path"] for a in doc["input"]["fields"]}
        if not own <= {p for p in own if any(p == a or p.startswith(a + "/") for a in added)}:
            problems.append(f"{label}: declares input fields it does not add")
        base_fields = {f["path"] for f in resolved.base["inputFields"]}
        for path in doc["input"]["requires"] + doc["input"]["requiresWhenSoft"]:
            if path not in base_fields:
                problems.append(f"{label}: requires {path}, which is not a field of the base")
    return problems


def with_vendor_data(value, key, data):
    """The value with `vendorData[key] = data` on every object that has a vendor data slot in the schema."""
    if isinstance(value, list):
        return [with_vendor_data(v, key, data) for v in value]
    if isinstance(value, dict):
        out = {k: with_vendor_data(v, key, data) for k, v in value.items()}
        if "vendorData" not in value or isinstance(value.get("vendorData"), dict):
            out["vendorData"] = {**value.get("vendorData", {}), key: data}
        return out
    return value


def slot_paths(schema, here="") -> list[str]:
    """Pointers (with `-`) to every object of a schema that has the vendor data slot."""
    out = []
    if isinstance(schema, dict):
        props = schema.get("properties", {})
        if props.get("vendorData", {}).get("$ref") == VENDOR_DATA_REF:
            out.append(here)
        for name, sub in props.items():
            if name != "vendorData":
                out += slot_paths(sub, f"{here}/{name}")
        if isinstance(schema.get("items"), dict):
            out += slot_paths(schema["items"], f"{here}/-")
    return out


def put_at(value, path: str, key: str, data):
    """The value with `vendorData[key] = data` on each object a pointer (with `-`) names."""
    steps = [s for s in path.strip("/").split("/") if s]

    def walk(node, rest):
        if not rest:
            if isinstance(node, dict):
                return {**node, "vendorData": {**node.get("vendorData", {}), key: data}}
            return node
        step, tail = rest[0], rest[1:]
        if step == "-":
            return [walk(item, tail) for item in node] if isinstance(node, list) else node
        if isinstance(node, dict) and step in node:
            return {**node, step: walk(node[step], tail)}
        return node

    return walk(value, steps)


def vendor_data_problems(resolved: Resolved, evaluate, cases: list[tuple[str, dict]]) -> list[str]:
    """Vendor data under a key no part declares changes nothing; nor does a declared key on a request that
    does not select the part that reads it, whether its value is one the key's schema accepts or not: the
    schema applies only when the part is selected."""
    problems = []
    schema = assembler.merged_input_schema(resolved.documents())
    for label, case in cases:
        if schema_case(case):
            continue
        request, want = case["request"], evaluate(fresh(case["request"]))
        noisy = dict(fresh(request), input=with_vendor_data(request["input"], NOISE_KEY, {"any": [1, "x"]}))
        if canonical(evaluate(noisy)) != canonical(want):
            problems.append(f"{label}: vendor data under {NOISE_KEY} changes the answer")
        chosen = {x["id"] for x in request["objectives"] + request["constraints"]}
        for doc in resolved.objectives + resolved.constraints:
            if doc["id"] in chosen:
                continue
            for vd in doc["input"]["vendorData"]:
                if vd["at"] not in slot_paths(schema):
                    problems.append(f"{doc['id']}: {vd['at']} has no vendor data slot")
                    continue
                for sample in (vd.get("example", 0), "not what the key's schema says"):
                    sent = dict(fresh(request), input=put_at(request["input"], vd["at"], vd["key"], sample))
                    if canonical(evaluate(sent)) != canonical(want):
                        problems.append(f"{label}: {vd['key']} = {sample!r} changes the answer though {doc['id']} is not selected")
    return problems


# --- Versions published whole ------------------------------------------------------------------------------------


def published_whole() -> list[dict]:
    """The versions published whole, as one package without a lock, before the first release; none where the list is absent."""
    return read_json(PUBLISHED_WHOLE)["versions"] if PUBLISHED_WHOLE.exists() else []


def minor_line(version: str) -> tuple[int, int]:
    major, minor, _ = (int(x) for x in version.split("-")[0].split("."))
    return major, minor


def published_whole_problems() -> list[str]:
    """Every new version is built from a lock: a definition without one is a version published whole, by its ID,
    version and digest; and a lock is never the same version, or a patch, of a version published whole."""
    listed = published_whole()
    problems = []
    for root in ROOTS:
        for path in sorted(root.rglob("definition.json")):
            if (path.parent / "lock.json").exists():
                continue
            doc = read_json(path)
            if not any(v["id"] == doc["id"] and v["version"] == doc["version"] and v["digest"] == file_digest(path.read_bytes())
                       for v in listed):
                problems.append(f"{relative(path)}: written whole, without a lock, and not a version published whole "
                                "before the first release (problems/published-whole.json): build it from a base and parts pinned by a lock")
    for lock_dir in all_locks():
        lock = read_json(lock_dir / "lock.json")
        for v in listed:
            if v["id"] == lock["id"] and minor_line(v["version"]) == minor_line(lock["version"]):
                problems.append(f"{relative(lock_dir / 'lock.json')}: {lock['id']} {lock['version']} is built from a "
                                f"lock, so it cannot be the same version or a patch of {v['version']}, published "
                                "whole: give it a new minor version")
    return problems


# --- Checking everything ----------------------------------------------------------------------------------------


def check() -> list[str]:
    problems = []
    for folder in all_packages():
        problems += [f"stale digest: {s}" for s in seal_package(folder, check=True)]
    for folder in all_locks():
        problems += [f"stale pin: {s}" for s in seal_lock(folder, check=True)]
    if problems:
        return problems
    pinned = set()
    for lock_dir in all_locks():
        try:
            resolved = Resolved(lock_dir)
        except (ValueError, FileNotFoundError) as err:
            problems.append(f"{relative(lock_dir / 'lock.json')}: {err}")
            continue
        pinned |= {str(f.resolve()) for _, _, f in resolved.packages()}
        problems += [f"{relative(lock_dir / 'lock.json')}: {p}" for p in input_rule_problems(resolved)]
        problems += assemble(lock_dir, check=True)
        namespace = evaluator_namespace(resolved)
        evaluate = namespace["evaluate"]
        cases = [(relative(folder / c["path"]), read_json(folder / c["path"]))
                 for _, doc, folder in resolved.packages() for c in doc["cases"]]
        for label, case in cases:
            for path in other_fields(resolved, label, case):
                problems.append(f"{label}: the input has {path}, a field of a part the case does not test")
        problems += vendor_data_problems(resolved, evaluate, cases + resolved.combination_cases())
        problems += infeasible_problems(resolved, namespace, cases + resolved.combination_cases())
    for folder in all_packages():
        if str(folder.resolve()) not in pinned:
            problems.append(f"{relative(folder)}: no lock pins it, so nothing checks its cases")
    import bump_check  # noqa: PLC0415  (it imports this module)
    problems += bump_check.check_all()
    problems += published_whole_problems()
    return problems


def other_fields(resolved: Resolved, label: str, case: dict) -> list[str]:
    """Fields of pinned parts other than the one whose case this is, present in the case's input."""
    home = next((doc["id"] for (kind, _), doc, folder in resolved.packages()
                 if kind != "base" and label.startswith(relative(folder) + "/")), None)
    found = []
    for doc in resolved.objectives + resolved.constraints:
        if doc["id"] == home:
            continue
        found += [a["path"] for a in doc["input"]["fields"] if present(case["request"]["input"], a["path"])]
    return found


def main(argv: list[str]) -> int:
    command = argv[0] if argv else "check"
    if command == "seal":
        for folder in all_packages():
            for s in seal_package(folder, check=False):
                print(f"sealed {s}")
        for folder in all_locks():
            for s in seal_lock(folder, check=False):
                print(f"sealed {s}")
        return 0
    if command == "assemble":
        failures = []
        for lock_dir in all_locks():
            failures += assemble(lock_dir, check=False)
        print("\n".join(failures) or f"{len(all_locks())} lock(s) assembled")
        return 1 if failures else 0
    if command == "check":
        problems = check()
        if problems:
            print("\n".join(problems))
            return 1
        print(f"{len(all_packages())} bases and parts, {len(all_locks())} locks: digests, assembly, cases, input rules and version bumps hold")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
