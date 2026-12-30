"""The 0.3.0 definitions, assembled from bases and parts, answer as the 0.2.0 definitions did.

    python3 scripts/check_equivalence.py

Every case of routing.vehicles, scheduling.shifts and inventory.replenishment 0.2.0, and each probe below, a
0.2.0 case changed to show one behaviour, is run with its whole request through the 0.2.0 Evaluator and through
the published 0.3.0 Evaluator, each as its package's command. The two responses must be equal in their RFC 8785
form: the same validity, combined objective, metrics, constraint entries, issues and messages. Issues are
compared in any order, since a client reads them by path and code, not by position.

Only requests that Validate's two steps send to the definition's checks are compared: their input and selection
pass the schemas, every ID is one the definition has, and they keep Selection's rules. A 0.2.0 case whose
request breaks a schema or names an unknown ID is answered by the first step, before any Evaluator, the same for
both versions; so is a request that repeats an objective or an instance ID, which the protocol's rules answer
for every definition served under protocol version 2026-12-31 (basic/selection.mdx). They are counted, not
compared.

The only differences allowed are those listed below, each with the change that makes it; an exception that no
longer differs is reported too, so the list stays exact. The 0.3 problem pages' "Changes from 0.2.0" sections
give the same list.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembler import schema_case  # noqa: E402
from canonical import canonical  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROBLEMS = ["routing.vehicles", "scheduling.shifts", "inventory.replenishment"]

# (definition, case or probe): why the answer differs.
EXCEPTIONS = {
    ("scheduling.shifts", "probe: input and selection issues"):
        "validation lists every issue it finds: the selection's issues too when the input has some; 0.2.0 "
        "stopped after the input's",
    ("scheduling.shifts", "probe: selection and needed data issues"):
        "validation lists every issue it finds: the data the valid items need too when other items fail; "
        "0.2.0 stopped after the selection's issues",
    ("scheduling.shifts", "probe: part not selected"):
        "a part's input checks apply only when the part is selected: coverage rows whose max is below their min "
        "are MAX_BELOW_MIN only when coverage is selected; 0.2.0 checked them always",
    ("routing.vehicles", "probe: part not selected"):
        "a part's input checks apply only when the part is selected: an empty visit time window is "
        "EMPTY_TIME_WINDOW only when time_windows is selected; 0.2.0 checked it always",
}


def scoped(constraint: str, parameter: str, value):
    """A constraint's parameter set to a value the definition's checks refuse, though its schema accepts it."""
    def edit(r):
        item = next(c for c in r["constraints"] if c["id"] == constraint)
        item["parameters"][parameter] = value
    return edit


def added(item: dict):
    def edit(r):
        r["constraints"].append(copy.deepcopy(item))
    return edit


def without(part):
    def edit(r):
        r["constraints"] = [c for c in r["constraints"] if c["id"] != part]
    return edit


UNKNOWN_EMPLOYEE = scoped("min_rest", "employees", ["nobody"])
UNKNOWN_PRODUCT = added({"id": "fill_rate", "instanceId": "fill_rate", "hardness": "hard", "weight": None,
                         "parameters": {"minimum": 0.95, "products": ["nothing"]}})


def visit_id_twice(r):
    """The second visit given the first one's ID: DUPLICATE_ID in the input, which keeps its schema."""
    r["input"]["visits"][1]["id"] = r["input"]["visits"][0]["id"]

# (definition, probe name, 0.2.0 case it starts from, the change). Each request keeps every schema and
# Selection's rules, so the definition's checks answer it.
PROBES = [
    ("scheduling.shifts", "probe: input and selection issues", "employee-id-twice.json", UNKNOWN_EMPLOYEE),
    ("inventory.replenishment", "probe: input and selection issues", "duplicate-product.json", UNKNOWN_PRODUCT),
    ("scheduling.shifts", "probe: selection and needed data issues", "labor-cost-without-hourly-cost.json", UNKNOWN_EMPLOYEE),
    ("routing.vehicles", "probe: input and needed data issues", "volume-missing-when-selected.json", visit_id_twice),
    ("inventory.replenishment", "probe: selection and needed data issues", "storage-capacity-missing.json", UNKNOWN_PRODUCT),
    ("scheduling.shifts", "probe: part not selected", "coverage-max-below-min.json", without("coverage")),
    ("routing.vehicles", "probe: part not selected", "empty-time-window.json", without("time_windows")),
]


def answered_first(case: dict) -> bool:
    """Whether Validate's first step answers the request before the definition's checks: it breaks a schema or
    names an unknown ID (the case expects INVALID_DATA, or UNSUPPORTED_SELECTION at an ID or in parameters), or
    repeats an objective or an instance ID."""
    request = case["request"]
    objectives = [o["id"] for o in request["objectives"]]
    instances = [c.get("instanceId") or c["id"] for c in request["constraints"]]
    return schema_case(case) or len(set(objectives)) < len(objectives) or len(set(instances)) < len(instances)


def run(package: Path, request: dict) -> str:
    definition = json.loads((package / "definition.json").read_text(encoding="utf-8"))
    done = subprocess.run(definition["evaluator"]["command"], cwd=package, input=json.dumps(request),
                          capture_output=True, text=True)
    if done.returncode:
        return f"exit {done.returncode}: {done.stderr.strip().splitlines()[-1] if done.stderr.strip() else ''}"
    response = json.loads(done.stdout)
    response["issues"] = sorted(response["issues"], key=canonical)
    return canonical(response)


def main() -> int:
    problems, lines = [], []
    for pid in PROBLEMS:
        old, new = ROOT / "problems" / pid / "0.2.0", ROOT / "problems" / pid / "0.3.0"
        requests, first = [], 0
        for path in sorted((old / "cases").glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            if answered_first(case):
                first += 1
            else:
                requests.append((path.name, case["request"]))
        cases = len(requests)
        for probe_pid, name, start, edit in PROBES:
            if probe_pid == pid:
                request = json.loads((old / "cases" / start).read_text(encoding="utf-8"))["request"]
                edit(request)
                requests.append((name, request))
        equal = listed = 0
        for name, request in requests:
            same = run(old, request) == run(new, request)
            excepted = (pid, name) in EXCEPTIONS
            if same and excepted:
                problems.append(f"{pid} {name}: listed as an exception, but the answers are equal")
            elif not same and not excepted:
                problems.append(f"{pid} {name}: 0.3.0 answers differently from 0.2.0")
            equal += same
            listed += excepted and not same
        lines.append(f"{pid}: {equal} of {len(requests)} requests ({cases} 0.2.0 cases, {len(requests) - cases} probes) "
                     f"answered the same by 0.3.0; {listed} listed exception(s); {first} case(s) answered by the "
                     f"first step, not compared")
    missing = sorted(k for k in EXCEPTIONS if k[1].startswith("probe:") and not any((p, n) == k for p, n, _, _ in PROBES))
    problems += [f"{pid} {name}: listed, but there is no such probe" for pid, name in missing]
    print("\n".join(lines + problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
