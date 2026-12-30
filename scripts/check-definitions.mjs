// The definition check: every problem definition package under problems/{id}/{version}/
// against the Core schema, its digests, its own schemas and its reference evaluator.
//
//   node scripts/check-definitions.mjs                 every package in problems/
//   node scripts/check-definitions.mjs <package-dir>   one package, anywhere
//
// A package passes when:
// - definition.json is a valid ProblemDefinition, and its id and version match the folder;
// - it is built from a lock, or it is a version published whole before the first release: its id, version and digest (the
//   SHA-256 of definition.json) are listed in problems/published-whole.json. Checking every package, each
//   listed version is one of them, written whole, with that digest (problem-definitions.mdx, "Versions
//   published whole");
// - for a definition assembled from a lock: lock.json is beside it, names the same definition, and its
//   RFC 8785 SHA-256 is the digest definition.json gives it (scripts/packages.py checks the assembly itself);
//   every metric, objective and constraint names in `definedBy` the base or part the lock pins that defines it,
//   an objective or a constraint its own part; a definition written whole has no `definedBy`;
// - the evaluator and every case match their sha256 digests, and every case file is listed;
// - every case is a valid ProblemDefinitionCaseFile, and its solution satisfies the solution schema;
// - every case's request is an applied selection: each selected objective's and constraint's parameters
//   hold every parameter its schema gives a default for;
// - a case whose input breaks the input schema, or whose parameters break their schema, is an input
//   case expecting INVALID_DATA or UNSUPPORTED_SELECTION exactly where the schemas reject it, a path
//   matching when one contains the other, except an unknown ID's, matched exactly, and the issues of
//   Selection's rules it breaks, which read no input (a repeated ID, a missing or misplaced rank or
//   resolution), matched exactly; the evaluator is not run on it;
// - every location `detail` satisfies its constraint's locationDetailSchema;
// - the evaluator, run as its command in the package folder, gives every other case its expected
//   response: equal, with numbers within the metric's, constraint's or combined objective form's
//   tolerance or the definition's, issues compared by code, path and rule, and locations in any order;
// - every issue code is Core's or one the definition adds, and every requiredBy and
//   requiredWhenSoft entry names something the definition defines;
// - every objective names a defined metric; a required field lists no selections; requiredWhenSoft
//   names constraints;
// - every input field's path reaches its schema through `properties` and array `items` alone, and its
//   `presence` is `required` exactly when its object's schema lists it in `required`;
// - every object of the input schema has the vendor data slot, and the evaluator gives every case
//   it accepts the same answer with vendor data added to the input (packages published from
//   protocol version 2026-12-11 on; earlier ones are listed in PUBLISHED_BEFORE_VENDOR_DATA);
// - a vendor data key a definition declares (`vendorData`, from a vendor part) is checked against its
//   schema only on a case that selects a part that reads it, as INVALID_DATA at the key; on a case
//   that selects none of them, a value its schema refuses is still accepted by the input schema;
// - a patch version of a version published whole changes nothing but descriptions and added cases:
//   against the previous patch of the same minor version, the same evaluator and definition.json equal
//   once versions, titles, descriptions and examples are set aside, and every earlier case kept
//   (basic/versioning.mdx). A definition assembled from a lock is not compared so: its Evaluator and its
//   cases name its own version and lock digest, so they change with every version, and its version is
//   judged on its lock, by scripts/bump_check.py (problem-definitions.mdx, "Changing a definition");
// - from 1.0, a minor version only adds: its evaluator gives every case of the previous minor
//   version the same answer for everything that version defines;
// - a case that states its input and selection admit no plan (`expected.infeasible`) is accepted (valid), a
//   plan it carries breaks a hard instance it selects, it gives a conflict set or a reason why not (one of
//   them), and every member of its conflict set is an instance its selection has hard; a definition written
//   whole has no base module to list its solutions, so it gives a reason (scripts/packages.py tries every
//   solution of a definition with a lock);
// - coverage: every metric computed, every objective measured, every rule broken, every constraint
//   violated, every added issue code reported and every optional input field left out, by at least
//   one case. An optional field counts as left out only on a case whose response shows what its
//   absence means: input the evaluator accepts, or a solution it judges; not an input case it
//   rejects, nor a MISSING_REQUIRED_DATA rejection. An absent parent leaves the field out too;
// - for a definition assembled from a lock, every selection a field's requiredBy or requiredWhenSoft
//   names is shown requiring it: a case selects that objective or constraint (soft, for
//   requiredWhenSoft), or has that open enum value at its field, and expects MISSING_REQUIRED_DATA
//   at the field. The declaration says which selections need the field; only a case shows that the
//   Evaluator refuses an input without it.
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

// Runs an evaluator command in its package folder with the request on stdin. Python on Windows is usually
// installed as `python` only (python.org's installer, virtual environments), and `python3` there is at most a
// Store stub, so a command naming `python3` that cannot be started falls back to `python`.
function runEvaluator(command, cwd, request) {
  const [cmd, ...args] = command;
  const options = { cwd, input: JSON.stringify(request), encoding: "utf8" };
  const run = spawnSync(cmd, args, options);
  if (cmd === "python3" && process.platform === "win32" && (run.error?.code === "ENOENT" || run.status === 9009))
    return spawnSync("python", args, options);
  return run;
}
const ajv = new Ajv2020({ strict: false, allErrors: true });
addFormats(ajv);
ajv.addSchema(JSON.parse(readFileSync(join(ROOT, "schema/draft/core.schema.json"), "utf8")), "core");

function packages() {
  const arg = process.argv[2];
  if (arg) return [resolve(arg)];
  // The published packages under problems/<id>/<version>/, and the example vendor packages the guides walk
  // through under examples/definitions/ (any depth: a vendor ID such as com.example/bin-packing is two folders).
  const found = [];
  const walk = (dir) => {
    if (!existsSync(dir)) return;
    if (existsSync(join(dir, "definition.json"))) { found.push(dir); return; }
    for (const name of readdirSync(dir)) if (statSync(join(dir, name)).isDirectory()) walk(join(dir, name));
  };
  walk(join(ROOT, "problems"));
  walk(join(ROOT, "examples", "definitions"));
  return found.sort();
}

function sha256(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex");
}

// RFC 8785 (JSON Canonicalization Scheme): members sorted by name in UTF-16 code units, no whitespace, strings
// and numbers as ECMAScript's JSON.stringify writes them.
function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`).join(",")}}`;
  return JSON.stringify(value);
}
const canonicalSha256 = (value) => createHash("sha256").update(canonical(value), "utf8").digest("hex");

// Equal, with numbers within tolerance; returns the first difference as text, or null.
function differs(expected, actual, tol, path = "") {
  if (typeof expected === "number" && typeof actual === "number") {
    const gap = Math.abs(expected - actual);
    const allowed = Math.max(tol.absolute, tol.relative * Math.max(Math.abs(expected), Math.abs(actual)));
    return gap <= allowed ? null : `${path || "/"}: expected ${expected}, got ${actual}`;
  }
  if (Array.isArray(expected)) {
    if (!Array.isArray(actual) || actual.length !== expected.length)
      return `${path || "/"}: expected ${expected.length} items, got ${Array.isArray(actual) ? actual.length : typeof actual}`;
    for (let i = 0; i < expected.length; i++) {
      const d = differs(expected[i], actual[i], tol, `${path}/${i}`);
      if (d) return d;
    }
    return null;
  }
  if (expected && typeof expected === "object") {
    if (!actual || typeof actual !== "object" || Array.isArray(actual)) return `${path || "/"}: expected an object`;
    const keys = new Set([...Object.keys(expected), ...Object.keys(actual)]);
    for (const k of keys) {
      if (!(k in actual)) return `${path}/${k}: missing`;
      if (!(k in expected)) return `${path}/${k}: not expected`;
      const d = differs(expected[k], actual[k], tol, `${path}/${k}`);
      if (d) return d;
    }
    return null;
  }
  return expected === actual ? null : `${path || "/"}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`;
}

// The response compared metric by metric, each with its own tolerance when it has one.
const CORE_ISSUE_CODES = new Set(["INVALID_DATA", "UNSUPPORTED_SELECTION", "UNKNOWN_REFERENCE", "MISSING_REQUIRED_DATA", "RULE_BROKEN", "DUPLICATE_ID"]);

// Issues are compared by code, path and rule; a message is for people and may be worded freely.
const issueKey = (i) => ({ code: i.code, path: i.path, rule: i.rule ?? null });
// Issues carry no order.
const sortIssues = (list) => list.map(issueKey).sort((x, y) => (JSON.stringify(x) < JSON.stringify(y) ? -1 : 1));
// Locations carry no order.
const sortedLocations = (e) => ({ ...e, locations: [...(e.locations || [])].sort((a, b) => JSON.stringify(a) < JSON.stringify(b) ? -1 : 1) });

function responseDiffers(expectedCase, actual, def, request) {
  // A case's statement that its input admits no plan is not part of the Evaluator's response.
  const { infeasible, ...expected } = expectedCase;
  const base = def.tolerance;
  const metricTol = Object.fromEntries((def.metrics || []).filter((m) => m.tolerance).map((m) => [m.id, m.tolerance]));
  const constraintTol = Object.fromEntries((def.constraints || []).filter((k) => k.tolerance).map((k) => [k.id, k.tolerance]));
  const idOf = Object.fromEntries(request.constraints.map((a) => [a.instanceId, a.id]));
  const { metrics: em = [], constraints: ec = [], issues: ei = [], ...erest } = expected;
  const { metrics: am = [], constraints: ac = [], issues: ai = [], ...arest } = actual;
  // A ranked combined objective is a list, and `lexicographic` may have a tolerance of its own.
  const ranked = Array.isArray(erest.combinedObjective);
  const form = (ranked && def.combinedObjectiveForms?.find((f) => f.form === "lexicographic")) || def.combinedObjective;
  const d = differs(erest, arest, form.tolerance || base) || differs(sortIssues(ei), sortIssues(ai), base, "/issues");
  if (d) return d;
  if (em.length !== am.length) return `/metrics: expected ${em.length}, got ${am.length}`;
  for (let i = 0; i < em.length; i++) {
    const m = differs(em[i], am[i], metricTol[em[i].id] || base, `/metrics/${i}`);
    if (m) return m;
  }
  if (ec.length !== ac.length) return `/constraints: expected ${ec.length}, got ${ac.length}`;
  for (let i = 0; i < ec.length; i++) {
    const c = differs(sortedLocations(ec[i]), sortedLocations(ac[i]), constraintTol[idOf[ec[i].instanceId]] || base, `/constraints/${i}`);
    if (c) return c;
  }
  return null;
}

// Whether a JSON Pointer with `-` for "every item" is absent somewhere in a value: true when some
// object on the way lacks the last step.
function leftOut(value, path) {
  const steps = path.split("/").slice(1);
  const walk = (v, i) => {
    if (i === steps.length) return false;
    const step = steps[i];
    if (step === "-") return Array.isArray(v) && v.some((item) => walk(item, i + 1));
    if (v === null || typeof v !== "object") return false;
    if (!(step in v)) return true; // the field, or an object on its way, is absent
    return walk(v[step], i + 1);
  };
  return walk(value, 0);
}

// Whether an issue's path is at an input field's place: `/input` and the field's path, each `-` an array index.
function atField(issuePath, fieldPath) {
  const got = issuePath.split("/").slice(1);
  const want = ["input", ...fieldPath.split("/").slice(1)];
  return got.length === want.length && want.every((step, i) => step === got[i] || (step === "-" && /^[0-9]+$/.test(got[i])));
}

// The values at a JSON Pointer with `-` for "every item".
function valuesAt(value, path) {
  const out = [];
  const walk = (v, steps) => {
    if (!steps.length) { out.push(v); return; }
    const [step, ...rest] = steps;
    if (step === "-") { if (Array.isArray(v)) for (const item of v) walk(item, rest); return; }
    if (v !== null && typeof v === "object" && step in v) walk(v[step], rest);
  };
  walk(value, path.split("/").slice(1));
  return out;
}

// What the input schema says of an input field's presence: "required" when the object schema that holds it lists
// it in `required`, "optional" when it does not, or null when the path does not reach the field's schema through
// `properties` and array `items` alone (`-` stands for every item).
function schemaPresence(schema, path) {
  const steps = path.split("/").slice(1);
  let node = schema;
  for (const [i, step] of steps.entries()) {
    if (!node || typeof node !== "object") return null;
    if (step === "-") { node = node.items; continue; }
    const props = node.properties;
    if (!props || typeof props !== "object" || !(step in props)) return null;
    if (i === steps.length - 1) return (node.required || []).includes(step) ? "required" : "optional";
    node = props[step];
  }
  return null;
}

// The issues of Selection's rules, which read no input (basic/selection.mdx, "Selected objectives and
// constraints"), as the assembled Evaluator checks them: item by item, objectives first, an item whose ID the
// definition does not have skipped; a repeated objective or instance ID is DUPLICATE_ID at the second item; in
// a ranked selection, an objective without its rank or resolution, or a soft instance without its rank, is
// UNSUPPORTED_SELECTION at the item; without ranks, a resolution is UNSUPPORTED_SELECTION at the field.
function selectionRuleIssues(request, def) {
  const found = [];
  const objectives = request.objectives || [];
  const constraints = request.constraints || [];
  const ranked = objectives.some((o) => "rank" in o) || constraints.some((k) => k.hardness === "soft" && "rank" in k);
  const known = (defs, id) => defs.some((d) => d.id === id);
  const seenObjectives = new Set();
  for (const [i, o] of objectives.entries()) {
    if (!known(def.objectives, o.id)) continue;
    if (seenObjectives.has(o.id)) { found.push({ code: "DUPLICATE_ID", path: `/objectives/${i}` }); continue; }
    seenObjectives.add(o.id);
    if (ranked && (!("rank" in o) || !("resolution" in o))) found.push({ code: "UNSUPPORTED_SELECTION", path: `/objectives/${i}` });
    if (!ranked && "resolution" in o) found.push({ code: "UNSUPPORTED_SELECTION", path: `/objectives/${i}/resolution` });
  }
  const seenInstances = new Set();
  for (const [i, k] of constraints.entries()) {
    if (!known(def.constraints, k.id)) continue;
    const instanceId = k.instanceId || k.id;
    if (seenInstances.has(instanceId)) { found.push({ code: "DUPLICATE_ID", path: `/constraints/${i}` }); continue; }
    seenInstances.add(instanceId);
    if (ranked && k.hardness === "soft" && !("rank" in k)) found.push({ code: "UNSUPPORTED_SELECTION", path: `/constraints/${i}` });
  }
  return found;
}

// Packages published before vendor data slots and checked patches (2026-12-11): kept as published.
// The versions published whole, as one package without a lock, before the first release: every other version is built from a lock
// (problem-definitions.mdx, "Versions published whole").
const PUBLISHED_WHOLE = JSON.parse(readFileSync(join(ROOT, "problems/published-whole.json"), "utf8")).versions;
const publishedWhole = (id, version, sha) =>
  PUBLISHED_WHOLE.some((v) => v.id === id && v.version === version && v.digest.sha256 === sha);

const PUBLISHED_BEFORE_VENDOR_DATA = new Set([
  "inventory.replenishment@0.1.0", "inventory.replenishment@0.1.1",
  "routing.vehicles@0.1.0", "routing.vehicles@0.1.1",
  "scheduling.shifts@0.1.0", "scheduling.shifts@0.1.1",
]);
const VENDOR_DATA_REF = "https://optimizationcontextprotocol.io/schemas/draft/core.json#/$defs/VendorData";
const VENDOR_KEY = "org.example.check/noise";

const isObjectSchema = (node) =>
  node && typeof node === "object" && !Array.isArray(node) && node.properties && typeof node.properties === "object" &&
  (node.type === undefined || node.type === "object" || (Array.isArray(node.type) && node.type.includes("object")));

// Every object schema of the input that declares properties, by its path in the schema, without the slot.
function missingSlots(schema) {
  const missing = [];
  const walk = (node, path) => {
    if (Array.isArray(node)) { node.forEach((v, i) => walk(v, `${path}/${i}`)); return; }
    if (!node || typeof node !== "object") return;
    // A slot itself, with the keys a vendor part declares under it, is not an object of the input.
    if (node.$ref === VENDOR_DATA_REF) return;
    if (isObjectSchema(node) && node.properties.vendorData?.$ref !== VENDOR_DATA_REF) missing.push(path || "/");
    for (const [k, v] of Object.entries(node)) {
      if (k === "properties" && v && typeof v === "object") for (const [f, s] of Object.entries(v)) walk(s, `${path}/properties/${f}`);
      else walk(v, `${path}/${k}`);
    }
  };
  walk(schema, "");
  return missing;
}

// The input with vendor data on every object the input schema still accepts it on.
// [path, object] for each object of the input a vendor data declaration's `at` names (`-`: every item).
function objectsAt(value, at, here = "/input") {
  const steps = at ? at.split("/").slice(1) : [];
  const found = [];
  const walk = (node, rest, path) => {
    if (!rest.length) { if (node && typeof node === "object" && !Array.isArray(node)) found.push([path, node]); return; }
    const [step, ...tail] = rest;
    if (step === "-") { if (Array.isArray(node)) node.forEach((item, i) => walk(item, tail, `${path}/${i}`)); }
    else if (node && typeof node === "object" && step in node) walk(node[step], tail, `${path}/${step}`);
  };
  walk(value, steps, here);
  return found;
}
const pointerToken = (text) => text.replaceAll("~", "~0").replaceAll("/", "~1");

function withVendorData(value, accepts) {
  const copy = structuredClone(value);
  const objects = [];
  const walk = (v) => {
    if (Array.isArray(v)) v.forEach(walk);
    else if (v && typeof v === "object") { objects.push(v); Object.values(v).forEach(walk); }
  };
  walk(copy);
  for (const o of objects) {
    if ("vendorData" in o) continue;
    o.vendorData = { [VENDOR_KEY]: { seed: Math.random(), items: [1, "two", null] } };
    if (!accepts(copy)) delete o.vendorData;
  }
  return copy;
}

const versionParts = (v) => v.split("-")[0].split(".").map(Number);
const siblings = (dir) =>
  readdirSync(dirname(dir)).map((v) => join(dirname(dir), v)).filter((d) => existsSync(join(d, "definition.json")));

// definition.json with what a patch may change set aside.
function patchShape(def) {
  const strip = (node, underProperties) => {
    if (Array.isArray(node)) return node.map((v) => strip(v, false));
    if (!node || typeof node !== "object") return node;
    const out = {};
    for (const [k, v] of Object.entries(node)) {
      if (!underProperties && ["const", "enum", "default"].includes(k)) {
        out[k] = v;
        continue;
      }
      if (!underProperties && (k === "examples" || k === "$comment" ||
        ((k === "description" || k === "title") && typeof v === "string"))) continue;
      out[k] = strip(v, ["properties", "$defs", "patternProperties", "dependentSchemas", "definitions"].includes(k) && !underProperties);
    }
    return out;
  };
  const { version, cases, ...rest } = def;
  return strip(rest, false);
}

function comparePatch(olderDir, newerDir) {
  const errors = [];
  const older = JSON.parse(readFileSync(join(olderDir, "definition.json"), "utf8"));
  const newer = JSON.parse(readFileSync(join(newerDir, "definition.json"), "utf8"));
  const label = `${newer.id} ${newer.version} as a patch of ${older.version}`;
  if (JSON.stringify(older.evaluator) !== JSON.stringify(newer.evaluator)) errors.push(`${label}: the evaluator changed`);
  const d = differs(patchShape(older), patchShape(newer), { absolute: 0, relative: 0 });
  if (d) errors.push(`${label}: definition.json changes more than descriptions, at ${d}`);
  const kept = new Set(newer.cases.map((c) => `${c.path} ${c.digest.sha256}`));
  for (const c of older.cases) if (!kept.has(`${c.path} ${c.digest.sha256}`)) errors.push(`${label}: case ${c.path} was changed or removed`);
  return errors;
}

// From 1.0: the newer minor's evaluator gives every case of the older minor its expected answer,
// for everything the older definition defines.
function compareMinor(olderDir, newerDir) {
  const errors = [];
  const older = JSON.parse(readFileSync(join(olderDir, "definition.json"), "utf8"));
  const newer = JSON.parse(readFileSync(join(newerDir, "definition.json"), "utf8"));
  const label = `${newer.id} ${newer.version} as an addition to ${older.version}`;
  const known = new Set(older.metrics.map((m) => m.id));
  for (const entry of older.cases) {
    const c = JSON.parse(readFileSync(join(olderDir, entry.path), "utf8"));
    if (c.layer === "problem_definition_input" && c.expected.valid === false &&
        !(c.expected.issues || []).some((i) => i.code !== "INVALID_DATA" && i.code !== "UNSUPPORTED_SELECTION")) continue;
    const run = runEvaluator(newer.evaluator.command, newerDir, c.request);
    let answer;
    try { answer = JSON.parse(run.stdout); } catch { errors.push(`${label}: ${entry.path}: the evaluator did not answer`); continue; }
    answer = { ...answer, metrics: (answer.metrics || []).filter((m) => known.has(m.id)) };
    const d = responseDiffers(c.expected, answer, older, c.request);
    if (d) errors.push(`${label}: ${entry.path} is answered differently, at ${d}`);
  }
  return errors;
}

function checkVersions(dirs) {
  const errors = [];
  const byMinor = new Map();
  for (const dir of dirs) {
    const def = JSON.parse(readFileSync(join(dir, "definition.json"), "utf8"));
    if (PUBLISHED_BEFORE_VENDOR_DATA.has(`${def.id}@${def.version}`)) continue;
    const [major, minor, patch] = versionParts(def.version);
    const others = siblings(dir).map((d) => ({ d, v: versionParts(JSON.parse(readFileSync(join(d, "definition.json"), "utf8")).version) }));
    const prevPatch = others.filter(({ v }) => v[0] === major && v[1] === minor && v[2] < patch).sort((a, b) => b.v[2] - a.v[2])[0];
    // A definition assembled from a lock gets its patch judged on its lock and pins (scripts/bump_check.py).
    if (patch > 0 && prevPatch && !def.lock) errors.push(...comparePatch(prevPatch.d, dir));
    if (major >= 1 && minor > 0) {
      const prevMinor = others.filter(({ v }) => v[0] === major && v[1] < minor)
        .sort((a, b) => b.v[1] - a.v[1] || b.v[2] - a.v[2])[0];
      if (prevMinor) errors.push(...compareMinor(prevMinor.d, dir));
    }
  }
  return errors;
}

function checkPackage(dir) {
  const errors = [];
  const stats = { cases: 0, byLayer: {}, evaluatorRuns: 0, schemaOnly: 0 };
  errors.stats = stats;
  const fail = (text) => errors.push(text);
  const valid = (type, value, label) => {
    if (ajv.validate({ $ref: `core#/$defs/${type}` }, value)) return true;
    fail(`${label} is not a valid ${type}: ${ajv.errorsText(ajv.errors.slice(0, 3))}`);
    return false;
  };
  const read = (f) => JSON.parse(readFileSync(join(dir, f), "utf8"));
  const def = read("definition.json");
  if (!valid("ProblemDefinition", def, "definition.json")) return errors;
  if (!process.argv[2] && !dir.split(sep).join("/").endsWith(`/${def.id}/${def.version}`))
    fail(`folder ${relative(ROOT, dir)} does not match ${def.id}/${def.version}`);

  // A definition assembled from a lock: the lock is beside it, its RFC 8785 SHA-256 is the definition's digest,
  // and it names the same definition. scripts/packages.py checks that the package is what the lock assembles to.
  if (def.lock) {
    const lockPath = join(dir, def.lock.path);
    if (!existsSync(lockPath)) fail(`${def.lock.path}: named by definition.json but missing`);
    else {
      const lock = JSON.parse(readFileSync(lockPath, "utf8"));
      if (canonicalSha256(lock) !== def.lock.digest.sha256) fail(`${def.lock.path}: its RFC 8785 SHA-256 is not definition.json's lock digest`);
      if (lock.id !== def.id || lock.version !== def.version) fail(`${def.lock.path}: names ${lock.id} ${lock.version}, not ${def.id} ${def.version}`);
      // Who defines each metric, objective and constraint: a base or part the lock pins, at its pinned version.
      const pinned = new Set([`base ${lock.base.id} ${lock.base.version}`,
        ...lock.objectives.map((p) => `objective ${p.id} ${p.version}`), ...lock.constraints.map((p) => `constraint ${p.id} ${p.version}`)]);
      const named = (d) => d.definedBy && `${d.definedBy.kind} ${d.definedBy.id} ${d.definedBy.version}`;
      for (const m of def.metrics)
        if (!pinned.has(named(m))) fail(`metric ${m.id}: definedBy ${named(m) || "is missing"}, not a base or part the lock pins`);
      for (const [kind, list] of [["objective", def.objectives], ["constraint", def.constraints]])
        for (const d of list)
          if (!d.definedBy || d.definedBy.kind !== kind || d.definedBy.id !== d.id || !pinned.has(named(d)))
            fail(`${kind} ${d.id}: definedBy ${named(d) || "is missing"}, not its own ${kind} part as the lock pins it`);
    }
  } else {
    // Written whole: only a version published that way before the first release, as the list names it.
    if (!publishedWhole(def.id, def.version, sha256(join(dir, "definition.json"))))
      fail(`written whole, without a lock, and not a version published whole before the first release (problems/published-whole.json): build it from a base and parts pinned by a lock`);
    for (const d of [...def.metrics, ...def.objectives, ...def.constraints])
      if (d.definedBy) fail(`${d.id}: definedBy names a base or part, but the definition is written whole, without a lock`);
  }

  if (sha256(join(dir, def.evaluator.path)) !== def.evaluator.digest.sha256) fail(`${def.evaluator.path}: digest does not match`);
  const listed = new Set(def.cases.map((c) => c.path));
  for (const c of def.cases)
    if (!existsSync(join(dir, c.path))) fail(`${c.path}: listed but missing`);
    else if (sha256(join(dir, c.path)) !== c.digest.sha256) fail(`${c.path}: digest does not match`);
  for (const f of readdirSync(join(dir, "cases")).filter((f) => f.endsWith(".json")))
    if (!listed.has(`cases/${f}`)) fail(`cases/${f}: not listed in definition.json`);

  const input = ajv.compile(def.inputSchema);
  const slotted = !PUBLISHED_BEFORE_VENDOR_DATA.has(`${def.id}@${def.version}`);
  const keySchemas = new Map((def.vendorData || []).map((vd) => [vd, ajv.compile(vd.schema)]));
  const declaredIds = new Set([...def.objectives.map((o) => o.id), ...def.constraints.map((k) => k.id)]);
  for (const vd of def.vendorData || [])
    for (const id of vd.readBy) if (!declaredIds.has(id)) fail(`vendorData ${vd.key}: read by ${id}, which the definition does not define`);
  if (slotted)
    for (const where of missingSlots(def.inputSchema))
      fail(`inputSchema${where === "/" ? "" : where}: an object without the vendor data slot (vendorData, $ref ${VENDOR_DATA_REF})`);
  const solution = ajv.compile(def.solutionSchema);
  const paramCache = new Map();
  const params = (d) => {
    if (!paramCache.has(d)) paramCache.set(d, ajv.compile(typeof d.parametersSchema === "boolean" ? (d.parametersSchema ? {} : { not: {} }) : d.parametersSchema));
    return paramCache.get(d);
  };
  const details = Object.fromEntries(
    (def.constraints || []).filter((k) => k.locationDetailSchema).map((k) => [k.id, ajv.compile(k.locationDetailSchema)]),
  );

  const added = new Set((def.issueCodes || []).map((i) => i.code));
  const enumValues = (def.openEnums || []).flatMap((e) => (e.knownValues || []).map((v) => ({ field: e.field, value: v.value })));
  const selectable = new Set([...def.objectives.map((o) => o.id), ...def.constraints.map((k) => k.id), ...enumValues.map((v) => v.value)]);
  // Each selection that requires a field, as `{field} for {id}`, `soft` added for requiredWhenSoft.
  const requirements = def.inputFields.flatMap((f) => [
    ...(f.requiredBy || []).map((id) => ({ field: f.path, id, soft: false })),
    ...(f.requiredWhenSoft || []).map((id) => ({ field: f.path, id, soft: true })),
  ]);
  const requirementName = (r) => `${r.field} for ${r.id}${r.soft ? " soft" : ""}`;
  const requires = (r, request) =>
    (request.objectives || []).some((o) => !r.soft && o.id === r.id) ||
    (request.constraints || []).some((k) => k.id === r.id && (!r.soft || k.hardness === "soft")) ||
    (!r.soft && enumValues.some((v) => v.value === r.id && valuesAt(request.input, v.field).includes(r.id)));
  for (const f of def.inputFields) {
    for (const id of [...(f.requiredBy || []), ...(f.requiredWhenSoft || [])])
      if (!selectable.has(id)) fail(`inputFields ${f.path}: requiredBy names ${id}, which the definition does not define`);
    if (f.presence === "optional" && !f.whenAbsent) fail(`inputFields ${f.path}: optional, but whenAbsent is null`);
    if (f.presence === "required" && (f.requiredBy.length || f.requiredWhenSoft.length)) fail(`inputFields ${f.path}: required always, yet lists selections that require it`);
    // `presence` says whether every input has the field; the input schema decides whether an input may leave it out.
    const bySchema = schemaPresence(def.inputSchema, f.path);
    if (bySchema === null) fail(`inputFields ${f.path}: the path does not reach a field of the input schema through properties and items`);
    else if (bySchema !== f.presence) fail(`inputFields ${f.path}: declared ${f.presence}, but the input schema ${bySchema === "required" ? "lists it in its object's required" : "lets an input leave it out"}`);
    for (const id of f.requiredWhenSoft || [])
      if (!def.constraints.some((k) => k.id === id)) fail(`inputFields ${f.path}: requiredWhenSoft names ${id}, which is not a constraint`);
  }
  const metricIds = new Set(def.metrics.map((m) => m.id));
  for (const o of def.objectives) if (!metricIds.has(o.metric)) fail(`objective ${o.id}: optimizes ${o.metric}, which the definition does not define`);
  const seen = { rules: new Set(), constraints: new Set(), codes: new Set(), leftOut: new Set(), metrics: new Set(), objectives: new Set(), required: new Set() };

  for (const entry of def.cases) {
    if (!existsSync(join(dir, entry.path))) continue;
    const c = read(entry.path);
    if (!valid("ProblemDefinitionCaseFile", c, entry.path)) continue;
    if (c.layer !== entry.layer) fail(`${entry.path}: layer ${c.layer} differs from definition.json's ${entry.layer}`);
    stats.cases++;
    stats.byLayer[c.layer] = (stats.byLayer[c.layer] || 0) + 1;
    for (const i of c.expected.issues || []) {
      seen.codes.add(i.code);
      if (i.rule) seen.rules.add(i.rule);
      if (!CORE_ISSUE_CODES.has(i.code) && !added.has(i.code)) fail(`${entry.path}: issue code ${i.code} is neither Core's nor in the definition's issueCodes`);
    }
    // The Evaluator reads an applied selection: nothing left to a default (core.ts, AppliedObjective and
    // AppliedConstraint), so every parameter its schema gives a default for is written out.
    for (const [kind, defs] of [["objectives", def.objectives], ["constraints", def.constraints]])
      for (const [i, sel] of (c.request[kind] || []).entries()) {
        const d = defs.find((x) => x.id === sel.id);
        const props = d && d.parametersSchema && typeof d.parametersSchema === "object" ? d.parametersSchema.properties || {} : {};
        const sent = sel.parameters && typeof sel.parameters === "object" ? sel.parameters : {};
        for (const [name, s] of Object.entries(props))
          if (s && typeof s === "object" && "default" in s && !(name in sent))
            fail(`${entry.path}: /${kind}/${i}/parameters leaves out ${name}, which its schema gives a default for: a case's request is an applied selection`);
      }
    // Schema checks come before the evaluator: the input against the input schema (INVALID_DATA),
    // each objective and constraint ID against the definition's, and each parameters object against
    // its schema (UNSUPPORTED_SELECTION).
    // A missing property is placed at the property itself.
    const rejected = new Set();
    const reject = (code, prefix, errors) => {
      for (const e of errors)
        rejected.add(`${code} ${prefix}${e.instancePath}${e.keyword === "required" ? `/${e.params.missingProperty}` : ""}`);
    };
    if (!input(c.request.input)) reject("INVALID_DATA", "/input", input.errors);
    // A declared vendor data key is checked against its schema only when a part that reads it is selected.
    const chosen = new Set([...(c.request.objectives || []), ...(c.request.constraints || [])].map((x) => x.id));
    for (const vd of def.vendorData || []) {
      if (!vd.readBy.some((id) => chosen.has(id))) continue;
      const v = keySchemas.get(vd);
      for (const [path, o] of objectsAt(c.request.input, vd.at))
        if (o.vendorData && vd.key in o.vendorData && !v(o.vendorData[vd.key]))
          reject("INVALID_DATA", `${path}/vendorData/${pointerToken(vd.key)}`, v.errors);
    }
    for (const [kind, defs] of [["objectives", def.objectives], ["constraints", def.constraints]])
      for (const [i, sel] of (c.request[kind] || []).entries()) {
        const d = defs.find((x) => x.id === sel.id);
        if (!d) { rejected.add(`UNSUPPORTED_SELECTION /${kind}/${i}/id`); continue; }
        const v = params(d);
        if (!v(sel.parameters ?? {})) reject("UNSUPPORTED_SELECTION", `/${kind}/${i}/parameters`, v.errors);
      }
    if (rejected.size) {
      const issues = c.expected.issues || [];
      // With a schema broken, none of the definition's own checks run, but Selection's rules, which read no
      // input, still do (server/validate.mdx, "Rules"): a repeated objective or instance ID, and a missing or
      // misplaced rank or resolution, each at the one path Selection's table gives, matched exactly.
      const selectionRules = selectionRuleIssues(c.request, def);
      if (c.layer !== "problem_definition_input" || c.expected.valid !== false || !issues.length)
        fail(`${entry.path}: the request breaks a schema: ${[...rejected].join(", ")}`);
      else {
        // Validators place a schema error at the item or inside it differently, so for a schema error a
        // path matches when one contains the other. An unknown ID is not a schema error: it has one path,
        // /objectives/{i}/id or /constraints/{i}/id, matched exactly (conformance.mdx, "How results are
        // compared"). Every expected issue must match a rejection and back.
        const rej = [...rejected].map((r) => { const [code, path] = r.split(" "); return { code, path }; })
          .concat(selectionRules.map((r) => ({ ...r, exact: true })));
        const unknownId = (path) => /^\/(objectives|constraints)\/[0-9]+\/id$/.test(path);
        const related = (a, b) => a === b || (!unknownId(a) && !unknownId(b) && (a.startsWith(b + "/") || b.startsWith(a + "/")));
        const match = (i, r) => i.code === r.code && (r.exact ? i.path === r.path : related(i.path, r.path)) && !i.rule;
        for (const i of issues)
          if (!rej.some((r) => match(i, r))) fail(`${entry.path}: expects ${i.code} at ${i.path}${i.rule ? ` for rule ${i.rule}` : ""}, but the schemas reject ${[...rejected].join(", ")}`);
        for (const r of rej)
          if (!issues.some((i) => match(i, r))) fail(`${entry.path}: ${r.exact ? "Selection's rules" : "the schemas"} also give ${r.code} ${r.path}, which the case does not expect`);
      }
      stats.schemaOnly++;
      continue;
    }
    // Absence is pinned only where the evaluator gives the input a meaning: input it accepts, or a
    // solution it judges. A rejection of the input, such as MISSING_REQUIRED_DATA, says nothing about
    // what absence means.
    const judged = c.expected.valid !== false ||
      (c.request.solution && (c.expected.issues || []).some((i) => i.code !== "MISSING_REQUIRED_DATA"));
    if (judged)
      for (const f of def.inputFields) if (f.presence === "optional" && leftOut(c.request.input, f.path)) seen.leftOut.add(f.path);
    for (const m of c.expected.metrics || []) seen.metrics.add(m.id);
    for (const i of c.expected.issues || [])
      if (i.code === "MISSING_REQUIRED_DATA")
        for (const r of requirements) if (atField(i.path, r.field) && requires(r, c.request)) seen.required.add(requirementName(r));
    // An objective is measured only on a case with a plan that the evaluator scores.
    if (c.request.solution && c.expected.valid !== false && c.expected.combinedObjective != null)
      for (const o of c.request.objectives || []) seen.objectives.add(o.id);
    if (c.request.solution && !solution(c.request.solution))
      fail(`${entry.path}: solution breaks the solution schema: ${ajv.errorsText(solution.errors.slice(0, 2))}`);
    const idOf = Object.fromEntries(c.request.constraints.map((a) => [a.instanceId, a.id]));
    for (const e of c.expected.constraints || []) if (e.violation > 0) seen.constraints.add(idOf[e.instanceId]);
    for (const e of c.expected.constraints || [])
      for (const [i, loc] of (e.locations || []).entries()) {
        if (loc.detail === undefined) continue;
        const v = details[idOf[e.instanceId]];
        if (!v) fail(`${entry.path}: ${e.instanceId} location ${i} has a detail, but its constraint has no locationDetailSchema`);
        else if (!v(loc.detail)) fail(`${entry.path}: ${e.instanceId} location ${i} detail: ${ajv.errorsText(v.errors)}`);
      }
    // A case that states its input and selection admit no plan.
    const claim = c.expected.infeasible;
    if (claim) {
      const hard = new Map((c.request.constraints || []).filter((k) => k.hardness === "hard").map((k) => [k.instanceId || k.id, k]));
      const within = Object.fromEntries(def.constraints.map((k) => [k.id, k.satisfiedWithin]));
      if (c.expected.valid !== true) fail(`${entry.path}: states that no plan exists, so its request must be accepted (valid)`);
      else if (c.request.solution && (c.expected.constraints || []).filter((e) => hard.has(e.instanceId))
        .every((e) => e.violation !== null && e.violation <= within[hard.get(e.instanceId).id]))
        fail(`${entry.path}: its own plan keeps every hard instance, so a plan exists`);
      if ((claim.conflictSet === null) === (claim.reason === null)) fail(`${entry.path}: gives a conflict set or a reason why not, one of them`);
      else if (claim.conflictSet) {
        for (const m of claim.conflictSet.instances)
          if (!hard.has(m)) fail(`${entry.path}: conflict set member ${m} is not a hard instance of its selection`);
        if (!def.lock) fail(`${entry.path}: a definition written whole has no base module to list its solutions, so the check cannot try them; give a reason instead of a conflict set`);
      }
    }
    const run = runEvaluator(def.evaluator.command, dir, c.request);
    stats.evaluatorRuns++;
    if (run.status !== 0) { fail(`${entry.path}: the evaluator failed: ${run.stderr.trim().split("\n").pop()}`); continue; }
    let answer;
    try { answer = JSON.parse(run.stdout); } catch { fail(`${entry.path}: the evaluator did not write JSON`); continue; }
    if (!valid("EvaluatorResponse", answer, `${entry.path}: the evaluator's response`)) continue;
    const d = responseDiffers(c.expected, answer, def, c.request);
    if (d) fail(`${entry.path}: the evaluator differs at ${d}`);
    if (slotted) {
      // The reference Evaluator ignores vendor data: the same request with vendor data gets the same answer.
      const request = { ...c.request, input: withVendorData(c.request.input, (v) => input(v)) };
      const again = runEvaluator(def.evaluator.command, dir, request);
      let second;
      try { second = JSON.parse(again.stdout); } catch { fail(`${entry.path}: with vendor data, the evaluator did not write JSON`); continue; }
      const v = differs(answer, second, { absolute: 0, relative: 0 });
      if (v) fail(`${entry.path}: vendor data changed the evaluator's answer, at ${v}`);
    }
    // A declared key whose readers are not selected is opaque: a value its schema refuses is still accepted.
    for (const vd of def.vendorData || []) {
      if (vd.readBy.some((id) => chosen.has(id))) continue;
      const copy = structuredClone(c.request.input);
      const places = objectsAt(copy, vd.at);
      for (const [, o] of places) o.vendorData = { ...(o.vendorData || {}), [vd.key]: { notWhatTheSchemaSays: true } };
      if (places.length && !input(copy)) fail(`${entry.path}: the input schema refuses ${vd.key} though no part that reads it is selected`);
      stats.vendorKeysUnselected = (stats.vendorKeysUnselected || 0) + 1;
    }
  }

  stats.coverage = [];
  const missing = (what, label, all, got) => {
    const m = all.filter((x) => !got.has(x));
    stats.coverage.push(`${label} ${all.length - m.length}/${all.length}`);
    if (m.length) fail(`no case ${what}: ${m.join(", ")}`);
  };
  missing("breaks rule", "rules broken", (def.rules || []).map((r) => r.id), seen.rules);
  missing("violates constraint", "constraints violated", def.constraints.map((k) => k.id), seen.constraints);
  missing("reports issue code", "added issue codes reported", [...added], seen.codes);
  missing("computes metric", "metrics computed", def.metrics.map((m) => m.id), seen.metrics);
  missing("measures objective", "objectives measured", def.objectives.map((o) => o.id), seen.objectives);
  missing("leaves out optional field", "optional fields left out", def.inputFields.filter((f) => f.presence === "optional").map((f) => f.path), seen.leftOut);
  // Versions published whole keep the rules they were published with.
  if (def.lock) missing("refuses an input without a field its selection requires", "required fields refused", requirements.map(requirementName), seen.required);
  return errors;
}

let failed = 0;
const all = packages();
const versionErrors = checkVersions(all);
// Checking every package: each version the list names is published here, written whole, with its digest.
if (!process.argv[2])
  for (const v of PUBLISHED_WHOLE) {
    const dir = join(ROOT, "problems", v.id, v.version);
    const file = join(dir, "definition.json");
    const problem = !existsSync(file) ? "is not under problems/"
      : existsSync(join(dir, "lock.json")) ? "has a lock"
      : sha256(file) !== v.digest.sha256 ? "has another digest" : null;
    if (problem) { failed++; console.log(`✗ problems/published-whole.json: ${v.id} ${v.version} ${problem}`); }
  }
for (const dir of all) {
  const errors = checkPackage(dir);
  const def = JSON.parse(readFileSync(join(dir, "definition.json"), "utf8"));
  errors.push(...versionErrors.filter((e) => e.startsWith(`${def.id} ${def.version} `)));
  const rel = relative(ROOT, dir);
  const name = `${def.id} ${def.version} (${!rel || rel.startsWith("..") ? dir : rel})`;
  if (errors.length) { failed++; console.log(`✗ ${name}`); for (const e of errors) console.log(`  ${e}`); }
  else console.log(`✓ ${name}`);
  const st = errors.stats;
  if (st) {
    const layers = Object.entries(st.byLayer).map(([l, n]) => `${n} ${l}`).join(", ");
    console.log(`  ${st.cases} cases (${layers}); ${st.evaluatorRuns} run through the Evaluator, ${st.schemaOnly} confirmed by the schemas alone`);
    if (st.coverage) console.log(`  coverage: ${st.coverage.join("; ")}`);
  }
}
process.exit(failed ? 1 : 0);
