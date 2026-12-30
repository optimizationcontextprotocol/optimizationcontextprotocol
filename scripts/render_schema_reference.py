"""Render the Core schema reference page from schema/draft/core.schema.json.

Writes docs/specification/draft/schema.mdx: the types grouped by area (AREAS below: messages,
capability, selections, results, problem definition package, conformance reports, common types),
each with its description, a link to the specification section that gives its rules, the types
that use it, a table of its fields, and the examples that core.ts names with
`@example Title` followed by `{@includeCode ./examples/Type/name.json}`, as MCP's
schema.ts does. The example files are in schema/draft/examples.

It also fills every `{/* fields: Type ... */}` ... `{/* end fields */}` pair on the other
English specification pages with the field table of those types, so that each operation page
shows its messages' fields from the same source. Several names, or a union, give one table. The schema itself is generated from
schema/draft/core.ts, so edit that file and run `npm run generate:schema`,
which also runs this script.

With --check, it writes nothing and exits with status 1 if the page is out of date.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_examples import to_json  # noqa: E402  the pages' JSON layout

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "draft" / "core.schema.json"
PAGE = ROOT / "docs" / "specification" / "draft" / "schema.mdx"
SOURCE = ROOT / "schema" / "draft" / "core.ts"


def examples_by_type() -> dict[str, list[tuple[str, str]]]:
    """For each type in core.ts, its (title, example path) pairs, in the order core.ts gives them."""
    found: dict[str, list[tuple[str, str]]] = {}
    pattern = re.compile(r"/\*\*((?:(?!\*/).)*)\*/\s*export (?:interface|type) (\w+)", re.S)
    for doc, name in pattern.findall(SOURCE.read_text(encoding="utf-8")):
        tags = re.findall(r"@example ([^\n]+)\n\s*\*\s*\{@includeCode \./(examples/[^}]+)\}", doc)
        if tags:
            found[name] = [(title.strip(), path) for title, path in tags]
    return found


EXAMPLES = examples_by_type()

# Fields shown first, in this order; the rest keep the schema's order.
FIRST = ["protocolVersion", "kind", "jobId", "solveId", "problemDefinition"]

# The page's areas, as MCP's schema page groups its types by `@category`: each area has a short
# introduction and its types, each with the specification page (and section) that gives its
# rules. Every type in the schema is in exactly one area; the script stops if one is missing.
S = "/specification/draft/"
AREAS = [
    ("Messages",
     "Every message a client and a server exchange, by operation. Every message has `protocolVersion` and "
     "`kind`, and a receiver rejects fields that a type does not list.",
     [("Message", S + "basic#messages"),
      ("GetCapabilityRequest", S + "server/capability"), ("GetCapabilityResult", S + "server/capability"),
      ("GetInputSchemaRequest", S + "server/input-schema"), ("GetInputSchemaResult", S + "server/input-schema"),
      ("ValidGetInputSchemaResult", S + "server/input-schema"), ("InvalidGetInputSchemaResult", S + "server/input-schema"),
      ("ValidateRequest", S + "server/validate"), ("ValidateResult", S + "server/validate"),
      ("ValidValidateResult", S + "server/validate"), ("InvalidValidateResult", S + "server/validate"),
      ("SolveRequest", S + "server/solve"), ("SolveResult", S + "server/solve#statuses-and-proofs"),
      ("FeasibleSolveResult", S + "server/solve#statuses-and-proofs"),
      ("OptimalSolveResult", S + "server/solve#statuses-and-proofs"),
      ("InfeasibleSolveResult", S + "server/solve#statuses-and-proofs"),
      ("UnknownSolveResult", S + "server/solve#statuses-and-proofs"),
      ("InvalidRequestSolveResult", S + "server/solve#error-handling"),
      ("EvaluateRequest", S + "server/evaluate"), ("EvaluateResult", S + "server/evaluate"),
      ("ValidEvaluateResult", S + "server/evaluate#valid-and-invalid-solutions"),
      ("InvalidEvaluateResult", S + "server/evaluate#valid-and-invalid-solutions"),
      ("GetJobRequest", S + "server/jobs#get-a-job"), ("CancelJobRequest", S + "server/jobs#cancelling"),
      ("SolveJob", S + "server/jobs"), ("PendingSolveJob", S + "server/jobs#states"),
      ("DoneSolveJob", S + "server/jobs#states"),
      ("Failure", S + "basic#failures"),
      ("Conformance", S + "conformance")]),
    ("Capability",
     "What a server declares in `GetCapabilityResult`: the definition it serves, what a client can select, "
     "and the limits and features it supports.",
     [("ServedProblemDefinition", S + "server/capability#served-definition"),
      ("ProblemDefinitionVersion", S + "basic/versioning#how-a-server-matches-a-version"),
      ("ServedProblemDefinitionVersion", S + "server/capability#served-definition"),
      ("VendorDataDeclaration", S + "server/capability#vendor-data"),
      ("ObjectiveDeclaration", S + "server/capability#objective-declaration"),
      ("ConstraintDeclaration", S + "server/capability#constraint-declaration"),
      ("MetricDeclaration", S + "server/capability#metrics"),
      ("OpenEnum", S + "server/capability#open-enums"), ("OpenEnumValue", S + "server/capability#open-enums"),
      ("BudgetBounds", S + "server/capability#budget"),
      ("SizeLimits", S + "server/capability#size-limits"), ("BindingSizeLimits", S + "server/capability#size-limits"),
      ("CertificateKind", S + "server/capability#certificate-kinds"),
      ("JobSupport", S + "server/capability#job-support"),
      ("JobPolicy", S + "server/capability#job-support")]),
    ("Selections",
     "What a client selects from a capability, how a server applies it, and the input a selection needs.",
     [("Selection", S + "basic/selection#selected-objectives-and-constraints"),
      ("ObjectiveSelection", S + "basic/selection#selected-objectives-and-constraints"),
      ("ConstraintSelection", S + "basic/selection#selected-objectives-and-constraints"),
      ("HardConstraintSelection", S + "basic/selection#selected-objectives-and-constraints"),
      ("SoftConstraintSelection", S + "basic/selection#selected-objectives-and-constraints"),
      ("AppliedSelection", S + "basic/selection#applied-selection"),
      ("AppliedObjective", S + "basic/selection#applied-selection"),
      ("AppliedConstraint", S + "basic/selection#applied-selection"),
      ("HardAppliedConstraint", S + "basic/selection#applied-selection"),
      ("SoftAppliedConstraint", S + "basic/selection#applied-selection"),
      ("RequiredField", S + "server/input-schema"), ("RecommendedField", S + "server/input-schema"),
      ("Budget", S + "server/solve#time-budget")]),
    ("Results",
     "The parts of solve and evaluate results: the combined objective, metrics, constraint evaluations, "
     "issues, proofs and provenance.",
     [("ObjectiveValue", S + "problem-definitions#combined-objective"),
      ("Metric", S + "server/solve#metrics-and-constraint-evaluations"),
      ("EvaluatedMetric", S + "server/solve#metrics-and-constraint-evaluations"),
      ("NotEvaluatedMetric", S + "server/solve#metrics-and-constraint-evaluations"),
      ("ConstraintEvaluation", S + "server/solve#metrics-and-constraint-evaluations"),
      ("EvaluatedConstraint", S + "server/solve#metrics-and-constraint-evaluations"),
      ("NotEvaluatedConstraint", S + "server/solve#metrics-and-constraint-evaluations"),
      ("ViolationLocation", S + "problem-definitions#constraints"),
      ("Issue", S + "basic#issues"), ("FailureError", S + "basic#error-codes"),
      ("Termination", S + "server/solve#termination"),
      ("OptimalityProof", S + "server/solve#statuses-and-proofs"),
      ("InfeasibilityProof", S + "server/solve#statuses-and-proofs"),
      ("SolverReportedOptimality", S + "server/solve#statuses-and-proofs"),
      ("SolverReportedInfeasibility", S + "server/solve#statuses-and-proofs"),
      ("ConflictSetInfeasibility", S + "server/solve#statuses-and-proofs"),
      ("ConflictSet", S + "server/solve#statuses-and-proofs"),
      ("CheckedOptimality", S + "server/solve#statuses-and-proofs"),
      ("CheckedInfeasibility", S + "server/solve#statuses-and-proofs"),
      ("Checker", S + "server/solve#statuses-and-proofs"),
      ("Provenance", S + "server/solve#provenance"),
      ("Fingerprints", S + "server/solve#provenance")]),
    ("Problem Definition package",
     "The files of a Problem Definition package: `definition.json`, the reference Evaluator's request and "
     "response, and the case files.",
     [("ProblemDefinition", S + "problem-definitions#packages"),
      ("InputFieldDefinition", S + "problem-definitions#absent-and-empty-values"),
      ("SolutionFieldDefinition", S + "problem-definitions#what-a-definition-contains"),
      ("IssueCodeDefinition", S + "basic#issues"),
      ("DefinitionRule", S + "problem-definitions#rules"),
      ("MetricDefinition", S + "problem-definitions#metrics"),
      ("ObjectiveDefinition", S + "problem-definitions#objectives-metrics-and-the-combined-objective"),
      ("ConstraintDefinition", S + "problem-definitions#constraints"),
      ("ParameterField", S + "problem-definitions#absent-and-empty-values"),
      ("CombinedObjectiveDefinition", S + "problem-definitions#combined-objective"),
      ("CombinedObjectiveForm", S + "problem-definitions#combined-objective"),
      ("CoreCombinedObjectiveDefinition", S + "problem-definitions#combined-objective"),
      ("OpenEnumDefinition", S + "server/capability#open-enums"),
      ("PackageFile", S + "problem-definitions#packages"),
      ("EvaluatorFile", S + "problem-definitions#packages"),
      ("ProblemDefinitionCase", S + "problem-definitions#packages"),
      ("ProblemDefinitionCaseFile", S + "problem-definitions#packages"),
      ("ProblemDefinitionCaseExpectation", S + "problem-definitions#packages"),
      ("CaseInfeasibility", S + "problem-definitions#cases-that-admit-no-plan"),
      ("EvaluatorRequest", S + "problem-definitions#packages"),
      ("EvaluatorResponse", S + "problem-definitions#responses-by-situation"),
      ("EvaluatorMetric", S + "problem-definitions#packages"),
      ("EvaluatorConstraint", S + "problem-definitions#packages"),
      ("LockFile", S + "problem-definitions#assembly")]),
    ("Bases, parts and locks",
     "The documents a Problem Definition is built from: a base, constraint parts and objective parts, each "
     "versioned on its own, and the lock that pins them. Checked when they are written and published; not sent "
     "between client and server, except the lock, which a server serves in its capability.",
     [("BasePackage", S + "problem-definitions#bases"),
      ("ConstraintPackage", S + "problem-definitions#parts"),
      ("ObjectivePackage", S + "problem-definitions#parts"),
      ("ProblemDefinitionLock", S + "problem-definitions#locks"),
      ("PackagePin", S + "problem-definitions#locks"),
      ("OtherPartPin", S + "problem-definitions#parts"),
      ("Assembler", S + "problem-definitions#assembly"),
      ("BaseRange", S + "problem-definitions#parts"),
      ("PartInput", S + "problem-definitions#parts"),
      ("InputAddition", S + "problem-definitions#parts"),
      ("PartVendorData", S + "problem-definitions#vendor-data"),
      ("ModuleFile", S + "problem-definitions#parts"),
      ("PackageReference", S + "problem-definitions#cases-of-a-base-or-part"),
      ("PackageCaseFile", S + "problem-definitions#cases-of-a-base-or-part"),
      ("PackageCaseExpectation", S + "problem-definitions#cases-of-a-base-or-part")]),
    ("Conformance reports",
     "The parts of a conformance report.",
     [("ConformanceCheck", S + "conformance#how-checks-are-judged"),
      ("OutsideDefinition", S + "conformance#outside-the-definition"),
      ("ServerDeclaredItem", S + "conformance#outside-the-definition")]),
    ("Common types",
     "Types that many messages and documents share.",
     [("ProtocolVersion", S + "basic/versioning"), ("Extensions", S + "basic/extensions#extension-objects"), ("VendorId", S + "basic/extensions#identifier"),
      ("Extension", S + "basic/extensions#extension-objects"),
      ("Reference", S + "problem-definitions#serving-a-definition"),
      ("VendorData", S + "problem-definitions#vendor-data"), ("Implementation", S + "server/solve#provenance"),
      ("Digest", S + "problem-definitions#digest"),
      ("JsonObject", S + "basic#json-schema-usage"), ("Text", S + "basic#message-format"),
      ("TimeWindow", S + "problem-definitions#core-data-types"),
      ("Unit", S + "problem-definitions#units"), ("UnitCode", S + "problem-definitions#units"),
      ("UnitFromInput", S + "problem-definitions#units"), ("MoneyRate", S + "problem-definitions#units"),
      ("Tolerance", S + "problem-definitions#tolerances")]),
]

HEADER = """---
title: "Schema reference"
---

{/* Generated by scripts/render_schema_reference.py from schema/draft/core.schema.json. Edit schema/draft/core.ts, not this page. */}

This page lists every type in the Core schema, a JSON Schema 2020-12 document whose `$id` is `https://optimizationcontextprotocol.io/schemas/draft/core.json` (an identifier, not a location to fetch; see [JSON Schema usage](/specification/draft/basic#json-schema-usage)). It is generated from the schema's source, `schema/draft/core.ts`. The pages on each operation explain what the fields mean and the rules that apply to them; this page gives their exact shape. Each type links to the page that gives its rules and to the types that use it.
"""

DEFINITIONS: dict = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"] if SCHEMA.exists() else {}

# Links point within the schema reference; on other pages, at it.
LINK_BASE = [""]


def link(name: str) -> str:
    return f"[`{name}`]({LINK_BASE[0]}#{name.lower()})"


def type_of(node: dict) -> str:
    if "$ref" in node:
        return link(node["$ref"].rsplit("/", 1)[1])
    if "const" in node:
        return f"`{json.dumps(node['const'])}`"
    if "enum" in node:
        return " \\| ".join(f"`{json.dumps(v)}`" for v in node["enum"])
    if "anyOf" in node:
        def flat(opts: list) -> list:
            out = []
            for o in opts:
                if set(o) == {"type"} and isinstance(o["type"], list):
                    out += [{"type": t} for t in o["type"]]
                else:
                    out.append(o)
            return out

        options = flat(node["anyOf"])
        for name, other in DEFINITIONS.items():
            inner = flat(other["anyOf"]) if "anyOf" in other else None
            if inner and name != "Message" and inner != options and all(o in options for o in inner):
                rest = [o for o in options if o not in inner]
                return " \\| ".join([link(name), *(type_of(o) for o in rest)])
        return " \\| ".join(type_of(option) for option in options)
    kind = node.get("type")
    if isinstance(kind, list):
        return " \\| ".join(type_of({**node, "type": k}) for k in kind)
    if kind == "array":
        item = type_of(node.get("items", {}))
        return f"array of {item}"
    if kind == "object":
        if "properties" in node:
            inner = ", ".join(f"`{name}`" for name in node["properties"])
            return f"object with {inner}"
        return "object"
    if kind == "string" and "format" in node:
        return f"string ({node['format']})"
    if kind:
        return kind
    return "any JSON value"


def rules(node: dict) -> str:
    parts = []
    if "minLength" in node:
        parts.append(f"at least {node['minLength']} character")
    if "pattern" in node:
        parts.append(f"matches `{node['pattern']}`")
    if "minimum" in node and "maximum" in node:
        parts.append(f"{node['minimum']} to {node['maximum']}")
    elif "minimum" in node:
        parts.append(f"at least {node['minimum']}")
    if "exclusiveMinimum" in node:
        parts.append(f"greater than {node['exclusiveMinimum']}")
    if "minItems" in node:
        parts.append(f"at least {node['minItems']} item" + ("s" if node["minItems"] != 1 else ""))
    if "maxItems" in node:
        parts.append(f"at most {node['maxItems']} item" + ("s" if node["maxItems"] != 1 else ""))
    if node.get("uniqueItems"):
        parts.append("no duplicates")
    if "minProperties" in node:
        parts.append(f"at least {node['minProperties']} field")
    for key in ("properties",):
        for name, child in node.get(key, {}).items():
            inner = rules(child)
            if inner:
                parts.append(f"`{name}`: {inner}")
    return "; ".join(parts)


def cell(text: str) -> str:
    return " ".join(text.replace("|", "\\|").split())


def fields_table(definition: dict) -> str:
    properties = definition["properties"]
    required = set(definition.get("required", []))
    names = [n for n in FIRST if n in properties] + [n for n in properties if n not in FIRST]
    rows = ["| Field | Type | Required | Description |", "| --- | --- | --- | --- |"]
    for name in names:
        node = properties[name]
        description = node.get("description", "")
        extra = rules(node)
        if extra:
            first = extra[0].upper() + extra[1:]
            description = f"{description.rstrip('.')}. {first}." if description else f"{first}."
        rows.append(
            f"| `{name}` | {type_of(node)} | {'yes' if name in required else 'no'} | {cell(description)} |"
        )
    return "\n".join(rows)


def collapse(definitions: dict, types: list[str]) -> list[str]:
    """Show a named union once, instead of its members: `SolveResult`, not its four variants."""
    for name, node in definitions.items():
        members = [link(m) for m in refs(node)] if "properties" not in node and name != "Message" else []
        if len(members) > 1 and all(m in types for m in members):
            at = types.index(members[0])
            types = [t for t in types if t not in members]
            types.insert(min(at, len(types)), link(name))
    # A value a named enum already covers, as with Termination, is not repeated.
    enums = [definitions[t[2:t.index("`]")]].get("enum", []) for t in types
             if t.startswith("[`") and t[2:t.index("`]")] in definitions]
    types = [t for t in types if not (t.startswith('`"') and any(json.loads(t.strip("`")) in e for e in enums))]
    if set(types) == {"`true`", "`false`"}:
        types = ["boolean"]
    return types


def merged_table(definitions: dict, names: list[str]) -> str:
    """One field table for several types: a union's variants, or messages that share fields.
    A field's type joins its types in every variant; its description is the first variant's
    that has one, with rules only when every variant has the same; fields every variant has
    come first, and a field only some have says which."""
    variants = []
    for name in names:
        node = definitions[name]
        variants += refs(node) if "anyOf" in node and "properties" not in node else [name]
    order: list[str] = []
    for variant in variants:
        for field in definitions[variant]["properties"]:
            if field not in order:
                order.append(field)
    everywhere = [f for f in order if all(f in definitions[v]["properties"] for v in variants)]
    order = ([n for n in FIRST if n in everywhere] + [n for n in everywhere if n not in FIRST]
             + [n for n in order if n not in everywhere])
    rows = ["| Field | Type | Required | Description |", "| --- | --- | --- | --- |"]
    for field in order:
        having = [v for v in variants if field in definitions[v]["properties"]]
        nodes = [definitions[v]["properties"][field] for v in having]
        types: list[str] = []
        for node in nodes:
            for t in type_of(node).split(" \\| "):
                if t not in types:
                    types.append(t)
        types = collapse(definitions, types)
        described = next((n for n in nodes if n.get("description")), nodes[0])
        description = described.get("description", "")
        extras = {rules(n) for n in nodes}
        if len(extras) == 1 and (extra := extras.pop()):
            first = extra[0].upper() + extra[1:]
            description = f"{description.rstrip('.')}. {first}." if description else f"{first}."
        if len(having) < len(variants):
            only = sorted({n for n in names for v in having if v == n or v in refs(definitions[n])})
            description += " Only in " + " and ".join(f"`{n}`" for n in only) + "."
        required = all(field in definitions[v].get("required", []) for v in having)
        rows.append(f"| `{field}` | {' \\| '.join(types)} | {'yes' if required else 'no'} | {cell(description)} |")
    return "\n".join(rows)


FIELDS = re.compile(r"\{/\* fields: ([A-Za-z ]+) \*/\}\n.*?\{/\* end fields \*/\}", re.S)
PAGES = ROOT / "docs" / "specification" / "draft"
PAGES_KO = ROOT / "docs" / "ko" / "specification" / "draft"
# Keep generated examples and reference tables synchronized in both languages.
KOREAN_PAGES = True


def pages_with_fields(definitions: dict) -> list[tuple[Path, str]]:
    """Fill every `{/* fields: Type ... */}` pair on a specification page, English or Korean.

    The tables are the schema's own descriptions, in English, on the Korean pages too."""
    LINK_BASE[0] = "/specification/draft/schema"
    outputs = []
    for path in sorted([*PAGES.rglob("*.mdx"), *(PAGES_KO.rglob("*.mdx") if KOREAN_PAGES else [])]):
        if path == PAGE:
            continue
        content = path.read_text(encoding="utf-8")
        filled = FIELDS.sub(
            lambda m: f"{{/* fields: {m[1]} */}}\n{merged_table(definitions, m[1].split())}\n{{/* end fields */}}",
            content,
        )
        if filled != content or FIELDS.search(content):
            outputs.append((path, filled))
    LINK_BASE[0] = ""
    return outputs


def section(name: str, definition: dict, about: str | None = None, used_in: list[str] = ()) -> str:
    parts = [f"### {name}"]
    if definition.get("description"):
        parts.append(cell(definition["description"]))
    links = []
    if about:
        links.append(f"**Specified in:** {about}")
    if used_in:
        links.append("**Used in:** " + ", ".join(link(u) for u in used_in))
    if links:
        parts.append("<br />\n".join(links) if len(links) > 1 else links[0])
    if "properties" in definition:
        parts.append(fields_table(definition))
    elif "anyOf" in definition:
        parts.append("One of: " + ", ".join(type_of(option) for option in definition["anyOf"]) + ".")
    else:
        line = f"Type: {type_of(definition)}."
        extra = rules(definition)
        if extra:
            line += f" Rules: {extra}."
        parts.append(line)
    for title, path in EXAMPLES.get(name, []):
        value = json.loads((ROOT / "schema" / "draft" / path).read_text(encoding="utf-8"))
        parts.append(f"**Example: {title}.**\n\n```json {path.rsplit('/', 1)[1]}\n{to_json(value)}\n```")
    return "\n\n".join(parts)


def all_refs(node) -> set[str]:
    """Every type a schema node names, however deep."""
    found: set[str] = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str) and value.startswith("#/$defs/"):
                found.add(value.rsplit("/", 1)[1])
            else:
                found |= all_refs(value)
    elif isinstance(node, list):
        for value in node:
            found |= all_refs(value)
    return found


def slug(heading: str) -> str:
    """A heading's anchor as the docs site makes it: lowercase, words joined by hyphens."""
    text = re.sub(r"[`*_]", "", heading).lower()
    text = re.sub(r"[^a-z0-9 -]", "", text)
    return re.sub(r"\s+", "-", text.strip())


PAGE_LABELS = {"basic": "Base protocol"}


def about_link(target: str, errors: list[str]) -> str:
    """A link to the page, and section, that gives a type's rules, named by their titles."""
    path, _, anchor = target.partition("#")
    relative = path.removeprefix("/specification/draft/")
    file = PAGES / f"{relative}.mdx"
    if not file.exists():
        file = PAGES / relative / "index.mdx"
    if not file.exists():
        errors.append(f"no page {path}")
        return f"[{path}]({target})"
    content = file.read_text(encoding="utf-8")
    title = PAGE_LABELS.get(relative) or re.search(r'^title: "([^"]+)"', content, re.M)[1]
    if not anchor:
        return f"[{title}]({target})"
    headings = {slug(h): h for h in re.findall(r"^#{2,4} (.+)$", content, re.M)}
    if anchor not in headings:
        errors.append(f"no section #{anchor} on {path}")
        return f"[{title}]({target})"
    return f"[{title}: {re.sub(r'[`*]', '', headings[anchor])}]({target})"


def refs(definition: dict) -> list[str]:
    return [option["$ref"].rsplit("/", 1)[1] for option in definition.get("anyOf", []) if "$ref" in option]


def render(schema: dict) -> str:
    definitions = schema["$defs"]
    listed = [name for _, _, types in AREAS for name, _ in types]
    missing = sorted(set(definitions) - set(listed))
    unknown = sorted(set(listed) - set(definitions))
    twice = sorted({n for n in listed if listed.count(n) > 1})
    if missing or unknown or twice:
        raise SystemExit("render_schema_reference.py AREAS: "
                         + "; ".join(f"{label}: {', '.join(names)}" for label, names in
                                     (("not in any area", missing), ("not in the schema", unknown),
                                      ("in two areas", twice)) if names))
    used_by: dict[str, list[str]] = {name: [] for name in definitions}
    for name in listed:
        if name == "Message":
            continue
        for other in sorted(all_refs(definitions[name]), key=listed.index):
            if other != name and name not in used_by[other]:
                used_by[other].append(name)
    errors: list[str] = []
    body = [HEADER]
    body.append("| Area | What it holds |\n| --- | --- |\n" + "\n".join(
        f"| [{heading}](#{slug(heading)}) | {intro} |" for heading, intro, _ in AREAS))
    for heading, intro, types in AREAS:
        body.append(f"## {heading}")
        body.append(intro)
        for name, target in types:
            node = definitions[name]
            if name == "Message":
                # Each message kind, with a union such as SolveResult in place of its variants.
                unions = {u: refs(d) for u, d in definitions.items() if u != "Message" and refs(d)}
                kinds: list[str] = []
                for variant in refs(node):
                    owner = next((u for u, members in unions.items() if variant in members), variant)
                    if owner not in kinds:
                        kinds.append(owner)
                node = {**node, "anyOf": [{"$ref": f"#/$defs/{k}"} for k in kinds]}
            body.append(section(name, node, about_link(target, errors), sorted(used_by[name], key=listed.index)))
    if errors:
        raise SystemExit("render_schema_reference.py AREAS: " + "; ".join(errors))
    return "\n\n".join(body) + "\n"


def main() -> int:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    outputs = [(PAGE, render(schema)), *pages_with_fields(schema["$defs"])]
    if "--check" in sys.argv[1:]:
        stale = [str(path.relative_to(ROOT)) for path, text in outputs
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        if stale:
            print("out of date: " + ", ".join(stale) + " (run npm run generate:schema)")
            return 1
        return 0
    for path, text in outputs:
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
