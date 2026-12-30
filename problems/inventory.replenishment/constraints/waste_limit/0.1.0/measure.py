"""inventory.replenishment constraint waste_limit 0.1.0: each product's expired units, at most a maximum.
`base` is the base module."""


def measure(view, parameters):
    locations = [{"path": f"/input/products/{i}", "amount": run["expired"] - parameters["maximum"]}
                 for i, run in enumerate(view.runs) if run["expired"] > parameters["maximum"]]
    return {"violation": sum(location["amount"] for location in locations), "locations": locations}


METRICS = {}
