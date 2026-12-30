// Generate schema/draft/core.schema.json (JSON Schema 2020-12) from schema/draft/core.ts.
//
//   node scripts/generate-schema.mjs           write the JSON Schema
//   node scripts/generate-schema.mjs --check   exit 1 if the JSON Schema is out of date
//
// typescript-json-schema emits draft-07; like MCP's generator, this script then
// rewrites it to JSON Schema 2020-12 ($defs instead of definitions).
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import * as TJS from "typescript-json-schema";
import ts from "typescript";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const source = join(root, "schema/draft/core.ts");
const target = join(root, "schema/draft/core.schema.json");

const program = TJS.getProgramFromFiles([source], { strict: true, strictNullChecks: true });
const generator = TJS.buildGenerator(program, {
  required: true,
  noExtraProps: true,
  strictNullChecks: true,
  uniqueNames: false,
  ref: true,
  aliasRef: true,
  topRef: false,
  // Passed through from JSDoc tags as JSON, e.g. the vendor data slot's key pattern.
  validationKeywords: ["propertyNames"],
});
if (!generator) throw new Error("schema/draft/core.ts does not compile");

// Base interfaces only carry shared fields into the exported types; they are not published.
const symbols = generator.getMainFileSymbols(program).filter((name) => !name.endsWith("Base")).sort();
const defs = {};
for (const name of symbols) defs[name] = generator.getSchemaForSymbol(name, true, false);

const toModern = (value) =>
  JSON.parse(
    JSON.stringify(value)
      .replaceAll('"#/definitions/', '"#/$defs/')
      // The generator names a second copy of a type it meets in another context `Name_1`;
      // every exported type is in $defs under its own name, so point at that.
      .replace(/"#\/\$defs\/([A-Za-z]+)_[0-9]+"/g, '"#/$defs/$1"')
      .replaceAll('"$schema":"http://json-schema.org/draft-07/schema#",', ""),
  );

// The generator writes an array of a string alias, such as `VendorId[]`, as an array
// of plain strings and drops the alias's pattern. Point those items at the alias.
function aliasArrayItems(defs) {
  const sourceFile = program.getSourceFile(source);
  ts.forEachChild(sourceFile, (node) => {
    if (!ts.isInterfaceDeclaration(node)) return;
    const owner = defs[node.name.text];
    if (!owner?.properties) return;
    for (const member of node.members) {
      if (!ts.isPropertySignature(member) || !member.type || !ts.isArrayTypeNode(member.type)) continue;
      const element = member.type.elementType;
      if (!ts.isTypeReferenceNode(element) || !ts.isIdentifier(element.typeName)) continue;
      const alias = element.typeName.text;
      const prop = owner.properties[member.name.getText(sourceFile)];
      if (defs[alias]?.type === "string" && prop?.items?.type === "string" && !prop.items.$ref) {
        prop.items = { $ref: `#/$defs/${alias}` };
      }
    }
  });
  return defs;
}

const schema = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  $id: "https://optimizationcontextprotocol.io/schemas/draft/core.json",
  title: "OCP Core 0.1.0 (draft)",
  description: "Generated from schema/draft/core.ts by scripts/generate-schema.mjs. Do not edit by hand.",
  $ref: "#/$defs/Message",
  $defs: aliasArrayItems(Object.fromEntries(Object.entries(toModern(defs)).map(([k, v]) => [k, stripNested(v)]))),
};

// Each symbol's schema repeats its own nested "definitions"; they are all hoisted to $defs.
function stripNested(value) {
  if (Array.isArray(value)) return value.map(stripNested);
  if (value && typeof value === "object") {
    const out = {};
    for (const [k, v] of Object.entries(value)) {
      if (k === "definitions" || k === "$defs" || k === "$schema") continue;
      out[k] = stripNested(v);
    }
    return out;
  }
  return value;
}

const text = JSON.stringify(schema, null, 2) + "\n";
if (process.argv.includes("--check")) {
  if (!existsSync(target) || readFileSync(target, "utf8") !== text) {
    console.error("schema/draft/core.schema.json is out of date: run npm run generate:schema");
    process.exit(1);
  }
} else {
  writeFileSync(target, text);
}
