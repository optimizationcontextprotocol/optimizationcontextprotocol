"""inventory.replenishment base 0.3.0: the horizon and the products with their daily demand, stock, lead
times, costs, shelf lives and order days; the solution's order quantities; the rules; the cost, lost sales,
fill rate, expiry and order metrics. Python standard library only.

After the rules hold, the plan is simulated day by day:

  for each day t and each product:
    1. receive the order placed on day t - lead time (with lead time 0, today's order);
    2. meet the day's demand from stock, oldest units first; demand not met is lost;
    3. discard units whose shelf life ends that day;
    4. what remains is the day's closing stock, on which holding cost is charged.
"""


def issue(code, path, message, rule=None):
    found = {"code": code, "path": path, "message": message}
    if rule:
        found["rule"] = rule
    return found


class View:
    def __init__(self, problem):
        self.input = problem
        self.ids = {p["id"] for p in problem["products"]}
        self.solution = None
        self.runs = None


def check_input(problem):
    """What the input schema cannot say: unique IDs, one demand per day, order days in the horizon."""
    issues = []
    days = problem["horizon_days"]
    seen = set()
    for i, product in enumerate(problem["products"]):
        if product["id"] in seen:
            issues.append(issue("DUPLICATE_ID", f"/input/products/{i}/id", f"product {product['id']} appears twice"))
        seen.add(product["id"])
        if len(product["demand"]) != days:
            issues.append(issue("HORIZON_MISMATCH", f"/input/products/{i}/demand",
                                f"{len(product['demand'])} days of demand for a horizon of {days} days"))
        for k, day in enumerate(product.get("order_days", [])):
            if day >= days:
                issues.append(issue("UNKNOWN_REFERENCE", f"/input/products/{i}/order_days/{k}",
                                    f"day {day} is outside the horizon of {days} days"))
    return issues, View(problem)


def check_products(view, parameters, path):
    """A part's `products` parameter names products of the input."""
    return [issue("UNKNOWN_REFERENCE", f"{path}/products/{k}", f"no product {product}")
            for k, product in enumerate(parameters.get("products", [])) if product not in view.ids]


def in_scope(product, parameters):
    scope = parameters.get("products") or []
    return not scope or product["id"] in scope


def check_solution(view, solution):
    """The rules: each product planned once, known products only, one quantity a day, order days."""
    problem = view.input
    issues = []
    days = problem["horizon_days"]
    products = {p["id"]: p for p in problem["products"]}
    planned = set()
    for k, line in enumerate(solution["orders"]):
        product = products.get(line["product_id"])
        if product is None:
            issues.append(issue("UNKNOWN_REFERENCE", f"/solution/orders/{k}/product_id",
                                f"no product {line['product_id']}", "known_products_only"))
            continue
        if line["product_id"] in planned:
            issues.append(issue("RULE_BROKEN", f"/solution/orders/{k}",
                                f"product {line['product_id']} has a second order line", "each_product_planned_once"))
            continue
        planned.add(line["product_id"])
        if len(line["quantities"]) != days:
            issues.append(issue("RULE_BROKEN", f"/solution/orders/{k}/quantities",
                                f"{len(line['quantities'])} quantities for a horizon of {days} days",
                                "one_quantity_per_day"))
            continue
        if "order_days" in product:
            allowed = set(product["order_days"])
            for t, quantity in enumerate(line["quantities"]):
                if quantity > 0 and t not in allowed:
                    issues.append(issue("RULE_BROKEN", f"/solution/orders/{k}/quantities/{t}",
                                        f"an order on day {t}, which is not an order day", "orders_on_order_days"))
    for i, product in enumerate(problem["products"]):
        if product["id"] not in planned:
            issues.append(issue("RULE_BROKEN", f"/input/products/{i}",
                                f"product {product['id']} has no order line", "each_product_planned_once"))
    if not issues:
        view.solution = solution
        view.runs = simulate(problem, solution)
    return issues


def simulate(problem, solution):
    """Runs the plan day by day and returns, per product, what happened."""
    days = problem["horizon_days"]
    plan = {line["product_id"]: line["quantities"] for line in solution["orders"]}
    runs = []
    for product in problem["products"]:
        quantities = plan[product["id"]]
        life = product.get("shelf_life_days")
        lead = product["lead_time_days"]
        batches = []  # [last day it can be sold or None, units], oldest first
        if product["initial_stock"] > 0:
            batches.append([None if life is None else life - 1, product["initial_stock"]])
        run = {"met": 0, "demanded": 0, "lost": 0, "expired": 0, "orders": 0,
               "opening": [], "closing": []}
        for t in range(days):
            if t - lead >= 0 and quantities[t - lead] > 0:
                batches.append([None if life is None else t + life - 1, quantities[t - lead]])
            run["opening"].append(sum(units for _, units in batches))
            need = product["demand"][t]
            run["demanded"] += need
            for batch in batches:
                take = min(batch[1], need)
                batch[1] -= take
                need -= take
                run["met"] += take
                if need == 0:
                    break
            run["lost"] += need
            run["expired"] += sum(units for last, units in batches if last == t)
            batches = [b for b in batches if b[1] > 0 and b[0] != t]
            run["closing"].append(sum(units for _, units in batches))
        run["orders"] = sum(1 for q in quantities if q > 0)
        runs.append(run)
    return runs


def fill_rate(met, demanded):
    return 1 if demanded == 0 else met / demanded


def ordering(view):
    return sum(run["orders"] * p["order_cost"] for p, run in zip(view.input["products"], view.runs))


def holding(view):
    return sum(sum(run["closing"]) * p["holding_cost"] for p, run in zip(view.input["products"], view.runs))


def waste(view):
    return sum(run["expired"] * p["unit_price"] for p, run in zip(view.input["products"], view.runs))


def value(x):
    return {"value": x, "reason": None}


METRICS = {
    "total_cost": lambda view, parameters: value(ordering(view) + holding(view) + waste(view)),
    "ordering_cost": lambda view, parameters: value(ordering(view)),
    "holding_cost": lambda view, parameters: value(holding(view)),
    "waste_cost": lambda view, parameters: value(waste(view)),
    "lost_sales": lambda view, parameters: value(sum(run["lost"] for run in view.runs)),
    "fill_rate": lambda view, parameters: value(fill_rate(sum(run["met"] for run in view.runs),
                                                          sum(run["demanded"] for run in view.runs))),
    "expired_units": lambda view, parameters: value(sum(run["expired"] for run in view.runs)),
    "order_count": lambda view, parameters: value(sum(run["orders"] for run in view.runs)),
}
