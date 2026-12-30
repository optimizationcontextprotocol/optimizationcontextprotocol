"""Write problems/routing.vehicles/0.2.0/definition.json, and the worked example on its page.

Everything the definition says is below, in the order definition.json gives it. The evaluator and
the case files are pinned by the SHA-256 of their bytes; the package's digest is the SHA-256 of
definition.json as written. The page docs/problems/routing-vehicles-0-2.mdx shows the worked
example from the cases between its "example" markers; scripts/render_problem_pages.py writes the
page's reference sections (fields, rules, objectives, constraints, the package) from definition.json.

    python3 problems/routing.vehicles/build.py           write both
    python3 problems/routing.vehicles/build.py --check   write nothing; exit 1 if either is stale
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from definition_tools import with_vendor_data  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
PACKAGE = HERE / "0.2.0"
PAGE = ROOT / "docs" / "problems" / "routing-vehicles-0-2.mdx"
BASE = "https://optimizationcontextprotocol.io/problems/routing.vehicles/0.2.0"
TIME_WINDOW = {"$ref": "https://optimizationcontextprotocol.io/schemas/draft/core.json#/$defs/TimeWindow"}

ID = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"}
AMOUNT = {"type": "number", "minimum": 0}
SECONDS = {"type": "integer", "minimum": 0}
DATE_TIME = {"type": "string", "format": "date-time"}
SKILLS = {"type": "array", "items": ID, "uniqueItems": True}


def obj(properties: dict, required: list) -> dict:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


INPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": f"{BASE}/input.json",
    **obj({
        "depot": ID,
        "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
        "vehicles": {"type": "array", "items": obj({
            "id": ID,
            "capacity": obj({"weight": AMOUNT, "volume": AMOUNT}, ["weight"]),
            "shift": TIME_WINDOW,
            "skills": SKILLS,
        }, ["id", "capacity"])},
        "visits": {"type": "array", "items": obj({
            "id": ID,
            "demand": obj({"weight": AMOUNT, "volume": AMOUNT}, ["weight"]),
            "serviceTime": SECONDS,
            "timeWindow": TIME_WINDOW,
            "requiredSkills": SKILLS,
            "preassignedVehicle": ID,
            "unassignedPenalty": AMOUNT,
        }, ["id", "demand"])},
        "matrix": obj({
            "nodes": {"type": "array", "items": ID, "minItems": 1},
            "distances": {"type": "array", "minItems": 1, "items": {"type": "array", "minItems": 1, "items": AMOUNT}},
            "durations": {"type": "array", "minItems": 1, "items": {"type": "array", "minItems": 1, "items": SECONDS}},
        }, ["nodes", "distances", "durations"]),
    }, ["depot", "vehicles", "visits", "matrix"]),
}

SOLUTION_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": f"{BASE}/solution.json",
    **obj({
        "routes": {"type": "array", "items": obj({
            "vehicle": ID,
            "departure": DATE_TIME,
            "stops": {"type": "array", "minItems": 1, "items": obj({"visit": ID, "start": DATE_TIME}, ["visit", "start"])},
        }, ["vehicle", "departure", "stops"])},
    }, ["routes"]),
}


def field(path, description, unit=None, when_absent=None, when_empty=None, required_by=(), required_when_soft=()):
    """An input field: optional exactly when it says what its absence means."""
    return {"path": path, "description": description, "unit": unit,
            "presence": "optional" if when_absent else "required",
            "requiredBy": list(required_by), "requiredWhenSoft": list(required_when_soft),
            "whenAbsent": when_absent, "whenEmpty": when_empty}


CURRENCY = {"fromInput": "/currency"}

INPUT_FIELDS = [
    field("/depot", "The node every route leaves from and returns to."),
    field("/currency", "The ISO 4217 code of the currency that unassigned-visit penalties are in.",
          when_absent="The penalties are in one unnamed unit, the same for every visit."),
    field("/vehicles", "The vehicles that may be used. Each has at most one route.",
          when_empty="No vehicles: no visit can be served."),
    field("/vehicles/-/id", "The vehicle's ID, unique among vehicles."),
    field("/vehicles/-/capacity/weight", "The most weight the vehicle carries on its route.", "kg"),
    field("/vehicles/-/capacity/volume", "The most volume the vehicle carries on its route.", "m3",
          when_absent="The vehicle's volume is not limited; volume_capacity cannot be selected.",
          required_by=["volume_capacity"]),
    field("/vehicles/-/shift", "When the vehicle may work: it leaves the depot at or after `start` and is back by `end`.",
          when_absent="The vehicle may work at any time."),
    field("/vehicles/-/skills", "What the vehicle or its driver can do, such as keep goods cold.",
          when_absent="No skills.", when_empty="No skills."),
    field("/visits", "The visits to serve.", when_empty="Nothing to serve: the solution has no routes."),
    field("/visits/-/id", "The visit's ID, unique among visits and different from the depot; also its node in the matrix."),
    field("/visits/-/demand/weight", "The weight the visit adds to its vehicle's load.", "kg"),
    field("/visits/-/demand/volume", "The volume the visit adds to its vehicle's load.", "m3",
          when_absent="The visit's volume is not known; volume_capacity cannot be selected.",
          required_by=["volume_capacity"]),
    field("/visits/-/serviceTime", "How long the vehicle stays at the visit.", "s",
          when_absent="0 s: the vehicle leaves as soon as it starts."),
    field("/visits/-/timeWindow", "When the visit may be served: the whole service, from its start to start plus "
          "service time, falls within the half-open window.",
          when_absent="The visit may be served at any time."),
    field("/visits/-/requiredSkills", "Skills the serving vehicle must have, every one.",
          when_absent="No skill is required.", when_empty="No skill is required."),
    field("/visits/-/preassignedVehicle", "The vehicle that must serve the visit.",
          when_absent="Any vehicle may serve the visit."),
    field("/visits/-/unassignedPenalty", "What leaving the visit unassigned costs.", CURRENCY,
          required_when_soft=["all_visits_assigned"],
          when_absent="0: leaving the visit unassigned costs nothing. Only the metric unassigned_penalty reads an "
          "absent penalty; a soft all_visits_assigned requires one on every visit."),
    field("/matrix/nodes", "The depot and every visit, once each, in the order of the matrices' rows and columns."),
    field("/matrix/distances", "Distance from the row's node to the column's node. Used as given: asymmetric "
          "distances and ones that break the triangle inequality are not corrected.", "m"),
    field("/matrix/durations", "Travel time from the row's node to the column's node, used as given.", "s"),
]

SOLUTION_FIELDS = [
    {"path": "/routes/-/vehicle", "description": "The vehicle that drives the route.", "unit": None},
    {"path": "/routes/-/departure", "description": "When the vehicle leaves the depot.", "unit": None},
    {"path": "/routes/-/stops/-/visit", "description": "The visit served at the stop; the stops are in the order driven.",
     "unit": None},
    {"path": "/routes/-/stops/-/start", "description": "When the service at the stop starts.", "unit": None},
]

ISSUE_CODES = [
    {"code": "MATRIX_SHAPE", "description": "A matrix does not have one row and one column per node."},
    {"code": "EMPTY_TIME_WINDOW", "description": "A visit's time window or a vehicle's shift does not end after it "
     "starts."},
]

RULES = [
    {"id": "known_ids_only", "kind": "validity", "fields": [],
     "description": "Routes name only vehicles and visits in the input."},
    {"id": "one_route_per_vehicle", "kind": "validity", "fields": [],
     "description": "A vehicle has at most one route. A route leaves the depot, serves its stops in order and "
     "returns to the depot; a vehicle with no route is not used."},
    {"id": "each_visit_at_most_once", "kind": "validity", "fields": [],
     "description": "A visit is served at most once. A visit on no route is unassigned, which the constraint "
     "all_visits_assigned measures."},
    {"id": "times_consistent", "kind": "validity", "fields": ["/matrix/durations", "/visits/-/serviceTime"],
     "description": "Each stop starts no earlier than the vehicle can arrive: the route's departure, or the end "
     "of the previous stop's service, plus the travel time. The vehicle may wait before a stop."},
    {"id": "preassigned_vehicle", "kind": "input_data", "fields": ["/visits/-/preassignedVehicle"],
     "description": "A visit with a preassigned vehicle is served, and by that vehicle."},
    {"id": "required_skills", "kind": "input_data", "fields": ["/visits/-/requiredSkills"],
     "description": "A visit with required skills is served only by a vehicle whose skills include every one."},
]

EXACT = {"relative": 0, "absolute": 0}
METRICS = [
    {"id": "total_distance", "unit": "m",
     "description": "The sum over routes of the matrix distances along depot, stops in order, depot."},
    {"id": "total_duration", "unit": "s",
     "description": "The sum over routes of the time from departure to return. A route returns at its last "
     "stop's start plus service time plus the travel time to the depot; waiting counts."},
    {"id": "vehicles_used", "unit": "1", "description": "The number of routes.", "tolerance": EXACT},
    {"id": "unassigned_visits", "unit": "1", "description": "The number of visits on no route.", "tolerance": EXACT},
    {"id": "unassigned_penalty", "unit": CURRENCY,
     "description": "The sum of the unassigned visits' penalties; an absent penalty counts 0."},
]


def objective(metric, unit, what):
    return {
        "id": f"minimize_{metric}", "metric": metric, "direction": "minimize",
        "parametersSchema": {"type": "object", "properties": {"scale": {"type": "number", "exclusiveMinimum": 0,
                             "default": 1}}, "additionalProperties": False},
        "parameterFields": [{"name": "scale", "unit": unit, "whenAbsent": None,
                             "description": f"What the combined objective divides {what} by. Recommended when several "
                             "objectives are selected: the value of a plan the client already has."}],
    }


OBJECTIVES = [
    objective("total_distance", "m", "the total distance"),
    objective("total_duration", "s", "the total duration"),
    objective("vehicles_used", "1", "the number of vehicles used"),
]

NO_PARAMETERS = {"type": "object", "maxProperties": 0}
CONSTRAINTS = [
    {"id": "weight_capacity", "unit": "kg",
     "description": "A route's load, the sum of its visits' weights, is at most its vehicle's weight capacity. The "
     "violation is the sum of the excess over the routes that exceed it by more than satisfiedWithin.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A route over its vehicle's weight capacity, with the excess.", "penalty": None,
     "satisfiedWithin": 1e-9},
    {"id": "volume_capacity", "unit": "m3",
     "description": "As weight_capacity, for volume.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A route over its vehicle's volume capacity, with the excess.", "penalty": None,
     "satisfiedWithin": 1e-9},
    {"id": "time_windows", "unit": "s",
     "description": "Each visit with a time window is served within it: its service starts at or after the "
     "window's start and ends at or before the window's end. A visit's amount is how early it starts plus how "
     "late it ends; the violation is the sum. Visits without a window are not measured.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A stop served outside its visit's window, early or late.", "penalty": None,
     "satisfiedWithin": 0},
    {"id": "shifts", "unit": "s",
     "description": "Each route of a vehicle with a shift leaves at or after the shift's start and returns at or "
     "before its end. The violation is the sum of how early routes leave and how late they return.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A route that leaves before its vehicle's shift starts, or returns after it ends. Both are the "
     "route, so `detail.shiftBound` says which.",
     "locationDetailSchema": {"type": "object", "properties": {"shiftBound": {"enum": ["start", "end"]}},
                              "required": ["shiftBound"], "additionalProperties": False},
     "penalty": None, "satisfiedWithin": 0},
    {"id": "all_visits_assigned", "unit": "1",
     "description": "Every visit is on a route. The violation is the number of visits on no route.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "An unassigned visit, at its item in the input, with amount 1.",
     "penalty": "The sum of the unassigned visits' unassignedPenalty, in the input's currency.",
     "penaltyUnit": CURRENCY, "tolerance": EXACT, "satisfiedWithin": 0},
]

COMBINED = {
    "form": "weighted_sum", "value": "number",
    "description": "The sum over selected objectives of weight times value divided by scale, plus the sum over "
    "soft instances of weight times penalty.",
}

TOLERANCE = {"relative": 1e-9, "absolute": 1e-6}


def digest(path: Path) -> dict:
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def cases() -> list:
    return [json.loads(f.read_text(encoding="utf-8")) | {"_path": f} for f in sorted((PACKAGE / "cases").glob("*.json"))]


def definition() -> dict:
    return {
        "kind": "ProblemDefinition",
        "id": "routing.vehicles",
        "version": "0.2.0",
        "title": "Vehicle routing with capacities, time windows, shifts and skills",
        "inputSchema": with_vendor_data(INPUT_SCHEMA),
        "solutionSchema": SOLUTION_SCHEMA,
        "inputFields": INPUT_FIELDS,
        "solutionFields": SOLUTION_FIELDS,
        "issueCodes": ISSUE_CODES,
        "rules": RULES,
        "metrics": METRICS,
        "objectives": OBJECTIVES,
        "constraints": CONSTRAINTS,
        "combinedObjective": COMBINED,
        "openEnums": [],
        "evaluator": {"path": "evaluator.py", "digest": digest(PACKAGE / "evaluator.py"),
                      "command": ["python3", "evaluator.py"]},
        "cases": [{"path": f"cases/{c['_path'].name}", "digest": digest(c["_path"]), "layer": c["layer"]}
                  for c in cases()],
        "tolerance": TOLERANCE,
    }


# ---------------------------------------------------------------------------
# The page's worked example, from the cases. scripts/render_problem_pages.py writes the rest

def markers(name: str) -> tuple:
    return (f"{{/* Generated by problems/routing.vehicles/build.py: {name}. Edit that, not this section. */}}",
            f"{{/* End of generated section: {name}. */}}")


def block(value) -> str:
    sys.path.insert(0, str(ROOT / "scripts"))
    from render_examples import to_json  # the layout every example in the documentation uses
    return "```json\n" + to_json(value) + "\n```"


def by_name() -> dict:
    return {c["name"]: c for c in cases()}


def example_section(text: str) -> list:
    found = by_name()
    plan, shift, soft = found["feasible-plan"], found["route-outside-shift"], found["unassigned-visit-soft"]
    return [
        "The input of the case `feasible-plan`: a depot `hub`, two vans and four visits, with distances in "
        "meters and travel times in seconds between every pair of places.", "",
        block(plan["request"]["input"]), "",
        "A plan for it. `v1` leaves at 08:45, reaches `a` at 08:48:20 and waits for its window to open at 09:00; "
        "`v2` serves `c`, which needs a refrigerated van, and `d`, which is preassigned to it.", "",
        block(plan["request"]["solution"]), "",
        "With the objective `minimize_total_distance` at weight 1 and every constraint hard, the Evaluator answers:", "",
        block(plan["expected"]), "",
        "In the case `route-outside-shift`, `v1` leaves at 07:50 and comes back at 12:07:30. Both places are the "
        "same route, so each location says in `detail` which end of the shift it breaks:", "",
        block(shift["expected"]["constraints"]), "",
        "In the case `unassigned-visit-soft`, `b` is on no route and `all_visits_assigned` is soft with weight 1. "
        "The violation counts the visit; the penalty is its `unassignedPenalty`, 50 EUR, and the combined "
        "objective is 14000 m + 1 × 50:", "",
        block({k: soft["expected"][k] for k in ("combinedObjective", "constraints")}), "",
    ]


SECTIONS = {"example": example_section}


def page(text: str) -> str:
    content = PAGE.read_text(encoding="utf-8")
    for name, make in SECTIONS.items():
        begin, end = markers(name)
        head, rest = content.split(begin, 1)
        content = head + "\n".join([begin, "", *make(text), end]) + rest.split(end, 1)[1]
    return content


def main() -> int:
    text = json.dumps(definition(), indent=2, ensure_ascii=False) + "\n"
    target = PACKAGE / "definition.json"
    if "--check" in sys.argv[1:]:
        stale = [p for p, want in ((target, text), (PAGE, None)) if not p.exists()
                 or p.read_text(encoding="utf-8") != (want if want is not None else page(text))]
        for p in stale:
            print(f"out of date: {p.relative_to(ROOT)} (run python3 problems/routing.vehicles/build.py)")
        return 1 if stale else 0
    target.write_text(text, encoding="utf-8", newline="\n")
    if PAGE.exists():
        PAGE.write_text(page(text), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
