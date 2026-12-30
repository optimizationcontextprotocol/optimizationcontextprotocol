// The definition viewer (viewer/definition-viewer.js) against every definition under problems/ and examples/: nothing a
// definition says is left out, each piece shows only what its own document holds, every link leads somewhere, and
// every case can be shown. No browser: a view is a tree of plain objects.
//
//   node scripts/test_viewer.mjs [FOLDER ...]    more folders laid out as problems/ is
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { fromRegistry, page, read, textOf, viewAt, viewsOf } from "../viewer/definition-viewer.js";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const json = path => JSON.parse(readFileSync(path, "utf8"));
/** Text that a value or a template did not fill. */
const BROKEN = /undefined|NaN|\[object|\{[a-z]\w*\}/;
const squeeze = text => text.replace(/[\s`]+/g, "");

function packagesUnder(folder) {
  if (existsSync(join(folder, "definition.json"))) return [folder];
  return readdirSync(folder, { withFileTypes: true }).filter(e => e.isDirectory() && e.name !== "node_modules" && !e.name.startsWith("."))
    .flatMap(e => packagesUnder(join(folder, e.name)));
}

/** The folder of a base or a part: beside the lock's own root, or under problems/. */
function documentFolder(folder, lock, tail) {
  let root = folder;
  for (let i = 0; i <= lock.id.split("/").length; i++) root = dirname(root);
  return [root, join(ROOT, "problems"), join(ROOT, "examples/definitions")].map(r => join(r, tail)).find(existsSync);
}

function packageAt(folder) {
  const definition = json(join(folder, "definition.json")), lock = definition.lock ? json(join(folder, "lock.json")) : null;
  const cases = Object.fromEntries(definition.cases.map(c => json(join(folder, c.path))).map(c => [c.name, c]));
  if (!lock) return { definition, lock, cases };
  const base = lock.base.id, at = (kind, pin) => json(join(documentFolder(folder, lock, kind === "base" ? `${base}/base/${pin.version}` : `${base}/${kind}s/${pin.id}/${pin.version}`), `${kind}.json`));
  return { definition, lock, cases, documents: { base: at("base", lock.base), constraints: lock.constraints.map(x => at("constraint", x)), objectives: lock.objectives.map(x => at("objective", x)) } };
}

const nodes = tree => {
  if (!tree || typeof tree !== "object") return [];
  if (Array.isArray(tree)) return tree.flatMap(nodes);
  if (tree.later) return nodes(tree.render());
  return [tree, ...nodes(tree.kids), ...(tree.attrs.lazy ? nodes(tree.attrs.lazy()) : [])];
};
const viewsAll = m => [...viewsOf(m), ...(m.pieces ? m.parts.map(x => x.ref) : [])];

function checkDefinition(pkg) {
  const m = read(pkg), d = m.d, whole = squeeze(textOf(page(m, "whole")));
  const says = [...d.inputFields, ...d.solutionFields, ...d.rules, ...d.constraints, ...d.metrics, ...d.issueCodes, ...(d.vendorData || []).map(v => ({ ...v, description: v.definition }))];
  for (const x of says) {
    assert(whole.includes(squeeze(x.description)), `not shown: ${x.path || x.id || x.code || x.key}`);
    for (const more of ["whenAbsent", "whenEmpty", "penalty"]) if (x[more] && !(more === "whenAbsent" && x.presence === "required")) assert(whole.includes(squeeze(x[more])), `${more} not shown: ${x.path || x.id}`);
  }
  for (const x of [...d.constraints, ...d.objectives]) for (const f of x.parameterFields) assert(whole.includes(squeeze(f.name + f.description)), `${x.id}.${f.name}`);
  for (const f of d.combinedObjectiveForms || [d.combinedObjective]) assert(whole.includes(squeeze(f.description)));
  for (const n of m.names) assert(whole.includes(n), `case not listed: ${n}`);

  for (const view of viewsAll(m)) {
    const tree = page(m, view), all = nodes(tree), ids = new Set(all.map(x => x.attrs.id).filter(Boolean)), text = textOf(tree);
    assert(!BROKEN.test(text), `${view}: ${BROKEN.exec(text)?.input.slice(Math.max(0, BROKEN.exec(text).index - 60), BROKEN.exec(text).index + 60)}`);
    assert(!all.some(x => x.kids.includes(0) || x.kids.includes(true)), `${view}: a stray 0 or true`);
    assert.equal(all.filter(x => x.attrs.id).length, ids.size, `${view}: an id twice`);
    for (const a of all.filter(x => x.tag === "a" && x.attrs.href.startsWith("#"))) {
      const to = a.attrs.href;
      assert(to.startsWith("#/") ? viewAt(m, to.slice(2)) : ids.has(to.slice(1)), `${view}: ${to} leads nowhere`);
    }
  }
  assert.deepEqual(m.problems, [], "a drawing or a sum does not agree with its case");
  return m;
}

/** A piece shows its own fields, cases and issue codes, and nobody else's. */
function checkPieces(m) {
  for (const x of [m.base, ...m.parts]) {
    const tree = page(m, x.ref), sections = Object.fromEntries(nodes(tree).filter(n => n.tag === "section").map(n => [n.attrs.id, n]));
    const own = (x.doc.inputFields || []).map(f => f.path), shown = sections["v-input"] ? textOf(sections["v-input"]) : "";
    for (const f of m.d.inputFields) {
      const mine = own.includes(f.path);
      assert.equal(squeeze(shown).includes(squeeze(f.description)), mine || m.d.inputFields.some(g => own.includes(g.path) && g.description === f.description), `${x.ref}: ${f.path}`);
    }
    const cases = sections["v-cases"] ? textOf(sections["v-cases"]).split(/\s+/) : [];
    const mine = new Set(x.doc.cases.map(c => c.path.replace(/^cases\/|\.json$/g, "")));
    for (const n of m.names) assert.equal(cases.includes(n), mine.has(n), `${x.ref}: case ${n}`);
  }
  const constraintsOnly = nodes(page(m, "base")).filter(n => n.attrs.id?.startsWith("v-constraint:"));
  assert.equal(constraintsOnly.length, 0, "the base shows a constraint");
}

const folders = [join(ROOT, "problems"), join(ROOT, "examples/definitions"), ...process.argv.slice(2).map(f => resolve(f))];
let count = 0, pieces = 0, cases = 0;
for (const folder of folders.flatMap(packagesUnder)) {
  const where = relative(ROOT, folder);
  try {
    const m = checkDefinition(packageAt(folder));
    if (m.lock) { checkPieces(m); pieces += m.parts.length + 1; }
    count += 1; cases += m.names.length;
  } catch (e) { e.message = `${where}: ${e.message}`; throw e; }
}

// A count that disagrees with the case leaves the drawing out and says so; it never shows a wrong number.
{
  const pkg = packageAt(join(ROOT, "problems/scheduling.shifts/0.3.0")), wrong = structuredClone(pkg.cases["coverage-not-met"]);
  const filled = wrong.request.solution.schedule.flatMap(r => r.days).find(x => x.shift !== null);
  filled.shift = null;
  const m = read({ ...pkg, cases: { ...pkg.cases, "coverage-not-met": wrong } });
  const text = textOf(page(m, "constraint:coverage"));
  assert.equal(m.problems.length > 0, true);
  assert(text.includes("The drawing was left out"));
}
// A publisher's text stays text, and a link is only ever to the web or this page.
{
  const pkg = packageAt(join(ROOT, "problems/scheduling.shifts/0.3.0")), definition = structuredClone(pkg.definition);
  definition.constraints[0].description = "<img src=x onerror=alert(1)>";
  assert(textOf(page(read({ ...pkg, definition }), "constraints")).includes("<img src=x onerror=alert(1)>"));
  const source = readFileSync(join(ROOT, "viewer/definition-viewer.js"), "utf8");
  for (const unsafe of ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "style="]) assert(!source.includes(unsafe), unsafe);
  const m = read({ ...pkg, served: { file: () => "javascript:alert(1)", document: () => "//elsewhere.example" } });
  for (const v of viewsAll(m)) for (const a of nodes(page(m, v)).filter(n => n.tag === "a")) assert(a.attrs.href.startsWith("#"), a.attrs.href);
}
// Labels in another language stand above the definition's own words; the words stay.
{
  const pkg = packageAt(join(ROOT, "problems/scheduling.shifts/0.3.0"));
  const labels = { language: "ko", labels: { "constraint:coverage": { title: "날짜별 인원", summary: "필요한 사람 수", aliases: ["정원"] } }, text: { required: "꼭 필요" } };
  const text = textOf(page(read({ ...pkg, labels }), "whole"));
  for (const s of ["날짜별 인원", "필요한 사람 수", "꼭 필요"]) assert(text.includes(s));
  assert(squeeze(text).includes(squeeze(pkg.definition.constraints.find(c => c.id === "coverage").description)));
}
// Without the documents its lock pins, a definition still shows, and nothing says which piece a field came from.
{
  const pkg = packageAt(join(ROOT, "problems/routing.vehicles/0.3.0")), m = checkDefinition({ ...pkg, documents: null });
  assert.deepEqual(viewsOf(m), ["whole", "lock"]);
  assert.equal(viewAt(m, "constraints/shifts"), null);
}
// From a registry: the pieces at once, a case file only when a view needs it.
{
  const folder = join(ROOT, "problems/routing.vehicles/0.3.0"), pkg = packageAt(folder), asked = [];
  const digests = new Map([[pkg.lock.base.digest.sha256, pkg.documents.base],
    ...["constraints", "objectives"].flatMap(k => pkg.lock[k].map((x, i) => [x.digest.sha256, pkg.documents[k][i]]))]);
  const get = async url => {
    asked.push(url);
    const at = url.replace("https://registry.example/v0/definitions/routing.vehicles/versions/0.3.0/files/", "");
    assert.notEqual(at, url, url);
    return at.startsWith("documents/") ? digests.get(at.slice(10)) : json(join(folder, at));
  };
  const got = await fromRegistry("https://registry.example/v0", "routing.vehicles", "0.3.0", { get }), m = read(got);
  assert.equal(asked.length, 2 + digests.size);
  page(m, "package");
  await m.load(["early-start-only"].filter(n => m.names.includes(n)));
  await m.load(m.names.slice(0, 2));
  await m.load(m.names.slice(0, 2));
  assert.equal(asked.filter(u => u.includes("/cases/")).length, new Set(asked.filter(u => u.includes("/cases/"))).size, "a case fetched twice");
  assert(nodes(page(m, "lock")).some(n => n.tag === "a" && n.attrs.href.startsWith("https://registry.example/")));
}
console.log(`✓ viewer: ${count} definitions, ${pieces} pieces seen alone, ${cases} cases listed`);
