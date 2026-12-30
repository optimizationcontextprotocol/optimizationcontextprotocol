"""inventory.replenishment constraint days_of_stock 0.1.0: each day's closing stock covers at least a number of
days of the following demand. `base` is the base module."""


def cover(stock, following):
    """Days of following demand the stock covers; None when it covers every remaining day."""
    days = 0
    for need in following:
        if stock >= need:
            stock -= need
            days += 1
        else:
            return days + stock / need
    return None


def measure(view, parameters):
    locations = []
    for i, (p, run) in enumerate(zip(view.input["products"], view.runs)):
        for t, stock in enumerate(run["closing"]):
            days = cover(stock, p["demand"][t + 1:])
            if days is not None and days < parameters["minimum_days"]:
                locations.append({"path": f"/input/products/{i}",
                                  "amount": parameters["minimum_days"] - days, "detail": {"day": t}})
    return {"violation": sum(location["amount"] for location in locations), "locations": locations}


METRICS = {}
