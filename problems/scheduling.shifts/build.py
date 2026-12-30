"""Write problems/scheduling.shifts/0.2.0/definition.json from this file.

The definition holds the input and solution schemas inline and pins the evaluator and each case
file by the SHA-256 of its bytes. Run after changing anything here, the evaluator or a case:

    python3 problems/scheduling.shifts/build.py           write definition.json, print its digest
    python3 problems/scheduling.shifts/build.py --check   exit 1 if definition.json is stale
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from definition_tools import with_vendor_data  # noqa: E402

PACKAGE = Path(__file__).resolve().parent / "0.2.0"
SCHEMA = "https://json-schema.org/draft/2020-12/schema"
ID = {"type": "string", "minLength": 1}
DATE = {"type": "string", "format": "date"}
CLOCK = {"type": "string", "pattern": "^([01][0-9]|2[0-3]):[0-5][0-9]$"}
SHIFT_OR_OFF = {"type": ["string", "null"], "minLength": 1}
MONEY_PER_HOUR = {"currency": {"fromInput": "/currency"}, "per": "h"}
MONEY = {"fromInput": "/currency"}


def obj(required, properties):
    return {"type": "object", "additionalProperties": False, "required": required, "properties": properties}


def employee_day(description):
    return {**obj(["employee", "date", "shift"], {"employee": ID, "date": DATE, "shift": SHIFT_OR_OFF}),
            "description": description}


INPUT_SCHEMA = {
    "$schema": SCHEMA,
    "title": "scheduling.shifts 0.2.0 input",
    **obj(["horizon", "shiftTypes", "employees"], {
        "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
        "horizon": obj(["start", "end"], {"start": DATE, "end": DATE}),
        "shiftTypes": {"type": "array", "minItems": 1,
                       "items": obj(["id", "start", "end"], {"id": ID, "start": CLOCK, "end": CLOCK})},
        "employees": {"type": "array", "minItems": 1,
                      "items": obj(["id"], {"id": ID, "hourlyCost": {"type": "number", "minimum": 0}})},
        "coverage": {"type": "array", "items": obj(["shiftType", "min"], {
            "shiftType": ID,
            "min": {"type": "integer", "minimum": 0},
            "max": {"type": "integer", "minimum": 0},
            "dates": {"type": "array", "minItems": 1, "items": DATE},
        })},
        "requests": {"type": "array", "items": obj(["employee", "date", "shift"], {
            "employee": ID, "date": DATE, "shift": SHIFT_OR_OFF,
            "weight": {"type": "number", "minimum": 0},
        })},
        "fixed": {"type": "array", "items": employee_day("A shift or day off decided in advance.")},
        "history": {"type": "array", "items": employee_day("A shift or day off before the horizon.")},
    }),
}

SOLUTION_SCHEMA = {
    "$schema": SCHEMA,
    "title": "scheduling.shifts 0.2.0 solution",
    "description": "For each employee, the shift type or day off on each date of the horizon.",
    **obj(["schedule"], {
        "schedule": {"type": "array", "items": obj(["employee", "days"], {
            "employee": ID,
            "days": {"type": "array", "items": obj(["date", "shift"], {"date": DATE, "shift": SHIFT_OR_OFF})},
        })},
    }),
}


def field(path, description, unit=None, whenAbsent=None, whenEmpty=None, requiredBy=(), requiredWhenSoft=()):
    """An input field: optional when absence has a meaning (whenAbsent), required otherwise."""
    return {"path": path, "description": description, "unit": unit,
            "presence": "optional" if whenAbsent else "required",
            "requiredBy": list(requiredBy), "requiredWhenSoft": list(requiredWhenSoft),
            "whenAbsent": whenAbsent, "whenEmpty": whenEmpty}


INPUT_FIELDS = [
    field("/currency", "The ISO 4217 code of the money unit of hourly costs.",
          whenAbsent="An arbitrary money unit, the same throughout the input."),
    field("/horizon", "The planning dates, from start to end, both included. Dates and times are local, "
          "without a time zone: every date has 24 hours."),
    field("/shiftTypes", "The kinds of shift an employee can work. At least one."),
    field("/shiftTypes/-/start", "Clock time the shift starts, HH:MM, on the date it is held."),
    field("/shiftTypes/-/end", "Clock time the shift ends, HH:MM. At or before the start time, the shift ends "
          "the next day, so equal times make a 24-hour shift."),
    field("/employees", "The people to schedule. At least one."),
    field("/employees/-/hourlyCost", "What one hour of the employee's work costs.", unit=MONEY_PER_HOUR,
          requiredBy=["minimize_labor_cost"],
          whenAbsent="Unknown: labor_cost is null."),
    field("/coverage", "Coverage rows: how many employees work a shift type on given dates.",
          requiredBy=["coverage"],
          whenAbsent="No coverage rows.",
          whenEmpty="No rows: the coverage constraint always holds."),
    field("/coverage/-/min", "The fewest employees on the shift type on each of the row's dates.", unit="1"),
    field("/coverage/-/max", "The most employees on the shift type on each of the row's dates.", unit="1",
          whenAbsent="No upper limit."),
    field("/coverage/-/dates", "The dates the row applies on. At least one when given.",
          whenAbsent="Every date of the horizon."),
    field("/requests", "What employees ask for: a shift type, or a day off (shift null), on a date.",
          whenAbsent="No requests.", whenEmpty="No requests."),
    field("/requests/-/weight", "How much the request counts when honor_requests is soft: its penalty when "
          "not met.", unit="1", requiredWhenSoft=["honor_requests"],
          whenAbsent="No weight: honor_requests can be selected only hard."),
    field("/fixed", "Entries decided in advance: the employee holds this shift type, or a day off (shift null), "
          "on this date.", whenAbsent="Nothing is fixed.", whenEmpty="Nothing is fixed."),
    field("/history", "Shifts worked before the horizon, for rest, overlap and consecutive days across its "
          "start. An entry with shift null is a day off.",
          whenAbsent="No shifts before the horizon: every earlier date is a day off.",
          whenEmpty="No shifts before the horizon: every earlier date is a day off."),
]

SOLUTION_FIELDS = [
    {"path": "/schedule/-/employee", "description": "The employee the row is for.", "unit": None},
    {"path": "/schedule/-/days/-/date", "description": "A date of the horizon.", "unit": None},
    {"path": "/schedule/-/days/-/shift", "description": "The shift type the employee works on the date, or null "
     "for a day off.", "unit": None},
]

ISSUE_CODES = [
    {"code": "DUPLICATE_ENTRY", "description": "A second fixed or history entry for the same employee and date."},
    {"code": "DATE_OUT_OF_RANGE", "description": "The horizon ends before it starts; a coverage, request or fixed "
     "date is outside the horizon; or a history date is not before it."},
    {"code": "MAX_BELOW_MIN", "description": "A coverage row's max is below its min."},
]

RULES = [
    {"id": "each_employee_each_date_once", "kind": "validity", "fields": ["/employees", "/horizon"],
     "description": "The schedule has one row per employee, and each row lists every date of the horizon once, "
     "in order, with a shift type or null for a day off."},
    {"id": "known_ids_only", "kind": "validity", "fields": ["/employees", "/shiftTypes"],
     "description": "The schedule names only employees and shift types in the input."},
    {"id": "no_overlapping_shifts", "kind": "validity", "fields": ["/shiftTypes", "/history"],
     "description": "An employee's shifts, history included, do not overlap in time: each starts at or after "
     "the end of the one before."},
    {"id": "fixed_assignments_held", "kind": "input_data", "fields": ["/fixed"],
     "description": "Each fixed entry is in the schedule as given: that shift type, or a day off."},
]

DECIMAL = {"relative": 1e-9, "absolute": 1e-9}

METRICS = [
    {"id": "labor_cost", "unit": MONEY, "tolerance": DECIMAL,
     "description": "The sum over the shifts in the schedule of the shift's length in hours times its "
     "employee's hourly cost. Null, with a reason, when an employee has no hourly cost."},
    {"id": "workload_spread", "unit": "h", "tolerance": DECIMAL,
     "description": "The most hours any employee works in the horizon minus the fewest. History does not count."},
]


def scale(unit):
    return {"name": "scale", "unit": unit, "whenAbsent": None,
            "description": "What the combined objective divides the value by, so that objectives in different "
            "units can be weighed; a typical value, such as the metric on a plan you have, is a good choice."}


SCALE_SCHEMA = {"$schema": SCHEMA, **obj([], {"scale": {"type": "number", "exclusiveMinimum": 0, "default": 1}})}

OBJECTIVES = [
    {"id": "minimize_labor_cost", "metric": "labor_cost", "direction": "minimize",
     "parametersSchema": SCALE_SCHEMA, "parameterFields": [scale(MONEY)]},
    {"id": "minimize_workload_spread", "metric": "workload_spread", "direction": "minimize",
     "parametersSchema": SCALE_SCHEMA, "parameterFields": [scale("h")]},
]

EMPLOYEES_PARAMETER = {"type": "array", "items": ID, "default": []}
EMPLOYEES_FIELD = {"name": "employees", "unit": None, "whenAbsent": None,
                   "description": "The employees the instance applies to, by ID. Empty: every employee."}


def limit(name, schema, unit, description):
    return (
        {"$schema": SCHEMA, **obj([name], {name: schema, "employees": EMPLOYEES_PARAMETER})},
        [{"name": name, "unit": unit, "whenAbsent": None, "description": description}, EMPLOYEES_FIELD],
    )


rest_schema, rest_fields = limit("minutes", {"type": "integer", "minimum": 0, "maximum": 1440}, "min",
                                 "The shortest rest between the end of one shift and the start of the next.")
run_schema, run_fields = limit("days", {"type": "integer", "minimum": 1}, "d",
                               "The most dates in a row an employee works.")
week_schema, week_fields = limit("shifts", {"type": "integer", "minimum": 0}, "1",
                                 "The most shifts an employee works in one week.")
NO_PARAMETERS = {"type": "object", "maxProperties": 0}

CONSTRAINTS = [
    {"id": "coverage", "unit": "1",
     "description": "On each of a coverage row's dates, the number of employees on its shift type is at least "
     "its min and at most its max. The violation is the sum over rows and their dates of the employees short "
     "of min plus the employees over max.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A coverage row on a date it is not met: the row, with the date as detail.",
     "locationDetailSchema": {"$schema": SCHEMA, "description": "The date on which the row is not met.",
                              **obj(["date"], {"date": DATE})},
     "penalty": None, "satisfiedWithin": 0},
    {"id": "min_rest", "unit": "min",
     "description": "Between the end of an employee's shift and the start of their next, at least `minutes` "
     "pass. A day off between them does not matter; only the time does. The last shift in history counts "
     "before the first in the horizon. The violation is the sum over shifts in the horizon of the minutes "
     "short.",
     "parametersSchema": rest_schema, "parameterFields": rest_fields,
     "location": "A shift that starts too soon after the employee's previous one: its entry in the schedule.",
     "penalty": None, "satisfiedWithin": 0},
    {"id": "max_consecutive_working_days", "unit": "d",
     "description": "No employee works more than `days` dates in a row. A date is worked when a shift starts "
     "on it; a run continues into history. The violation is the sum over runs that end in the horizon of "
     "their length minus `days`, where positive.",
     "parametersSchema": run_schema, "parameterFields": run_fields,
     "location": "A run that is too long: the entry of its last date in the horizon.",
     "penalty": None, "satisfiedWithin": 0},
    {"id": "max_shifts_per_week", "unit": "1",
     "description": "No employee works more than `shifts` shifts in a week. Weeks are seven-date blocks from "
     "the horizon's start; the last may be shorter and has the same limit. History does not count. The "
     "violation is the sum over employees and weeks of the shifts over the limit.",
     "parametersSchema": week_schema, "parameterFields": week_fields,
     "location": "An employee's week over the limit: the employee's row, with the week's first and last "
     "dates as detail.",
     "locationDetailSchema": {"$schema": SCHEMA, "description": "The week: its first and last dates.",
                              **obj(["from", "to"], {"from": DATE, "to": DATE})},
     "penalty": None, "satisfiedWithin": 0},
    {"id": "honor_requests", "unit": "1",
     "description": "Each request is met: on its date, the employee holds the shift type asked for, or a day "
     "off if it asks for one. The violation is the number of requests not met.",
     "parametersSchema": NO_PARAMETERS, "parameterFields": [],
     "location": "A request not met: the request.",
     "penalty": "The sum of the weights of the requests not met.", "satisfiedWithin": 0},
]


def digest(path: Path) -> dict:
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def definition() -> dict:
    cases = sorted((PACKAGE / "cases").glob("*.json"))
    return {
        "kind": "ProblemDefinition",
        "id": "scheduling.shifts",
        "version": "0.2.0",
        "title": "Shift scheduling: a shift or a day off for each employee on each date",
        "inputSchema": with_vendor_data(INPUT_SCHEMA),
        "solutionSchema": SOLUTION_SCHEMA,
        "inputFields": INPUT_FIELDS,
        "solutionFields": SOLUTION_FIELDS,
        "issueCodes": ISSUE_CODES,
        "rules": RULES,
        "metrics": METRICS,
        "objectives": OBJECTIVES,
        "constraints": CONSTRAINTS,
        "combinedObjective": {
            "form": "weighted_sum", "value": "number", "tolerance": DECIMAL,
            "description": "Each selected objective's weight times its metric divided by its scale, plus each "
            "soft instance's weight times its penalty."},
        "openEnums": [],
        "evaluator": {"path": "evaluator.py", "digest": digest(PACKAGE / "evaluator.py"),
                      "command": ["python3", "evaluator.py"]},
        "cases": [{"path": f"cases/{c.name}", "digest": digest(c),
                   "layer": json.loads(c.read_text(encoding="utf-8"))["layer"]} for c in cases],
        "tolerance": {"relative": 0, "absolute": 0},
    }


def main() -> int:
    text = json.dumps(definition(), indent=2, ensure_ascii=False) + "\n"
    target = PACKAGE / "definition.json"
    if "--check" in sys.argv[1:]:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            print("out of date: problems/scheduling.shifts/0.2.0/definition.json (run its build.py)")
            return 1
        return 0
    target.write_text(text, encoding="utf-8", newline="\n")
    print(hashlib.sha256(text.encode("utf-8")).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
