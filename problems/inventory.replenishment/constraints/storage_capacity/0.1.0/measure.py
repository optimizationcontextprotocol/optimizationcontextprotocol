"""inventory.replenishment constraint storage_capacity 0.1.0: each day's opening stock within the storage
capacity by volume; and the metric peak_storage_volume. Adds the input fields `storage_capacity` and
`products/-/unit_volume`. `base` is the base module."""


def check_needed_data(view, instances):
    issues = []
    if "storage_capacity" not in view.input:
        issues.append(base.issue("MISSING_REQUIRED_DATA", "/input/storage_capacity",
                                 "storage_capacity is selected but the input has no storage capacity"))
    for k, product in enumerate(view.input["products"]):
        if "unit_volume" not in product:
            issues.append(base.issue("MISSING_REQUIRED_DATA", f"/input/products/{k}/unit_volume",
                                     "storage_capacity is selected but the product has no unit volume"))
    return issues


def volumes(view):
    products = view.input["products"]
    if not all("unit_volume" in p for p in products):
        return None
    return [sum(run["opening"][t] * p["unit_volume"] for p, run in zip(products, view.runs))
            for t in range(view.input["horizon_days"])]


def peak_storage_volume(view, parameters):
    found = volumes(view)
    if found is None:
        return {"value": None, "reason": "a product has no unit_volume"}
    return {"value": max(found), "reason": None}


def measure(view, parameters):
    capacity = view.input["storage_capacity"]
    locations = [{"path": "/input/storage_capacity", "amount": volume - capacity, "detail": {"day": t}}
                 for t, volume in enumerate(volumes(view)) if volume > capacity]
    return {"violation": sum(location["amount"] for location in locations), "locations": locations}


METRICS = {"peak_storage_volume": peak_storage_volume}
