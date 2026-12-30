"""Write problems/inventory.replenishment/0.2.0/definition.json from the parts below.

The definition holds the input and solution schemas inline and pins the evaluator and each case
file by the SHA-256 of its bytes; the package digest is the SHA-256 of definition.json exactly as
written. Run after changing anything below, the evaluator or a case:

    python3 problems/inventory.replenishment/build.py           write definition.json, print the digest
    python3 problems/inventory.replenishment/build.py --check   write nothing; exit 1 if it is stale
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from definition_tools import with_vendor_data  # noqa: E402

PACKAGE = Path(__file__).resolve().parent / "0.2.0"
BASE = "https://optimizationcontextprotocol.io/problems/inventory.replenishment/0.2.0"

ID = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"}
MAX_DAYS = 366
CURRENCY = {"fromInput": "/currency"}

# ---------------------------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------------------------

INPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": f"{BASE}/input.json",
    "type": "object",
    "properties": {
        "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
        "horizon_days": {"type": "integer", "minimum": 1, "maximum": MAX_DAYS},
        "storage_capacity": {"type": "number", "minimum": 0, "maximum": 1e9},
        "products": {
            "type": "array",
            "minItems": 1,
            "maxItems": 100,
            "items": {
                "type": "object",
                "properties": {
                    "id": ID,
                    "demand": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": MAX_DAYS,
                        "items": {"type": "number", "minimum": 0, "maximum": 1e9},
                    },
                    "initial_stock": {"type": "integer", "minimum": 0, "maximum": 1000000000},
                    "lead_time_days": {"type": "integer", "minimum": 0, "maximum": MAX_DAYS},
                    "order_cost": {"type": "number", "minimum": 0, "maximum": 1e12},
                    "holding_cost": {"type": "number", "minimum": 0, "maximum": 1e12},
                    "unit_price": {"type": "number", "minimum": 0, "maximum": 1e12},
                    "shelf_life_days": {"type": "integer", "minimum": 1, "maximum": MAX_DAYS},
                    "unit_volume": {"type": "number", "minimum": 0, "maximum": 1e9},
                    "order_days": {
                        "type": "array",
                        "maxItems": MAX_DAYS,
                        "uniqueItems": True,
                        "items": {"type": "integer", "minimum": 0, "maximum": MAX_DAYS - 1},
                    },
                    "lost_sale_cost": {"type": "number", "minimum": 0, "maximum": 1e12},
                },
                "required": ["id", "demand", "initial_stock", "lead_time_days", "order_cost",
                             "holding_cost", "unit_price"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["currency", "horizon_days", "products"],
    "additionalProperties": False,
}

SOLUTION_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": f"{BASE}/solution.json",
    "type": "object",
    "properties": {
        "orders": {
            "type": "array",
            "maxItems": 100,
            "items": {
                "type": "object",
                "properties": {
                    "product_id": ID,
                    "quantities": {
                        "type": "array",
                        "maxItems": MAX_DAYS,
                        "items": {"type": "integer", "minimum": 0, "maximum": 1000000000},
                    },
                },
                "required": ["product_id", "quantities"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["orders"],
    "additionalProperties": False,
}

# ---------------------------------------------------------------------------------------------
# Input fields
# ---------------------------------------------------------------------------------------------


def field(path, description, unit, presence="required", required_by=(), when_soft=(),
          when_absent=None, when_empty=None):
    return {"path": path, "description": description, "unit": unit, "presence": presence,
            "requiredBy": list(required_by), "requiredWhenSoft": list(when_soft),
            "whenAbsent": when_absent, "whenEmpty": when_empty}


INPUT_FIELDS = [
    field("/currency", "The ISO 4217 code of every money amount in the input and the results.", None),
    field("/horizon_days", "The number of days planned. Days are numbered from 0; day 0 is the first day "
          "of the plan.", "d"),
    field("/storage_capacity", "The volume the store holds. It limits the total volume of stock on hand "
          "after each day's receipts.", "m3", "optional", ["storage_capacity"],
          when_absent="Storage space is not limited."),
    field("/products", "The products planned. Each is planned on its own except where a constraint, "
          "such as storage capacity, joins them.", None),
    field("/products/-/demand", "The forecast demand for each day of the horizon, one entry per day, in "
          "units of the product. It is taken as certain. Demand that stock on hand cannot meet that day "
          "is lost, not carried to a later day.", "1"),
    field("/products/-/initial_stock", "Units on hand before day 0's receipts. For a product with a shelf "
          "life, they count as received at the start of day 0.", "1"),
    field("/products/-/lead_time_days", "Days from placing an order to receiving it. An order placed on "
          "day t arrives at the start of day t plus the lead time, before that day's demand; with a lead "
          "time of 0 it arrives the day it is placed.", "d"),
    field("/products/-/order_cost", "The fixed cost of placing one order for the product, whatever its "
          "quantity.", CURRENCY),
    field("/products/-/holding_cost", "The cost of keeping one unit in stock for one day, charged on the "
          "stock at the end of each day.", {"currency": CURRENCY, "per": "d"}),
    field("/products/-/unit_price", "What one unit costs to buy. A unit that expires is lost at this "
          "value.", CURRENCY),
    field("/products/-/shelf_life_days", "Days a unit can be sold after it is received: a unit received "
          "at the start of day r can be sold on days r to r plus shelf life minus 1, and is discarded at "
          "the end of the last of them. Stock is sold oldest first.", "d", "optional",
          when_absent="The product does not expire."),
    field("/products/-/unit_volume", "The space one unit takes in the store.", "m3", "optional",
          ["storage_capacity"], when_absent="The product's volume is unknown: storage capacity cannot be "
          "selected, and peak storage volume is not evaluated."),
    field("/products/-/order_days", "The days on which an order for the product may be placed, such as a "
          "supplier's delivery days. Each is a day number within the horizon.", None, "optional",
          when_absent="An order may be placed on any day.",
          when_empty="No order may be placed for the product within the horizon."),
    field("/products/-/lost_sale_cost", "The cost of one unit of demand not met, which prices a soft fill "
          "rate's shortfall.", CURRENCY, "optional", [], when_soft=["fill_rate"],
          when_absent="Lost sales have no price: a soft fill rate cannot be selected for the product."),
]

SOLUTION_FIELDS = [
    {"path": "/orders/-/product_id", "unit": None,
     "description": "The product the order line plans."},
    {"path": "/orders/-/quantities", "unit": "1",
     "description": "The units of the product ordered on each day of the horizon, one entry per day; 0 "
                    "places no order that day."},
]

ISSUE_CODES = [
    {"code": "HORIZON_MISMATCH", "description": "A product's demand does not have one entry per day of the "
                                                "horizon."},
]

# ---------------------------------------------------------------------------------------------
# Rules, metrics, objectives, constraints
# ---------------------------------------------------------------------------------------------

RULES = [
    {"id": "each_product_planned_once", "kind": "validity", "fields": ["/products/-/id"],
     "description": "The plan has exactly one order line for every product in the input."},
    {"id": "known_products_only", "kind": "validity", "fields": ["/products/-/id"],
     "description": "Order lines name only products in the input."},
    {"id": "one_quantity_per_day", "kind": "validity", "fields": ["/horizon_days"],
     "description": "Each order line has one quantity for each day of the horizon: the units ordered "
                    "that day, 0 for no order."},
    {"id": "orders_on_order_days", "kind": "input_data", "fields": ["/products/-/order_days"],
     "description": "A product with order days is ordered only on those days."},
]


def money_tolerance():
    return {"relative": 1e-9, "absolute": 1e-6}


METRICS = [
    {"id": "total_cost", "unit": CURRENCY, "tolerance": money_tolerance(),
     "description": "Ordering cost plus holding cost plus waste cost, over the horizon."},
    {"id": "ordering_cost", "unit": CURRENCY, "tolerance": money_tolerance(),
     "description": "The sum over orders placed within the horizon (quantity above 0) of the product's "
                    "order cost, including orders that arrive after the horizon."},
    {"id": "holding_cost", "unit": CURRENCY, "tolerance": money_tolerance(),
     "description": "The sum over products and days of the stock at the end of the day, after expired "
                    "units are discarded, times the product's holding cost."},
    {"id": "waste_cost", "unit": CURRENCY, "tolerance": money_tolerance(),
     "description": "The sum over products of the units that expire within the horizon times the "
                    "product's unit price."},
    {"id": "lost_sales", "unit": "1", "tolerance": {"relative": 1e-9, "absolute": 1e-9},
     "description": "Units of demand not met, summed over products and days."},
    {"id": "fill_rate", "unit": "1", "tolerance": {"relative": 0, "absolute": 1e-9},
     "description": "Units of demand met divided by units demanded, over all products and days; 1 when "
                    "nothing is demanded."},
    {"id": "expired_units", "unit": "1", "tolerance": {"relative": 1e-9, "absolute": 1e-9},
     "description": "Units that expire within the horizon, summed over products. Stock still on hand at "
                    "the end of the horizon is not counted, whatever its age."},
    {"id": "order_count", "unit": "1", "tolerance": {"relative": 0, "absolute": 0},
     "description": "The number of orders placed: product-days with a quantity above 0."},
    {"id": "peak_storage_volume", "unit": "m3", "tolerance": {"relative": 1e-9, "absolute": 1e-9},
     "description": "The largest total volume of stock on hand after a day's receipts, before that "
                    "day's demand. Not evaluated, with a reason, when a product has no unit volume."},
]

SCALE_SCHEMA = {
    "type": "object",
    "properties": {"scale": {"type": "number", "exclusiveMinimum": 0, "default": 1}},
    "additionalProperties": False,
}


def scale_field(unit, example):
    return {"name": "scale", "unit": unit, "whenAbsent": None,
            "description": f"The objective's value is divided by it in the combined objective, so that "
                           f"objectives in different units trade off on chosen terms; {example}"}


OBJECTIVES = [
    {"id": "minimize_total_cost", "metric": "total_cost", "direction": "minimize",
     "parametersSchema": SCALE_SCHEMA,
     "parameterFields": [scale_field(CURRENCY, "for example the total cost of a plan the client has.")]},
    {"id": "minimize_lost_sales", "metric": "lost_sales", "direction": "minimize",
     "parametersSchema": SCALE_SCHEMA,
     "parameterFields": [scale_field("1", "for example the lost sales of a plan the client has.")]},
]

DAY_DETAIL = {
    "type": "object",
    "properties": {"day": {"type": "integer", "minimum": 0, "maximum": MAX_DAYS - 1}},
    "required": ["day"],
    "additionalProperties": False,
}

CONSTRAINTS = [
    {"id": "fill_rate", "unit": "1", "penaltyUnit": CURRENCY,
     "description": "Each product in scope meets at least `minimum` of its demand over the horizon. A "
                    "product's fill rate is units met over units demanded, and 1 when it has no demand. "
                    "The violation is the sum over products of the minimum minus the fill rate, where "
                    "positive.",
     "parametersSchema": {
         "type": "object",
         "properties": {
             "minimum": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.95},
             "products": {"type": "array", "uniqueItems": True, "maxItems": 100, "items": ID},
         },
         "additionalProperties": False,
     },
     "parameterFields": [
         {"name": "minimum", "unit": "1", "whenAbsent": None,
          "description": "The least fill rate each product in scope must reach, from 0 to 1."},
         {"name": "products", "unit": None, "whenAbsent": "Every product.",
          "description": "The IDs of the products in scope. An empty list, like an absent one, means "
                         "every product."},
     ],
     "location": "A product in scope whose fill rate is below the minimum.",
     "penalty": "The sum over located products of the minimum minus the fill rate, times the product's "
                "total demand, times its lost sale cost: what the sales short of the target are worth.",
     "satisfiedWithin": 1e-9},
    {"id": "days_of_stock", "unit": "d",
     "description": "At the end of each day, each product's stock covers at least `minimum_days` days of "
                    "its following forecast demand. Cover is counted day by day from the next day: a day "
                    "whose demand the remaining stock meets counts 1 (a day with no demand always does), "
                    "and the first day it cannot meet counts the fraction it can. Stock that covers every "
                    "remaining day of the horizon satisfies the constraint, so the last day always does. "
                    "The violation is the sum over products and days of the minimum minus the cover, "
                    "where positive.",
     "parametersSchema": {
         "type": "object",
         "properties": {"minimum_days": {"type": "number", "minimum": 0, "maximum": MAX_DAYS}},
         "required": ["minimum_days"],
         "additionalProperties": False,
     },
     "parameterFields": [
         {"name": "minimum_days", "unit": "d", "whenAbsent": None,
          "description": "The days of following demand the closing stock must cover."},
     ],
     "location": "A product on a day whose closing stock covers fewer days than the minimum. The path is "
                 "the product; the detail gives the day.",
     "locationDetailSchema": DAY_DETAIL,
     "penalty": None,
     "satisfiedWithin": 1e-9},
    {"id": "storage_capacity", "unit": "m3",
     "description": "On each day, the stock on hand after that day's receipts, before its demand, takes "
                    "at most the storage capacity: the sum over products of units times unit volume. The "
                    "violation is the sum over days of the volume above the capacity.",
     "parametersSchema": {"type": "object", "maxProperties": 0},
     "parameterFields": [],
     "location": "A day on which stock takes more volume than the capacity. The path is the storage "
                 "capacity; the detail gives the day.",
     "locationDetailSchema": DAY_DETAIL,
     "penalty": None,
     "satisfiedWithin": 1e-9},
    {"id": "waste_limit", "unit": "1",
     "description": "Each product has at most `maximum` units expire within the horizon. Only products "
                    "with a shelf life can break it. The violation is the sum over products of expired "
                    "units above the maximum.",
     "parametersSchema": {
         "type": "object",
         "properties": {"maximum": {"type": "number", "minimum": 0, "maximum": 1e9, "default": 0}},
         "additionalProperties": False,
     },
     "parameterFields": [
         {"name": "maximum", "unit": "1", "whenAbsent": None,
          "description": "The most units of one product that may expire over the horizon."},
     ],
     "location": "A product with more expired units than the maximum.",
     "penalty": None,
     "satisfiedWithin": 1e-9},
]

COMBINED_OBJECTIVE = {
    "form": "weighted_sum",
    "value": "number",
    "description": "The sum over selected objectives of weight times value divided by scale, plus the sum "
                   "over soft instances of weight times penalty. The two objectives are in different "
                   "units, so a client that selects both should send scales.",
    "tolerance": {"relative": 1e-9, "absolute": 1e-6},
}

# ---------------------------------------------------------------------------------------------


def digest(path: Path) -> dict:
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def definition() -> dict:
    cases = sorted((PACKAGE / "cases").glob("*.json"))
    return {
        "kind": "ProblemDefinition",
        "id": "inventory.replenishment",
        "version": "0.2.0",
        "title": "Replenishment planning with a deterministic daily demand forecast",
        "inputSchema": with_vendor_data(INPUT_SCHEMA),
        "solutionSchema": SOLUTION_SCHEMA,
        "inputFields": INPUT_FIELDS,
        "solutionFields": SOLUTION_FIELDS,
        "issueCodes": ISSUE_CODES,
        "rules": RULES,
        "metrics": METRICS,
        "objectives": OBJECTIVES,
        "constraints": CONSTRAINTS,
        "combinedObjective": COMBINED_OBJECTIVE,
        "openEnums": [],
        "evaluator": {"path": "evaluator.py", "digest": digest(PACKAGE / "evaluator.py"),
                      "command": ["python3", "evaluator.py"]},
        "cases": [
            {"path": f"cases/{case.name}", "digest": digest(case),
             "layer": json.loads(case.read_text(encoding="utf-8"))["layer"]}
            for case in cases
        ],
        "tolerance": {"relative": 1e-9, "absolute": 1e-9},
    }


def main() -> int:
    text = json.dumps(definition(), indent=2, ensure_ascii=False) + "\n"
    target = PACKAGE / "definition.json"
    if "--check" in sys.argv[1:]:
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            print("out of date: problems/inventory.replenishment/0.2.0/definition.json "
                  "(run python3 problems/inventory.replenishment/build.py)")
            return 1
        return 0
    target.write_text(text, encoding="utf-8", newline="\n")
    print(hashlib.sha256(text.encode("utf-8")).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
