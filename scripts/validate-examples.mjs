// Validate every example against the Core schema, as MCP's scripts/validate-examples.ts does.
//
//   node scripts/validate-examples.mjs
//
// - schema/draft/examples/{Type}/{name}.json is checked against the Core type {Type}.
// - An example that names a problem definition with a package in problems/{id}/{version}/ has its
//   `input` checked against that definition's input schema, and its `solution` (a request's or a
//   result's) against the solution schema.
// - Problem definition packages and their cases: scripts/check-definitions.mjs.
// - Every base, part and lock document under problems/ and examples/definitions/, and each case file it
//   lists, is checked against its Core type (BasePackage, ConstraintPackage, ObjectivePackage,
//   ProblemDefinitionLock; PackageCaseFile for a base's or a part's case, ProblemDefinitionCaseFile for a
//   lock's combination case); scripts/packages.py checks the rest.
// - schema/draft/invalid-examples/{Type}/{name}.json: each breaks one rule of its Core type, and must be rejected.
// - Every `{@includeCode ./examples/...}` tag in schema/draft/core.ts names an example that exists,
//   and every example is named by one, so that the schema reference shows them all.
import { readFileSync, readdirSync, existsSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join, relative } from "node:path";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const schemaDir = join(root, "schema/draft");
const core = JSON.parse(readFileSync(join(schemaDir, "core.schema.json"), "utf8"));

const ajv = new Ajv2020({ allErrors: true, strict: false });
addFormats(ajv);
ajv.addSchema(core);
const forType = (name) => ajv.getSchema(`${core.$id}#/$defs/${name}`);

const errors = [];
const load = (path) => JSON.parse(readFileSync(path, "utf8"));
const where = (path) => relative(root, path);
const report = (label, validate, value) => {
  if (!validate(value)) {
    for (const err of validate.errors) errors.push(`${label}: ${err.instancePath || "/"} ${err.message}`);
  }
};

// Problem definition packages, keyed "id@version".
const packages = new Map();
const problems = join(root, "problems");
for (const id of existsSync(problems) ? readdirSync(problems) : []) {
  if (!statSync(join(problems, id)).isDirectory()) continue; // problems/published-whole.json
  for (const version of readdirSync(join(problems, id))) {
    const dir = join(problems, id, version);
    const file = join(dir, "definition.json");
    if (!existsSync(file)) continue;
    const definition = load(file);
    report(where(file), forType("ProblemDefinition"), definition);
    packages.set(`${id}@${version}`, {
      dir,
      input: ajv.compile(definition.inputSchema),
      solution: ajv.compile(definition.solutionSchema),
    });
  }
}

const checkProblemData = (label, problemDefinition, message) => {
  const pkg = problemDefinition && packages.get(`${problemDefinition.id}@${problemDefinition.version}`);
  if (!pkg) return;
  if (message.input !== undefined) report(`${label} input`, pkg.input, message.input);
  if (message.solution) report(`${label} solution`, pkg.solution, message.solution);
};

// Package cases are checked by scripts/check-definitions.mjs, with the evaluator.

// Core examples.
const examplesDir = join(schemaDir, "examples");
const examples = [];
for (const type of readdirSync(examplesDir)) {
  if (!statSync(join(examplesDir, type)).isDirectory()) continue;
  const validate = forType(type);
  for (const name of readdirSync(join(examplesDir, type)).filter((n) => n.endsWith(".json"))) {
    const file = join(examplesDir, type, name);
    examples.push(`./examples/${type}/${name}`);
    if (!validate) {
      errors.push(`${where(file)}: Core has no type ${type}`);
      continue;
    }
    const value = load(file);
    report(where(file), validate, value);
    checkProblemData(where(file), value.problemDefinition, value);
    if (value.outcome) checkProblemData(`${where(file)} outcome`, value.outcome.problemDefinition, value.outcome);
  }
}

// Invalid examples: schema/draft/invalid-examples/{Type}/{name}.json, each one rule the Core type enforces,
// broken on purpose. Each must be rejected.
const invalidDir = join(schemaDir, "invalid-examples");
let invalidCount = 0;
for (const type of existsSync(invalidDir) ? readdirSync(invalidDir) : []) {
  if (!statSync(join(invalidDir, type)).isDirectory()) continue;
  const validate = forType(type);
  for (const name of readdirSync(join(invalidDir, type)).filter((n) => n.endsWith(".json"))) {
    const file = join(invalidDir, type, name);
    invalidCount += 1;
    if (!validate) errors.push(`${where(file)}: Core has no type ${type}`);
    else if (validate(load(file))) errors.push(`${where(file)}: an invalid example that the schema accepts`);
  }
}

// Bases, parts, locks and their cases (problem-definitions.mdx, "Bases, parts and locks").
const documentTypes = { "base.json": "BasePackage", "constraint.json": "ConstraintPackage", "objective.json": "ObjectivePackage", "lock.json": "ProblemDefinitionLock" };
let documentCount = 0;
const walkDocuments = (dir) => {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) { walkDocuments(path); continue; }
    if (documentTypes[name]) {
      documentCount += 1;
      const value = load(path);
      report(where(path), forType(documentTypes[name]), value);
      // A base's or a part's cases are PackageCaseFiles; a lock's combination cases are ProblemDefinitionCaseFiles.
      const caseType = name === "lock.json" ? "ProblemDefinitionCaseFile" : "PackageCaseFile";
      for (const c of value.cases ?? []) { documentCount += 1; report(where(join(dir, c.path)), forType(caseType), load(join(dir, c.path))); }
    }
  }
};
for (const top of [problems, join(root, "examples/definitions")]) if (existsSync(top)) walkDocuments(top);

// Every example is shown in the schema reference, through a tag in core.ts.
const source = readFileSync(join(schemaDir, "core.ts"), "utf8");
const tagged = [...source.matchAll(/\{@includeCode (\.\/examples\/[^}]+)\}/g)].map((m) => m[1]);
for (const path of tagged) if (!examples.includes(path)) errors.push(`core.ts names ${path}, which does not exist`);
for (const path of examples) if (!tagged.includes(path)) errors.push(`${path} is not named by an @example tag in core.ts`);

if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
console.log(`${examples.length} examples, ${packages.size} problem definition package(s), ${documentCount} base, part, lock and case documents: valid; ${invalidCount} invalid examples: rejected`);
