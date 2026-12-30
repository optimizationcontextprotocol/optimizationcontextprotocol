"""inventory.replenishment constraint fill_rate 0.1.0: each product's share of demand met, at least a minimum.
A soft instance's penalty is the lost sales below the minimum times their cost. Adds the input field
`products/-/lost_sale_cost`. `base` is the base module."""


def check_parameters(view, parameters, path):
    return base.check_products(view, parameters, path)


def check_needed_data(view, instances):
    """A soft instance needs every product's lost sale cost, in its scope or not: the field's declaration requires it
    at every product when fill_rate is selected soft."""
    if not any(instance["hardness"] == "soft" for instance in instances):
        return []
    return [base.issue("MISSING_REQUIRED_DATA", f"/input/products/{k}/lost_sale_cost",
                       "fill_rate is selected soft but the product has no lost sale cost")
            for k, product in enumerate(view.input["products"]) if "lost_sale_cost" not in product]


def shortfalls(view, parameters):
    for i, (p, run) in enumerate(zip(view.input["products"], view.runs)):
        if not base.in_scope(p, parameters):
            continue
        short = parameters["minimum"] - base.fill_rate(run["met"], run["demanded"])
        if short > 0:
            yield i, p, run, short


def measure(view, parameters):
    locations = [{"path": f"/input/products/{i}", "amount": short} for i, _, _, short in shortfalls(view, parameters)]
    return {"violation": sum(location["amount"] for location in locations), "locations": locations}


def penalty(view, parameters, measured):
    total = 0
    for _, p, run, short in shortfalls(view, parameters):
        total += short * run["demanded"] * p["lost_sale_cost"]
    return total


METRICS = {}
