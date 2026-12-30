"""Shared helpers for the build scripts of the Problem Definition packages under problems/.

`with_vendor_data` gives every object of an input schema its vendor data slot, as the specification
requires of every Problem Definition published from protocol version 2026-12-11 on
(problem-definitions.mdx, "Vendor data"). Authors write nothing for it; the definition check
(scripts/check-definitions.mjs) refuses an input schema without it.
"""

from __future__ import annotations

import copy
from typing import Any

VENDOR_DATA = {"$ref": "https://optimizationcontextprotocol.io/schemas/draft/core.json#/$defs/VendorData"}


def _is_object(node: dict) -> bool:
    kind = node.get("type")
    return kind is None or kind == "object" or (isinstance(kind, list) and "object" in kind)


def with_vendor_data(schema: Any) -> Any:
    """A copy of the schema in which every object schema that declares `properties` also accepts `vendorData`."""
    schema = copy.deepcopy(schema)

    def walk(node: Any, under_properties: bool = False) -> None:
        if isinstance(node, dict):
            if not under_properties and isinstance(node.get("properties"), dict) and _is_object(node):
                if "vendorData" in node["properties"] and node["properties"]["vendorData"] != VENDOR_DATA:
                    raise ValueError("an input field is already named vendorData")
                node["properties"] = {**node["properties"], "vendorData": VENDOR_DATA}
            for key, value in node.items():
                if key == "properties" and isinstance(value, dict):
                    for field in value.values():
                        walk(field)
                else:
                    walk(value, False)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(schema)
    return schema
