"""Solve and independently evaluate two selections on the same delayed input."""
import json
import sys
from pathlib import Path

from ocp_sdk import Client, DefinitionPackage
from ocp_sdk.http_binding import HttpTransport


def main(endpoint: str) -> None:
    folder = Path(__file__).resolve().parents[2] / "problems/routing.vehicles/0.3.0"
    package = DefinitionPackage(folder)
    client = Client(HttpTransport(endpoint))
    capability = client.get_capability({"id": "routing.vehicles", "version": "0.3.0"})
    example = json.loads((folder / "cases/page-example.json").read_text(encoding="utf-8"))
    data = example["request"]["input"]
    for vehicle in data["vehicles"]:
        vehicle.pop("shift", None)
        vehicle["capacity"].pop("volume", None)
    for visit in data["visits"]:
        visit["demand"].pop("volume", None)
    matrix = data["matrix"]
    matrix["durations"][matrix["nodes"].index("hub")][matrix["nodes"].index("c")] += 300
    demand = {v["id"]: v["demand"]["weight"] for v in data["visits"]}
    limits = {v["id"]: v["capacity"]["weight"] for v in data["vehicles"]}
    for capacity in (False, True):
        ids = ["time_windows", "all_visits_assigned"]
        if capacity:
            ids.insert(0, "weight_capacity")
        selection = {
            "objectives": [{"id": "minimize_total_distance", "weight": 1, "parameters": {"scale": 1}}],
            "constraints": [{"id": k, "instanceId": k, "hardness": "hard", "parameters": {}} for k in ids],
        }
        request = client.solve_request(capability, data, selection, time_limit_ms=1000)
        result = client.solve(request)
        if not client.verify(result, package, request).ok:
            raise SystemExit("Verification failed. Check the applied version and digest.")
        if result["status"] not in ("feasible", "optimal"):
            print(ids, result["status"])
            continue
        metrics = {m["id"]: m["value"] for m in result["metrics"]}
        overload = sum(
            max(0, sum(demand[s["visit"]] for s in route["stops"]) - limits[route["vehicle"]])
            for route in result["solution"]["routes"]
        )
        print(result["problemDefinition"], ids, result["status"])
        print("metres", metrics["total_distance"], "missing", metrics["unassigned_visits"], "overload", overload)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
