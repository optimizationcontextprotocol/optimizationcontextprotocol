"""The examples of the solve page, checked against the reference Evaluators.

    python3 scripts/test_ranked_and_proofs.py

- `lexicographic` with every objective and soft instance in one rank, at resolution 0, gives the weighted sum:
  on every case of scheduling.shifts 0.3.0 and every whole request of its 0.2.0 cases that selects an
  objective or a soft instance, the same request with those ranks added has the combined objective `[v]`
  where the request without ranks has `v`.
- The ranked example: labor cost in rank 1 in steps of 100, workload spread and the soft requests in rank 2,
  gives `[1600, 11]`.
- The bucket rule: 0.3 in steps of 0.1 is in bucket 3 and 0.9999999999999999 in steps of 1 in bucket 1 (each
  within Core's numeric tolerance of the edge); 0.35 in steps of 0.1 is in bucket 3; a maximized value is
  bucketed before it is negated, so 1699 maximized in steps of 100 counts as -1600.
- The conflict set example: an infeasible shifts request whose proof names two of its four hard instances. A
  checker that tries every schedule (3^6 = 729) holds the proof, refuses a wrong one with a schedule that
  satisfies it, and refuses a set claimed minimal that is not. It refuses a set with a member the applied
  selection has soft (the solve page's example with coverage soft), and one with an ID it does not have.
- Selection's rules, as the Evaluator checks them in Validate's first step: an objective of a ranked selection
  that lacks both its rank and its resolution gets one UNSUPPORTED_SELECTION, at the item; a request with an
  unknown ID, or with a rank on a hard instance (INVALID_DATA at the item, as Core's schema refuses it), gets
  those issues and none of the definition's checks, though its input has a problem they would report.
- A case that states its input admits no plan: the package check holds the scheduling.shifts case, and refuses
  it with a wrong conflict set, one claimed minimal that is not, both a conflict set and a reason, a soft
  member, and an unknown member.
- A selection that requires a field is shown by a case: the package check (scripts/check-definitions.mjs)
  refuses a copy of the scheduling.shifts 0.3.0 package without the case in which `coverage` refuses an input
  without coverage rows, though its Evaluator still refuses such an input.
- A case's numbers are compared within the definition's agreement tolerances, by scripts/packages.py and by the
  package check alike: a labor cost and a combined objective, plain or ranked, off in the last digits pass; one off
  by more, and a count (coverage's violation, exact) off by one, are refused.
- A lock patch that only adds a combination case, on a copy of the bin-packing example: the package check accepts
  the assembled 0.1.1 beside 0.1.0, though its Evaluator and cases name another version and lock digest, and the
  lock's bump check (scripts/bump_check.py) judges it a patch; the same patch with an old combination case
  removed is refused by the lock's bump check, which needs a minor version.
- The refusal of a field a selection requires, derived from the declarations (assembler 0.2.0): with the
  check_needed_data of scheduling.shifts' coverage, minimize_labor_cost and honor_requests taken out of their
  modules, the assembled Evaluator still gives MISSING_REQUIRED_DATA at /input/coverage, at each employee without
  an hourly cost, and at each request without a weight when honor_requests is soft (none when it is hard); with
  the modules as published, each place is reported once.
- A selected objective whose metric has no value: on a copy of scheduling.shifts whose minimize_labor_cost no
  longer requires hourly costs, a schedule with an employee without one is valid, labor_cost is null with its
  reason, and the combined objective is null in both forms. No definition published with this specification
  reaches this: a field an objective's metric needs is required by that objective.
"""

from __future__ import annotations

import copy
import itertools
import types
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembler  # noqa: E402
import bump_check  # noqa: E402
import packages  # noqa: E402

SHIFTS = packages.ROOT / "problems" / "scheduling.shifts" / "0.3.0"

RANKED_OBJECTIVES = [
    {"id": "minimize_labor_cost", "weight": 1, "rank": 1, "resolution": 100, "parameters": {"scale": 1}},
    {"id": "minimize_workload_spread", "weight": 1, "rank": 2, "resolution": 0, "parameters": {"scale": 1}},
]
CONFLICT_INPUT = {
    "horizon": {"start": "2027-03-01", "end": "2027-03-03"},
    "shiftTypes": [{"id": "early", "start": "06:00", "end": "14:00"}, {"id": "late", "start": "14:00", "end": "22:00"}],
    "employees": [{"id": "e1"}, {"id": "e2"}],
    "coverage": [{"shiftType": "early", "min": 1}, {"shiftType": "late", "min": 1}],
}
CONFLICT_SELECTION = [
    {"id": "coverage", "instanceId": "coverage", "hardness": "hard", "weight": None, "parameters": {}},
    {"id": "min_rest", "instanceId": "min_rest", "hardness": "hard", "weight": None, "parameters": {"minutes": 660, "employees": []}},
    {"id": "max_consecutive_working_days", "instanceId": "max_consecutive_working_days", "hardness": "hard", "weight": None, "parameters": {"days": 2, "employees": []}},
    {"id": "max_shifts_per_week", "instanceId": "max_shifts_per_week", "hardness": "hard", "weight": None, "parameters": {"shifts": 5, "employees": []}},
]
CONFLICT_PROOF = {"claim": "infeasible", "kind": "conflict_set",
                  "checker": {"id": "com.example/shifts-enumeration", "version": "1.0.0",
                              "digest": {"sha256": "dd225b9a8c030d46664d081bba1076e3010200d7ee984c83879ab7bdd58189ab"}},
                  "data": {"instances": ["coverage", "max_consecutive_working_days"], "minimal": True}}


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def in_one_rank(request: dict) -> dict:
    """The request with every objective in rank 1 at resolution 0 and every soft instance in rank 1."""
    request = packages.fresh(request)
    for o in request["objectives"]:
        o["rank"], o["resolution"] = 1, 0
    for c in request["constraints"]:
        if c.get("hardness") == "soft":
            c["rank"] = 1
    return request


def one_rank(evaluate) -> list[str]:
    failures, compared = [], 0
    requests = [(f"0.3.0 {p.name}", read(p)) for p in sorted((SHIFTS / "cases").glob("*.json"))]
    requests += [(f"0.2.0 {p.name}", read(p)) for p in sorted((packages.ROOT / "problems/scheduling.shifts/0.2.0/cases").glob("*.json"))]
    for label, case in requests:
        if assembler.schema_case(case):
            continue
        request = case["request"]
        if not request["objectives"] and not any(c.get("hardness") == "soft" for c in request["constraints"]):
            continue
        if any("rank" in x for x in request["objectives"] + request["constraints"]):
            continue  # already ranked: a lock's combination case
        summed = evaluate(packages.fresh(request))["combinedObjective"]
        if summed is None:
            continue
        compared += 1
        ranked = evaluate(in_one_rank(request))["combinedObjective"]
        if ranked != [summed]:
            failures.append(f"{label}: lexicographic in one rank gives {ranked}, the weighted sum {summed}")
    one_rank.compared = compared
    return failures if compared else ["no valid case to compare"]


def ranked_example(evaluate) -> list[str]:
    request = copy.deepcopy(read(packages.ROOT / "problems/scheduling.shifts/0.2.0/cases/week-feasible.json")["request"])
    request["objectives"] = RANKED_OBJECTIVES
    for c in request["constraints"]:
        if c["hardness"] == "soft":
            c["rank"] = 2
    answer = evaluate(request)
    return [] if answer["combinedObjective"] == [1600, 11] else [f"the ranked example gives {answer['combinedObjective']}, not [1600, 11]"]


def bucket_rule() -> list[str]:
    failures = []
    for value, step, want in ((0.3, 0.1, 3), (0.9999999999999999, 1, 1), (0.35, 0.1, 3), (1628, 100, 16), (-0.5, 1, -1)):
        got = assembler.bucket(value, step)
        if got != want:
            failures.append(f"{value} in steps of {step} is in bucket {got}, not {want}")
    term = {"kind": "objective", "weight": 1, "value": 1699, "maximize": True, "scale": 1, "rank": 1, "resolution": 100}
    if assembler.lexicographic([term]) != [-1600]:
        failures.append(f"1699 maximized in steps of 100 counts as {assembler.lexicographic([term])}, not [-1600]")
    return failures


def schedules(input_):
    dates = ["2027-03-01", "2027-03-02", "2027-03-03"]
    employees = [e["id"] for e in input_["employees"]]
    choices = [None] + [s["id"] for s in input_["shiftTypes"]]
    for cells in itertools.product(choices, repeat=len(dates) * len(employees)):
        yield {"schedule": [{"employee": e, "days": [{"date": d, "shift": cells[k * len(dates) + j]} for j, d in enumerate(dates)]}
                            for k, e in enumerate(employees)]}


def satisfiable(evaluate, satisfied_within, instances):
    """A schedule that satisfies every instance given, each hard, or None."""
    for solution in schedules(CONFLICT_INPUT):
        answer = evaluate({"input": CONFLICT_INPUT, "objectives": [], "constraints": instances, "solution": solution})
        if answer["valid"] and all(c["violation"] <= satisfied_within[i["id"]] for c, i in zip(answer["constraints"], instances)):
            return solution
    return None


def check_conflict_set(evaluate, satisfied_within, proof, applied=CONFLICT_SELECTION) -> bool:
    """A checker for the kind `conflict_set`: every member is a constraint instance the applied selection has
    hard; the members, each with its parameters as applied, admit no schedule; and, when the set says minimal,
    leaving out any one of them admits one. Any complete method would do; this one tries every schedule."""
    by_id = {c["instanceId"]: c for c in applied}
    if any(i not in by_id or by_id[i]["hardness"] != "hard" for i in proof["data"]["instances"]):
        return False
    members = [by_id[i] for i in proof["data"]["instances"]]
    if satisfiable(evaluate, satisfied_within, members) is not None:
        return False
    if proof["data"]["minimal"]:
        for leave_out in members:
            if satisfiable(evaluate, satisfied_within, [m for m in members if m is not leave_out]) is None:
                return False
    return True


def conflict_set(evaluate, resolved) -> list[str]:
    satisfied_within = {d["id"]: d["satisfiedWithin"] for d in resolved.constraints}
    failures = []
    if satisfiable(evaluate, satisfied_within, CONFLICT_SELECTION) is not None:
        failures.append("the conflict set example's whole selection is satisfiable")
    if not check_conflict_set(evaluate, satisfied_within, CONFLICT_PROOF):
        failures.append("the conflict set example's proof does not hold")
    wrong = copy.deepcopy(CONFLICT_PROOF)
    wrong["data"]["instances"] = ["coverage", "min_rest"]
    if check_conflict_set(evaluate, satisfied_within, wrong):
        failures.append("a wrong conflict set was held")
    loose = copy.deepcopy(CONFLICT_PROOF)
    loose["data"]["instances"] = ["coverage", "max_consecutive_working_days", "max_shifts_per_week"]
    if check_conflict_set(evaluate, satisfied_within, loose):
        failures.append("a conflict set claimed minimal that is not was held")
    soft = [dict(c, hardness="soft", weight=1) if c["id"] == "coverage" else c for c in CONFLICT_SELECTION]
    if check_conflict_set(evaluate, satisfied_within, CONFLICT_PROOF, applied=soft):
        failures.append("a conflict set with a member the selection has soft was held")
    unknown = copy.deepcopy(CONFLICT_PROOF)
    unknown["data"]["instances"] = ["coverage", "no_such_instance"]
    if check_conflict_set(evaluate, satisfied_within, unknown):
        failures.append("a conflict set with an ID the selection does not have was held")
    return failures


def first_step(evaluate) -> list[str]:
    failures = []
    case = read(packages.ROOT / "problems/scheduling.shifts/0.2.0/cases/employee-id-twice.json")["request"]

    def issues(edit):
        request = copy.deepcopy(case)
        edit(request)
        return sorted((i["code"], i["path"]) for i in evaluate(request)["issues"])

    def unranked_objective(r):
        r["objectives"][1]["rank"], r["objectives"][1]["resolution"] = 1, 0
        for c in r["constraints"]:
            if c["hardness"] == "soft":
                c["rank"] = 1

    got = issues(unranked_objective)
    want = [("DUPLICATE_ID", "/input/employees/3/id"), ("UNSUPPORTED_SELECTION", "/objectives/0")]
    if got != want:
        failures.append(f"an objective without its rank and resolution in a ranked selection gives {got}, not {want}")
    got = issues(lambda r: r["constraints"].append({"id": "no_such_constraint", "instanceId": "no_such_constraint",
                                                    "hardness": "hard", "weight": None, "parameters": {}}))
    if got != [("UNSUPPORTED_SELECTION", "/constraints/5/id")]:
        failures.append(f"a request with an unknown ID gives {got}: the definition's checks ran")
    got = issues(lambda r: r["constraints"][0].update(rank=1))
    if got != [("INVALID_DATA", "/constraints/0")]:
        failures.append(f"a request with a rank on a hard instance gives {got}")
    return failures


def infeasible_case(resolved) -> list[str]:
    namespace = packages.evaluator_namespace(resolved)
    label, case = next((label, case) for label, case in resolved.combination_cases()
                       if case["expected"].get("infeasible"))
    failures = [f"{label}: {p}" for p in packages.infeasible_problems(resolved, namespace, [(label, case)])]

    def refused(what, edit):
        changed = copy.deepcopy(case)
        edit(changed)
        if not packages.infeasible_problems(resolved, namespace, [(label, changed)]):
            failures.append(f"the package check held a case that admits no plan with {what}")

    claim = lambda c: c["expected"]["infeasible"]  # noqa: E731
    refused("a wrong conflict set", lambda c: claim(c)["conflictSet"].update(instances=["coverage", "min_rest"]))
    refused("a conflict set claimed minimal that is not", lambda c: claim(c)["conflictSet"].update(
        instances=["coverage", "max_consecutive_working_days", "max_shifts_per_week"]))
    refused("both a conflict set and a reason", lambda c: claim(c).update(reason="too large"))
    refused("a soft member", lambda c: c["request"]["constraints"][0].update(hardness="soft", weight=1))
    refused("an unknown member", lambda c: claim(c)["conflictSet"].update(instances=["coverage", "no_such_instance"]))
    return failures


def required_field_case() -> list[str]:
    case = "coverage-selected-without-rows.json"
    with tempfile.TemporaryDirectory() as tmp:
        copy_dir = Path(tmp) / "scheduling.shifts" / "0.3.0"
        shutil.copytree(SHIFTS, copy_dir)
        (copy_dir / "cases" / case).unlink()
        definition = read(copy_dir / "definition.json")
        definition["cases"] = [c for c in definition["cases"] if c["path"] != f"cases/{case}"]
        packages.write_json(copy_dir / "definition.json", definition)
        run = subprocess.run(["node", str(packages.ROOT / "scripts" / "check-definitions.mjs"), str(copy_dir)],
                             capture_output=True, text=True)
    want = "no case refuses an input without a field its selection requires: /coverage for coverage"
    if run.returncode == 0 or want not in run.stdout:
        return [f"the package check did not refuse a definition with no case for a field a selection requires: {run.stdout.strip()[-300:]}"]
    return []


def agreement_tolerances(resolved) -> list[str]:
    failures = []
    definition = read(SHIFTS / "definition.json")
    evaluate = packages.load_evaluator(resolved)
    weighted = read(SHIFTS / "combinations" / "weighted-sum-of-every-part.json")
    ranked = read(SHIFTS / "combinations" / "ranked.json")

    def nudged(case, field, by):
        """The case with one number of its expected response moved by `by`."""
        case = copy.deepcopy(case)
        node = case["expected"]
        for step in field[:-1]:
            node = node[step]
        node[field[-1]] += by
        return case

    cost = next(i for i, m in enumerate(weighted["expected"]["metrics"]) if m["id"] == "labor_cost")
    cover = next(i for i, c in enumerate(weighted["expected"]["constraints"]) if c["instanceId"] == "coverage")
    trials = [
        ("a labor cost off in the last digits", nudged(weighted, ["metrics", cost, "value"], 1e-9), True),
        ("a labor cost off by 0.001", nudged(weighted, ["metrics", cost, "value"], 0.001), False),
        ("a combined objective off in the last digits", nudged(weighted, ["combinedObjective"], 1e-9), True),
        ("a combined objective off by 0.001", nudged(weighted, ["combinedObjective"], 0.001), False),
        ("a ranked item off in the last digits", nudged(ranked, ["combinedObjective", 0], 1e-9), True),
        ("a ranked item off by 0.001", nudged(ranked, ["combinedObjective", 0], 0.001), False),
        ("a coverage violation off by one", nudged(weighted, ["constraints", cover, "violation"], 1), False),
        ("a coverage violation off in the last digits", nudged(weighted, ["constraints", cover, "violation"], 1e-9), False),
    ]
    for what, case, accepted in trials:
        answer = evaluate(packages.fresh(case["request"]))
        if (packages.expectation_differs(case["expected"], answer, definition, case["request"]) is None) != accepted:
            failures.append(f"{what} was {'refused' if accepted else 'accepted'} by packages.py")
    with tempfile.TemporaryDirectory() as tmp:
        for i, (what, case, accepted) in enumerate(trials):
            copy_dir = Path(tmp) / str(i) / "scheduling.shifts" / "0.3.0"
            shutil.copytree(SHIFTS, copy_dir)
            path = next(p for p in (copy_dir / "cases").glob("*.json") if read(p)["name"] == case["name"])
            packages.write_json(path, {**read(path), "expected": case["expected"]})
            entry = next(c for c in definition["cases"] if c["path"] == f"cases/{path.name}")
            changed = {**definition, "cases": [{**c, "digest": packages.file_digest(path.read_bytes())} if c is entry else c
                                               for c in definition["cases"]]}
            packages.write_json(copy_dir / "definition.json", changed)
            run = subprocess.run(["node", str(packages.ROOT / "scripts" / "check-definitions.mjs"), str(copy_dir)],
                                 capture_output=True, text=True)
            if (run.returncode == 0) != accepted:
                failures.append(f"{what} was {'refused' if accepted else 'accepted'} by the package check: "
                                f"{run.stdout.strip()[-300:]}")
    return failures


def assembled(resolved, sources=None, documents=None):
    """The assembled Evaluator, built in this process from `sources` and `documents` (the lock's by default),
    which may differ from the pinned ones."""
    documents = documents or resolved.documents()
    sources = sources or resolved.module_sources()
    base = types.ModuleType("ocp_base")
    exec(compile(sources["base"], "<base>", "exec"), base.__dict__)
    modules = {"base": base}
    for kind in ("objective", "constraint"):
        for doc in documents[kind + "s"]:
            key = f"{kind}:{doc['id']}"
            if doc["module"] is None:
                modules[(kind, doc["id"])] = None
                continue
            module = types.ModuleType(key)
            module.__dict__["base"] = base
            exec(compile(sources[key], f"<{key}>", "exec"), module.__dict__)
            modules[(kind, doc["id"])] = module
    return assembler.Assembly(resolved.lock, documents, modules).evaluate


def without_check_needed_data(source: str) -> str:
    return source.replace("def check_needed_data(", "def _not_called(")


def derived_refusal(resolved) -> list[str]:
    failures = []
    case = read(SHIFTS / "cases" / "weighted-sum-of-every-part.json")
    published = assembled(resolved)
    sources = dict(resolved.module_sources())
    for key in ("constraint:coverage", "objective:minimize_labor_cost", "constraint:honor_requests"):
        if "def check_needed_data(" not in sources[key]:
            failures.append(f"{key} has no check_needed_data to take out")
        sources[key] = without_check_needed_data(sources[key])
    bare = assembled(resolved, sources)
    request = copy.deepcopy(case["request"])
    del request["input"]["coverage"]
    del request["input"]["employees"][1]["hourlyCost"]
    del request["input"]["requests"][0]["weight"]
    want = ["/input/coverage", "/input/employees/1/hourlyCost", "/input/requests/0/weight"]
    for name, evaluate in (("without the modules' checks", bare), ("with the modules as published", published)):
        try:
            issues = evaluate(packages.fresh(request))["issues"]
        except Exception as err:  # noqa: BLE001  the request was measured instead of refused
            failures.append(f"the derived refusal, {name}: the Evaluator raised {type(err).__name__}")
            continue
        got = sorted(i["path"] for i in issues if i["code"] == "MISSING_REQUIRED_DATA")
        if got != want:
            failures.append(f"the derived refusal, {name}: MISSING_REQUIRED_DATA at {got}, expected {want}")
    hard = copy.deepcopy(request)
    for k in hard["constraints"]:
        if k["id"] == "honor_requests":
            k["hardness"], k["weight"] = "hard", None
    try:
        got = sorted(i["path"] for i in bare(packages.fresh(hard))["issues"] if i["code"] == "MISSING_REQUIRED_DATA")
    except Exception as err:  # noqa: BLE001
        got = [f"raised {type(err).__name__}"]
    if got != want[:2]:
        failures.append(f"the derived refusal with honor_requests hard: MISSING_REQUIRED_DATA at {got}, expected {want[:2]}")
    return failures


def null_metric_objective(resolved) -> list[str]:
    failures = []
    documents = copy.deepcopy(resolved.documents())
    labor = next(d for d in documents["objectives"] if d["id"] == "minimize_labor_cost")
    for f in labor["inputFields"]:
        if f["path"] == "/employees/-/hourlyCost":
            f["requiredBy"] = []
    sources = dict(resolved.module_sources())
    sources["objective:minimize_labor_cost"] = without_check_needed_data(sources["objective:minimize_labor_cost"])
    evaluate = assembled(resolved, sources, documents)
    for name in ("weighted-sum-of-every-part.json", "ranked.json"):
        request = copy.deepcopy(read(SHIFTS / "cases" / name)["request"])
        del request["input"]["employees"][1]["hourlyCost"]
        try:
            got = evaluate(packages.fresh(request))
        except Exception as err:  # noqa: BLE001
            failures.append(f"{name} with a null labor cost: the Evaluator raised {type(err).__name__}: {err}")
            continue
        labor_cost = next((m for m in got["metrics"] if m["id"] == "labor_cost"), None)
        if not got["valid"] or got["combinedObjective"] is not None or labor_cost is None \
                or labor_cost["value"] is not None or not labor_cost["reason"]:
            failures.append(f"{name} with a null labor cost: valid {got['valid']}, combined objective "
                            f"{got['combinedObjective']}, labor_cost {labor_cost}")
    return failures


BIN_PACKING = packages.ROOT / "examples" / "definitions" / "bin-packing" / "com.example" / "bin-packing"


def lock_patch_case() -> list[str]:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "com.example" / "bin-packing"
        shutil.copytree(BIN_PACKING, home, ignore=shutil.ignore_patterns("__pycache__"))
        old_dir = home / "0.1.0"

        def patch(version: str, edit) -> Path:
            new_dir = home / version
            new_dir.mkdir()
            shutil.copytree(old_dir / "combinations", new_dir / "combinations")
            lock = read(old_dir / "lock.json")
            lock["version"] = version
            packages.write_json(new_dir / "lock.json", lock)
            edit(new_dir)
            packages.seal_lock(new_dir, check=False)
            failures.extend(f"assembling {version}: {p}" for p in packages.assemble(new_dir, check=False))
            return new_dir

        def added(new_dir: Path) -> None:
            # Three bins allowed instead of two: the same plan keeps max_bins.
            case = read(new_dir / "combinations" / "too-many-bins.json")
            case["name"] = "three-bins-allowed"
            case["source"] = "Written for the lock patch test: the plan of too-many-bins with max_bins limit 3."
            case["request"]["constraints"][0]["parameters"]["limit"] = 3
            answer = packages.load_evaluator(packages.Resolved(old_dir))(packages.fresh(case["request"]))
            case["expected"] = {k: answer[k] for k in case["expected"]}
            packages.write_json(new_dir / "combinations" / "three-bins-allowed.json", case)

        new_dir = patch("0.1.1", added)
        run = subprocess.run(["node", str(packages.ROOT / "scripts" / "check-definitions.mjs"), str(new_dir)],
                             capture_output=True, text=True)
        if run.returncode != 0:
            failures.append(f"the package check refused a lock patch that only adds a combination case: {run.stdout.strip()[-400:]}")
        report = bump_check.lock_compare(read(old_dir / "lock.json"), read(new_dir / "lock.json"), old_dir, new_dir)
        if not report["accepted"] or report["required"] != "patch":
            failures.append(f"the lock's bump check did not judge a lock patch that only adds a combination case a patch: {report}")

        def removed(new_dir: Path) -> None:
            (new_dir / "combinations" / "nothing-to-pack.json").unlink()

        new_dir = patch("0.1.2", removed)
        report = bump_check.lock_compare(read(old_dir / "lock.json"), read(new_dir / "lock.json"), old_dir, new_dir)
        if report["accepted"] or report["required"] != "minor":
            failures.append(f"the lock's bump check accepted a lock patch that removes a combination case: {report}")
    return failures


def main() -> int:
    resolved = packages.Resolved(SHIFTS)
    evaluate = packages.load_evaluator(resolved)
    failures = (one_rank(evaluate) + ranked_example(evaluate) + bucket_rule() + conflict_set(evaluate, resolved)
                + first_step(evaluate) + infeasible_case(resolved)
                + required_field_case() + agreement_tolerances(resolved) + lock_patch_case() + derived_refusal(resolved)
                + null_metric_objective(resolved))
    print("\n".join(failures) or f"lexicographic in one rank is the weighted sum ({one_rank.compared} requests); the ranked "
          "example is [1600, 11]; the bucket rule holds at edges; the conflict set example holds, and a wrong, a "
          "non-minimal, a soft-member and an unknown-member one are refused; Selection's rules give one issue per "
          "item, and an unknown ID or a hard instance's rank stops the definition's checks; the case that admits no "
          "plan holds, and five wrong forms of it are refused; a lock whose assembler pin lists other protocol "
          "versions is refused; a definition with no case for a field a selection requires is refused; a case's numbers "
          "are compared within the agreement tolerances, a count exactly; a lock patch "
          "that only adds a combination case passes the package check and is a patch by the lock's bump check, and "
          "one that removes a combination case needs a minor version; the Evaluator refuses a field a selection "
          "requires from the declarations alone, each place once; a selected objective whose metric is null gives a "
          "null combined objective")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
