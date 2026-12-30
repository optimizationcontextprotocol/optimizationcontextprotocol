/**
 * OCP Core schema (draft). This file is the source of truth for Core's message
 * structure. `core.schema.json` is generated from it by `npm run generate:schema`;
 * do not edit the JSON by hand.
 *
 * Naming: message and other type names are PascalCase, and each message's `kind`
 * is its type name. A request is named for its operation with `Request`, and its
 * answer with `Result`, as in MCP. Field names are camelCase. Error codes are
 * UPPER_SNAKE_CASE. Fields inside `input`, `solution`, `parameters`,
 * and `solveParameters` belong to the Problem Definition or the
 * server, which name them.
 *
 * Defaults: what an absent value means is the Problem Definition's, the same on
 * every server. The client states every choice it makes (hardness, weights);
 * a server never fills one in. Solve parameters are the server's, and a result
 * reports the values it used.
 */

/* ----------------------------------------------------------------------------
 * Shared types
 * ------------------------------------------------------------------------- */

/**
 * The protocol version: how to read every message. It is the date of the
 * protocol's last breaking change, as MCP's is; compatible additions keep it.
 */
export type ProtocolVersion = "2026-12-31";

/**
 * One exact version of a Problem Definition that a server serves or applied:
 * its ID, version and digest, which is its identity.
 */
export interface ProblemDefinitionVersion {
  /**
   * The Problem Definition's ID.
   *
   * @minLength 1
   */
  id: string;
  /**
   * The exact version.
   *
   * @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$
   */
  version: string;
  /**
   * The definition's digest: the SHA-256 of its lock's RFC 8785 form; for a
   * version published whole before the first release, without a lock, of its
   * `definition.json` exactly as published.
   */
  digest: Digest;
}

/**
 * A Problem Definition version a server serves, as its capability lists it:
 * its ID, version and digest, and its lock, so that a client can build any
 * listed version, not only the one the capability describes, from its lock
 * and the base, part and assembler the lock pins, which are published
 * wherever the definition is, beside its package, and fetched by their
 * digests.
 */
export interface ServedProblemDefinitionVersion extends ProblemDefinitionVersion {
  /**
   * The definition's lock, as `problemDefinition.lock` gives it for the
   * version described. Null only for a version published whole before the first release.
   */
  lock: ProblemDefinitionLock | null;
}

/**
 * A published definition with its own version: a Problem Definition or a
 * conformance suite. `latest` is not allowed. A Problem Definition version is
 * matched ignoring its patch number (see Versioning); a conformance suite's
 * exactly.
 */
export interface Reference {
  /**
   * The identifier.
   *
   * @minLength 1
   */
  id: string;
  /**
   * The exact version.
   *
   * @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$
   */
  version: string;
}

/**
 * Software: a server, an implementation, a solver or an evaluator.
 * Recorded for display, logs and reproducing a run; a client does not decide
 * compatibility from it.
 */
export interface Implementation {
  /**
   * The software's name.
   *
   * @minLength 1
   */
  name: string;
  /**
   * The software's version; recorded, not used for compatibility.
   *
   * @minLength 1
   */
  version: string;
}

/**
 * An identifier under its author's prefix, `{vendor-prefix}/{name}`: a
 * reversed domain name the author controls, of lowercase labels that start
 * with a letter; a slash; and a name of letters, digits, `.`, `_` and `-` that
 * starts and ends with a letter or digit, such as `com.example/max-hours` or
 * `com.example/max_hours_per_week`. Every vendor-prefixed identifier in OCP
 * has this one form: extensions, bases, parts and definitions of a vendor,
 * part kinds, combined objective forms, checkers, certificate kinds, the
 * assembler, vendor data keys, and a server's own objectives, constraints and
 * metrics.
 *
 * @pattern ^[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$
 */
export type VendorId = string;

/**
 * The extensions a message or document uses, keyed by each extension's
 * identifier, a `VendorId`. A key appears once, so an extension cannot be
 * listed twice. In a base, part or lock document the rules are a message's:
 * a tool refuses a document with a required extension it does not know, and
 * no extension changes what a Core field of the document means.
 *
 * @propertyNames {"pattern": "^[a-z]([a-z0-9-]*[a-z0-9])?(\\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$"}
 */
export type Extensions = { [id: string]: Extension };

/** One extension in use: behavior or data that this version of Core does not define. Its identifier is its key in `extensions`. */
export interface Extension {
  /**
   * The version of the extension's definition, matched exactly.
   *
   * @minLength 1
   */
  version: string;
  /** If true, a receiver that does not support the extension rejects the message. */
  required: boolean;
  /** Extension-defined content. */
  value: unknown;
}

/** A JSON object whose fields the Problem Definition or the server defines. */
export interface JsonObject {
  [key: string]: unknown;
}

/** A SHA-256 digest, as lowercase hexadecimal. */
export interface Digest {
  /** @pattern ^[0-9a-f]{64}$ */
  sha256: string;
}

/**
 * An objective the client selects, with its weight. Each objective ID appears
 * at most once in a selection.
 */
export interface ObjectiveSelection {
  /**
   * The objective, as the capability declares it.
   *
   * @minLength 1
   */
  id: string;
  /**
   * The objective's weight in the combined objective.
   *
   * @minimum 0
   */
  weight: number;
  /**
   * The objective's rank: a lower rank is compared first, and ranks need
   * not be consecutive. A selection that gives
   * any objective or soft instance a rank is combined `lexicographic`, and
   * then every selected objective has a rank and a resolution and every soft
   * instance a rank; a selection without ranks is a `weighted_sum`.
   *
   * @TJS-type integer
   * @minimum 1
   */
  rank?: number;
  /**
   * The step, in the unit of the objective's metric, by which its value is
   * grouped before ranks are compared: the bucket is floor(value / step),
   * with the step read as every number is, as the nearest double, so that
   * values in one bucket tie; 0 compares exact values. Only with a rank.
   *
   * @minimum 0
   */
  resolution?: number;
  /**
   * The objective's parameters, such as a scale, in the form its
   * `parametersSchema` gives.
   */
  parameters?: JsonObject;
}

/** A selected objective as the server applies it: nothing left to a default. */
export interface AppliedObjective {
  /**
   * The objective.
   *
   * @minLength 1
   */
  id: string;
  /**
   * The weight applied.
   *
   * @minimum 0
   */
  weight: number;
  /**
   * The rank applied; present only in a ranked selection, combined `lexicographic`.
   *
   * @TJS-type integer
   * @minimum 1
   */
  rank?: number;
  /**
   * The resolution applied; present only in a ranked selection, combined `lexicographic`.
   *
   * @minimum 0
   */
  resolution?: number;
  /** The parameters applied, with defaults filled in. */
  parameters: JsonObject;
}

/**
 * A constraint the client selects: one instance of a constraint the capability
 * declares, hard or soft. A parameter the client leaves out takes the Problem
 * Definition's default.
 */
export type ConstraintSelection = HardConstraintSelection | SoftConstraintSelection;

/** A hard constraint instance the client selects. */
export interface HardConstraintSelection extends ConstraintSelectionBase {
  hardness: "hard";
}

/** A soft constraint instance the client selects, with its weight. */
export interface SoftConstraintSelection extends ConstraintSelectionBase {
  hardness: "soft";
  /**
   * The weight of its penalty in the combined objective. For a constraint the
   * capability does not declare `weighted`, the one value its
   * `selectionSchema` accepts.
   *
   * @minimum 0
   */
  weight: number;
  /**
   * The rank its penalty counts in: a lower rank is compared first. A selection
   * that gives any objective or soft instance a rank is combined
   * `lexicographic`, and then every soft instance has one; a hard instance
   * never has a rank.
   *
   * @TJS-type integer
   * @minimum 1
   */
  rank?: number;
}

interface ConstraintSelectionBase {
  /**
   * The constraint, as the capability declares it.
   *
   * @minLength 1
   */
  id: string;
  /**
   * Names this instance, unique within the selection. When absent, the
   * instance ID is the constraint's `id`, so only one instance of a constraint
   * can be left unnamed.
   *
   * @minLength 1
   */
  instanceId?: string;
  /** The constraint's parameters, such as a limit, in the form its `parametersSchema` gives. */
  parameters?: JsonObject;
}

/** A selected constraint as the server applies it: nothing left to a default. */
export type AppliedConstraint = HardAppliedConstraint | SoftAppliedConstraint;

/** A hard constraint instance as the server applies it. */
export interface HardAppliedConstraint extends AppliedConstraintBase {
  hardness: "hard";
  /** A hard instance has no weight. */
  weight: null;
}

/** A soft constraint instance as the server applies it, with its weight. */
export interface SoftAppliedConstraint extends AppliedConstraintBase {
  hardness: "soft";
  /**
   * The weight applied to its penalty.
   *
   * @minimum 0
   */
  weight: number;
  /**
   * The rank applied; present only in a ranked selection, combined `lexicographic`.
   *
   * @TJS-type integer
   * @minimum 1
   */
  rank?: number;
}

interface AppliedConstraintBase {
  /**
   * The constraint.
   *
   * @minLength 1
   */
  id: string;
  /**
   * The instance's ID: the one the client gave, or the constraint's `id`.
   *
   * @minLength 1
   */
  instanceId: string;
  /**
   * Every parameter the Evaluator uses, with the value applied: what the
   * client sent, or the Problem Definition's default.
   */
  parameters: JsonObject;
}

/**
 * The objectives and constraints a client selects from what a capability
 * offers. In requests these sit directly in the message; this type names them
 * where one name is needed.
 */
export interface Selection {
  /** Selected objectives, their weights and parameters. May be empty: the solve then only has to satisfy the constraints. */
  objectives: ObjectiveSelection[];
  /** Selected constraint instances, each hard or soft. */
  constraints: ConstraintSelection[];
}

/**
 * A selection as the server applies it, with every value stated: the
 * `appliedSelection` of a result.
 */
export interface AppliedSelection {
  /** The objectives applied. */
  objectives: AppliedObjective[];
  /** The constraint instances applied. */
  constraints: AppliedConstraint[];
}

/**
 * A problem with a message, its input or a solution. Codes defined by Core
 * include `INVALID_DATA` (the input or a solution does not have its schema's
 * shape, or, in a failure, the message does not have Core's), `UNSUPPORTED_SELECTION` (the capability does not accept the selection,
 * the solve parameters or the time budget), `UNKNOWN_REFERENCE` (a value names something the input lacks),
 * `MISSING_REQUIRED_DATA` (the selection needs data the input lacks),
 * `DUPLICATE_ID` (two items that need distinct IDs share one: in the input,
 * one objective selected twice, or two constraint instances with one ID) and
 * `RULE_BROKEN` (a solution breaks the definition rule named in `rule`); a
 * Problem Definition may define more.
 */
export interface Issue {
  /**
   * An UPPER_SNAKE_CASE code: one Core defines, or one the Problem Definition defines.
   *
   * @pattern ^[A-Z][A-Z0-9_]*$
   */
  code: string;
  /** A JSON Pointer into the request to the field at fault, such as `/input/visits/2`. */
  path: string;
  /** @minLength 1 */
  message: string;
  /** The ID of the Problem Definition's rule that is broken, if any. */
  rule?: string;
}

/**
 * Text for people to read, never parsed.
 *
 * @minLength 1
 */
export type Text = string;

/**
 * A unit code: a UCUM code, case-sensitive, such as `m`, `kg`, `h` or `1` for a
 * count, a ratio or a coefficient; or, for money, an ISO 4217 currency code such
 * as `KRW`.
 *
 * @minLength 1
 */
export type UnitCode = string;

/**
 * A unit the client states in the input: a JSON Pointer to the input field
 * that holds a unit code, such as `/currency`. When that field is optional,
 * its `whenAbsent` in the definition says what the unit is without it.
 */
export interface UnitFromInput {
  /** @minLength 1 */
  fromInput: string;
}

/**
 * Money per unit of something else, such as won per day: a currency and a UCUM
 * unit, kept apart as schema.org's `UnitPriceSpecification` does.
 */
export interface MoneyRate {
  currency: UnitCode | UnitFromInput;
  /** A UCUM unit, such as `d`, `kg` or `365.d`. UCUM's `a` is 365.25 days and `mo` 30.4375 days. */
  per: UnitCode;
}

/** A unit: a code, a unit the input states, or a money rate. */
export type Unit = UnitCode | UnitFromInput | MoneyRate;

/** How close two numbers must be: within `absolute`, or within `relative` of the larger. */
export interface Tolerance {
  /** @minimum 0 */
  relative: number;
  /** @minimum 0 */
  absolute: number;
}

/* ----------------------------------------------------------------------------
 * Core data types, for problem definitions to reuse
 * ------------------------------------------------------------------------- */

/** A half-open interval [start, end) of time (RFC 3339 date-times). */
export interface TimeWindow {
  /** @format date-time */
  start: string;
  /** @format date-time */
  end: string;
}

/* ----------------------------------------------------------------------------
 * Measurements: metrics and constraint evaluations
 * ------------------------------------------------------------------------- */

/**
 * The value of the combined objective: a number, or, under a ranked form such
 * as `lexicographic`, a list with one item per rank used, item i for the i-th
 * distinct rank in increasing order (ranks 10 and 20 give two items),
 * compared item by item, first item first. Lower is better.
 */
export type ObjectiveValue = number | number[];

interface MetricBase {
  /**
   * A metric the Problem Definition defines, by its ID there; or the server's
   * own metric, with a vendor-prefixed ID (a `VendorId`), which the
   * capability's `metrics` declares.
   *
   * @minLength 1
   * @pattern ^([^/]+|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /**
   * The metric's parameters, when it has any: those of the selected objective
   * that uses it, or the definition's defaults.
   */
  parameters?: JsonObject;
  unit: Unit;
}

/** A metric with a value. */
export interface EvaluatedMetric extends MetricBase {
  value: number;
  reason: null;
}

/** A metric that was not evaluated. Its value is null, never 0, and a reason is required. */
export interface NotEvaluatedMetric extends MetricBase {
  value: null;
  /** @minLength 1 */
  reason: string;
}

/** A metric in a result: evaluated, or not evaluated with a reason. */
export type Metric = EvaluatedMetric | NotEvaluatedMetric;

/** One place where a constraint is broken, and by how much. */
export interface ViolationLocation {
  /**
   * A JSON Pointer into `{input, solution}`, such as
   * `/solution/routes/0/stops/3` or `/input/products/2`. A place that is
   * absent from the solution, such as a vehicle with no route, points at its
   * item in the input.
   */
  path: string;
  /** @minimum 0 */
  amount: number;
  /**
   * Where within the item at `path`, when a pointer cannot say, such as the
   * date on which a coverage row is broken. Its form is the constraint's
   * `locationDetailSchema`.
   */
  detail?: JsonObject;
}

interface ConstraintEvaluationBase {
  /** @minLength 1 */
  id: string;
  /**
   * The instance evaluated, as in the applied selection.
   *
   * @minLength 1
   */
  instanceId: string;
  unit: Unit;
}

/**
 * An evaluated constraint. A violation within the constraint's tolerance
 * (exactly 0 unless the Problem Definition gives one) means it is satisfied.
 */
export interface EvaluatedConstraint extends ConstraintEvaluationBase {
  /**
   * The amount by which it is broken, by the Problem Definition's formula.
   *
   * @minimum 0
   */
  violation: number;
  /**
   * For a soft instance: what its weight multiplies, by the Problem
   * Definition's penalty formula (the violation itself unless it gives one).
   * Null for a hard instance.
   */
  penalty: number | null;
  /**
   * Where it is broken: one entry per place the Problem Definition counts, so
   * the number of places is the length of the list. Empty when satisfied.
   */
  locations?: ViolationLocation[];
  reason: null;
}

/** A constraint that was not evaluated. Null is never read as 0 or as satisfied. */
export interface NotEvaluatedConstraint extends ConstraintEvaluationBase {
  violation: null;
  penalty: null;
  /** @minLength 1 */
  reason: string;
}

/** A constraint instance in a result: evaluated, or not evaluated with a reason. */
export type ConstraintEvaluation = EvaluatedConstraint | NotEvaluatedConstraint;

/* ----------------------------------------------------------------------------
 * Proofs and provenance
 * ------------------------------------------------------------------------- */

/**
 * Optimality as the solver reports it: the solver's word, within its gap
 * tolerance, as `OPTIMAL` means in CP-SAT, Gurobi or HiGHS. The solver is named
 * in `provenance`. Both values are of the combined objective, which is
 * minimized: `objective` equals the result's `combinedObjective`, `bound` is
 * not above `objective`, and `objective` minus `bound` is within a gap
 * tolerance, each within the agreement tolerance and, under `lexicographic`,
 * rank by rank.
 */
export interface SolverReportedOptimality {
  claim: "optimal";
  kind: "solver_reported";
  objective: ObjectiveValue;
  /** The best bound the solver proved: no solution has a lower combined objective. */
  bound: ObjectiveValue;
  /**
   * The relative gap between objective and bound at which the solver stops
   * and reports optimal; 0 when it requires them equal.
   *
   * @minimum 0
   */
  relativeGapTolerance: number;
  /**
   * The absolute gap at which the solver also reports optimal, such as
   * CP-SAT's `absolute_gap_limit`; 0 when it requires them equal.
   *
   * @minimum 0
   */
  absoluteGapTolerance: number;
}

/** Infeasibility as the solver reports it: the solver's word, named in `provenance`. */
export interface SolverReportedInfeasibility {
  claim: "infeasible";
  kind: "solver_reported";
}

/**
 * The tool the server used to check a certificate: its identifier, exact
 * version, and the SHA-256 of the program as the server ran it, so that a
 * client that can obtain the same program can run it again. What a
 * certificate must show is set by its kind, not by this tool: any complete
 * method can check it.
 */
export interface Checker {
  /** The tool, under its author's prefix. */
  id: VendorId;
  /**
   * The tool's exact version.
   *
   * @minLength 1
   */
  version: string;
  /** The SHA-256 of the tool's program, its exact bytes as the server ran it. */
  digest: Digest;
}

/**
 * The constraint instances of a conflict set: together with the definition's
 * rules, which always hold, they cannot all hold for any solution.
 */
export interface ConflictSet {
  /**
   * Instance IDs of hard instances in the applied selection, each with its
   * parameters as applied. An ID that the applied selection does not have,
   * or that names a soft instance, makes the certificate invalid. Empty when
   * the rules alone cannot hold for this input.
   */
  instances: string[];
  /**
   * Whether the set is irreducible: leaving out any one instance leaves
   * instances that a solution can all satisfy.
   */
  minimal: boolean;
}

/**
 * Infeasibility certified by a conflict set. The kind says what must hold:
 * every member is a hard instance of the applied selection; with the
 * definition's rules, the members admit no solution; and, when `minimal`,
 * leaving out any one member admits one. Any complete method can check it.
 * A server returns it only when its capability lists `conflict_set` in
 * `certificateKinds`.
 */
export interface ConflictSetInfeasibility {
  claim: "infeasible";
  kind: "conflict_set";
  checker: Checker;
  data: ConflictSet;
}

/**
 * An optimality certificate of a kind Core does not define, such as a proof
 * log, under its author's prefix. The kind is carried by an extension, which
 * defines `data`'s form, what it must show and how a checker checks it. A
 * server returns the kind only when its capability lists it in
 * `certificateKinds`, which it may only when the capability declares that
 * extension. `checker` names the tool the server used to check it.
 */
export interface CheckedOptimality {
  claim: "optimal";
  /** The certificate's kind, under its author's prefix, as the extension that carries it names it. */
  kind: VendorId;
  checker: Checker;
  data: JsonObject;
}

/**
 * An infeasibility certificate of a kind Core does not define, such as a
 * Farkas certificate or a DRAT proof, under its author's prefix. The kind is
 * carried by an extension, which defines `data`'s form, what it must show
 * and how a checker checks it. A server returns the kind only when its
 * capability lists it in `certificateKinds`, which it may only when the
 * capability declares that extension. `checker` names the tool the server
 * used to check it.
 */
export interface CheckedInfeasibility {
  claim: "infeasible";
  /** The certificate's kind, under its author's prefix, as the extension that carries it names it. */
  kind: VendorId;
  checker: Checker;
  data: JsonObject;
}

/** Why a result is `optimal`: the solver's report, or a certificate of a named kind. */
export type OptimalityProof = SolverReportedOptimality | CheckedOptimality;

/** Why a result is `infeasible`: the solver's report, or a certificate of a named kind. */
export type InfeasibilityProof = SolverReportedInfeasibility | ConflictSetInfeasibility | CheckedInfeasibility;

/**
 * Digests that tie a result to exactly what was solved: the SHA-256 of the
 * RFC 8785 form of the request's input as received, and of the applied
 * selection. The definition's own fingerprint is the result's
 * `problemDefinition.digest`. Two results with equal fingerprints and digest
 * answer the same problem when neither server fetched data, or when the data
 * each result reports it fetched is equal.
 */
export interface Fingerprints {
  /**
   * The SHA-256 of the RFC 8785 form of the request's `input` as the server
   * received it, after resolving a document reference and before adding any
   * data it fetches.
   */
  input: Digest;
  /**
   * The SHA-256 of the RFC 8785 form of the result's `appliedSelection`,
   * with defaults filled in, its objectives ordered by `id` and its
   * constraint instances by `instanceId`, each compared as UTF-16 code units
   * as RFC 8785 sorts member names; null when `appliedSelection` is null.
   */
  selection: Digest | null;
}

/** Which software produced a result, and how it was run. */
export interface Provenance {
  /** The OCP server software. */
  implementation: Implementation;
  /** The solver the implementation used. */
  solver: Implementation;
  /** @minLength 1 */
  solveId: string;
  /**
   * The solve parameters the server used, with its defaults filled in, and
   * any fixed setting that can change the answer, such as a seed or a number
   * of workers.
   */
  solveParameters: JsonObject;
  /** What the result does not cover or guarantee. */
  limitations: Text[];
  /** The digests of the input and the applied selection the result is about. */
  fingerprints: Fingerprints;
}

/* ----------------------------------------------------------------------------
 * Get capability
 * ------------------------------------------------------------------------- */

/**
 * An objective the server optimizes when it is selected. A number the server
 * only computes is a metric, not an objective.
 */
export interface ObjectiveDeclaration {
  /**
   * The objective's ID: the Problem Definition's, or a `VendorId` for the server's own.
   *
   * @minLength 1
   * @pattern ^([^/]+|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** `minimize` or `maximize`. */
  direction: "minimize" | "maximize";
  /**
   * A standalone JSON Schema for the objective's parameters. It may accept fewer
   * values than the Problem Definition, but its defaults are the definition's.
   * One that accepts only the empty object when it has none.
   */
  parametersSchema: JsonObject | boolean;
  /**
   * Only on the server's own objectives, whose IDs are vendor-prefixed.
   *
   * @minLength 1
   */
  definition?: string;
  /** The objective's unit. */
  unit: Unit;
}

/**
 * A constraint the server offers. Every feasible solution satisfies a hard
 * instance, however the server keeps it; a soft instance's penalty, times its
 * weight, is part of what the server minimizes.
 */
export interface ConstraintDeclaration {
  /**
   * The constraint's ID: the Problem Definition's, or a `VendorId` for the server's own.
   *
   * @minLength 1
   * @pattern ^([^/]+|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /**
   * The hardness a client may choose: `hard`, `soft` or both.
   *
   * @minItems 1
   */
  supportedHardness: ("hard" | "soft")[];
  /**
   * Whether the client chooses a soft instance's weight. When false, the
   * capability's `selectionSchema` accepts one weight only, which the client
   * sends.
   */
  weighted: boolean;
  /** Whether the constraint can be selected more than once, as several instances. */
  multipleInstances: boolean;
  /**
   * A standalone JSON Schema for the constraint's parameters. It may accept fewer
   * values than the Problem Definition, but its defaults are the definition's.
   * One that accepts only the empty object when it has none.
   */
  parametersSchema: JsonObject | boolean;
  /**
   * Only on the server's own constraints, whose IDs are vendor-prefixed.
   *
   * @minLength 1
   */
  definition?: string;
  /** The unit of the constraint's violation. */
  unit: Unit;
}

/** A metric of the server's own, which results may report beside the definition's metrics. */
export interface MetricDeclaration {
  /** The metric's ID, under the server's prefix. */
  id: VendorId;
  /** @minLength 1 */
  definition: string;
  /** The metric's unit. */
  unit: Unit;
}

/**
 * The time limits a server accepts. A budget outside them is an issue,
 * `UNSUPPORTED_SELECTION` at `/budget/timeLimitMs`, in the result; it is never
 * adjusted.
 */
export interface BudgetBounds {
  /**
   * @TJS-type integer
   * @minimum 1
   */
  minTimeLimitMs?: number;
  /**
   * @TJS-type integer
   * @minimum 1
   */
  maxTimeLimitMs?: number;
}

/**
 * The largest request and response a server handles on each network binding
 * it serves. A server lists every network binding it serves.
 */
export interface SizeLimits {
  /** Over the HTTP binding: the request and response bodies. */
  http?: BindingSizeLimits;
  /** Over the MCP binding: the tool call's arguments and its structured content. */
  mcp?: BindingSizeLimits;
}

/**
 * The size limits of one binding, in bytes. Every server accepts requests of
 * at least 128 KiB and can send responses of at least 1 MiB.
 */
export interface BindingSizeLimits {
  /**
   * The largest request the server accepts. A larger one is rejected with
   * `LIMIT_EXCEEDED`, unread.
   *
   * @TJS-type integer
   * @minimum 131072
   * @maximum 9007199254740991
   */
  maxRequestBytes: number;
  /**
   * The largest response the server sends. An answer that would be larger is
   * replaced by a `Failure` with `LIMIT_EXCEEDED`.
   *
   * @TJS-type integer
   * @minimum 1048576
   * @maximum 9007199254740991
   */
  maxResponseBytes: number;
}

/** A value the server accepts for an open enum in the input. */
export interface OpenEnumValue {
  /**
   * The value.
   *
   * @minLength 1
   */
  value: string;
  /**
   * Only for a value the Problem Definition does not list; such a value is
   * vendor-prefixed.
   *
   * @minLength 1
   */
  definition?: string;
}

/**
 * The values a server accepts for one open enum: a field whose known values
 * the Problem Definition lists, while servers may accept others.
 */
export interface OpenEnum {
  /**
   * A JSON Pointer to the field in the input; `-` stands for every array item.
   *
   * @minLength 1
   */
  field: string;
  /** @minItems 1 */
  values: OpenEnumValue[];
}

/**
 * One key of data in the input's vendor data slots that a vendor's own
 * objectives and constraints read: in a capability, the server's own keys; in
 * a definition, the keys of its pinned vendor parts.
 */
export interface VendorDataDeclaration {
  /** The key, under its reader's prefix. */
  key: VendorId;
  /**
   * A JSON Pointer to the input objects whose `vendorData` slot carries the
   * key; `-` stands for every array item, such as `/vehicles/-`, and the empty
   * string for the input itself.
   */
  at: string;
  /** @minLength 1 */
  definition: string;
  /**
   * A standalone JSON Schema for the key's value. It applies only when one of
   * `readBy` is selected; otherwise the value is opaque vendor data.
   */
  schema: JsonObject | boolean;
  /**
   * The objectives and constraints that read the key: in a capability, the
   * server's own; in a definition, the vendor part that declares it. Data
   * under the key changes nothing unless one of them is selected.
   *
   * @minItems 1
   */
  readBy: VendorId[];
  /** Whether the key must be present at every object `at` names when one of `readBy` is selected. */
  requiredWhenRead: boolean;
}

/**
 * The vendor data slot of an object in a Problem Definition's input: each
 * key is a `VendorId` and belongs to the server or vendor part that declares
 * it. A key is read, and its schema applies, only when one of the objectives
 * or constraints that read it is selected; otherwise it changes nothing.
 *
 * @propertyNames {"pattern": "^[a-z]([a-z0-9-]*[a-z0-9])?(\\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$"}
 */
export type VendorData = { [key: string]: unknown };

/**
 * The Problem Definition the server implements: its ID and version, its
 * schemas and its lock, served by the server, and its digest. A receiver uses
 * them as given and does not fetch anything.
 */
export interface ServedProblemDefinition {
  /**
   * The Problem Definition's ID.
   *
   * @minLength 1
   */
  id: string;
  /**
   * Its version.
   *
   * @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$
   */
  version: string;
  /**
   * The definition's digest: the SHA-256 of its lock's RFC 8785 form; for a
   * version published whole before the first release, without a lock, of its
   * `definition.json` exactly as published.
   */
  digest: Digest;
  /**
   * The definition's lock: the assembler, the base and the parts it pins,
   * each by version and digest, and its combination cases. Null only for a
   * version published whole before the first release, without a lock; every other version
   * is built from one.
   */
  lock: ProblemDefinitionLock | null;
  /** The definition's input schema, as it is. */
  inputSchema: JsonObject | boolean;
  /** The definition's solution schema, as it is. */
  solutionSchema: JsonObject | boolean;
}

/**
 * Asks a server what it offers.
 *
 * @example Get the capability
 * {@includeCode ./examples/GetCapabilityRequest/get-capability.json}
 */
export interface GetCapabilityRequest {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "GetCapabilityRequest";
  /**
   * Which served Problem Definition version to describe, for a server that
   * serves several; without it, the first one `problemDefinitions` lists.
   */
  problemDefinition?: Reference;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/**
 * What a server declares about itself: its capability.
 *
 * @example A routing.vehicles server
 * {@includeCode ./examples/GetCapabilityResult/routing-vehicles-server.json}
 */
export interface GetCapabilityResult {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "GetCapabilityResult";
  /** The server software and its version; recorded, not used for compatibility. */
  serverInfo: Implementation;
  /**
   * Every Problem Definition version the server serves, each with its digest
   * and its lock. A server describes one of them at a time: the one asked
   * for, or the first.
   *
   * @minItems 1
   */
  problemDefinitions: ServedProblemDefinitionVersion[];
  /**
   * The Problem Definition version this capability describes, with its
   * schemas, its digest and its lock. Everything below is about this version.
   */
  problemDefinition: ServedProblemDefinition;
  /**
   * The objectives a client can select.
   *
   * @minItems 1
   */
  objectives: ObjectiveDeclaration[];
  /** The constraints a client can select. */
  constraints: ConstraintDeclaration[];
  /**
   * The combined objective forms this server computes for the described
   * definition, among those the definition offers: `weighted_sum`, used for a
   * selection without ranks, and `lexicographic`, used for one with ranks. A
   * server that does not list `lexicographic` refuses ranks with
   * `UNSUPPORTED_SELECTION`.
   *
   * @minItems 1
   */
  combinedObjectiveForms: CombinedObjectiveForm[];
  /**
   * The certificate kinds this server may return as a proof: Core's
   * `conflict_set` when it returns conflict sets, and a vendor's kind only
   * when an extension the capability declares carries it. Empty for a server
   * that returns only its solver's reports, `solver_reported`, which is not a
   * certificate and is always allowed. A server never returns a certificate
   * of a kind it does not list.
   *
   * @uniqueItems true
   */
  certificateKinds: CertificateKind[];
  /**
   * The server's own metrics. Results report every metric the Problem
   * Definition defines, so those are not listed here.
   */
  metrics: MetricDeclaration[];
  /** The values the server accepts for each open enum in the input. */
  openEnums: OpenEnum[];
  /**
   * The server's own data in the input's vendor data slots: each key, where it
   * goes, its schema and which of the server's own objectives and constraints
   * read it. Data under a key is read only when one of them is selected.
   */
  vendorData: VendorDataDeclaration[];
  /**
   * A standalone JSON Schema for the selections the server accepts, such as
   * `minItems: 1` on `objectives` for a server that needs an objective.
   */
  selectionSchema: JsonObject | boolean;
  /**
   * A complete selection, in the form a request takes, that the client can
   * copy and send. Nothing is filled in from it: a request carries its own
   * selection.
   */
  suggestedSelection: Selection;
  /**
   * A standalone JSON Schema for `solveParameters`: settings that change how
   * the server searches, never what results mean.
   */
  solveParametersSchema: JsonObject | boolean;
  /**
   * Whether the same solve request, sent again, gets the same solution
   * whenever the search ends before its time limit.
   */
  repeatable: boolean;
  /** The time limits the server accepts; a budget outside them is an issue in the result. */
  budget: BudgetBounds;
  /**
   * The largest request and response the server handles on each network
   * binding it serves; a larger request is rejected.
   */
  sizeLimits: SizeLimits;
  /**
   * Whether a solve request may run as a `SolveJob`: `forbidden` (answered
   * directly only), `optional` (the client chooses) or `required` (jobs only).
   * The values follow MCP's `execution.taskSupport`.
   */
  jobSupport: JobSupport;
  /** How the server keeps solve jobs; null when `jobSupport` is `forbidden`. */
  jobs: JobPolicy | null;
  /**
   * Notes for people on what the server does not do or guarantee. No rule
   * depends on them: whatever a client acts on is a typed field.
   */
  limitations: Text[];
  /** The extensions the server supports, with any settings in `value`. */
  extensions?: Extensions;
}

/**
 * A kind of certificate: Core's `conflict_set`, or a vendor's kind, a
 * `VendorId`, that an extension carries.
 *
 * @pattern ^(conflict_set|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
 */
export type CertificateKind = string;

/** Whether a solve request may run as a solve job. */
export type JobSupport = "forbidden" | "optional" | "required";

/** How a server keeps solve jobs. */
export interface JobPolicy {
  /**
   * Who can read or cancel a job: only the caller that created it (`caller`,
   * when the binding identifies callers), or anyone who holds its job ID
   * (`anyone_with_job_id`, when it does not; job IDs are then unguessable).
   */
  access: "caller" | "anyone_with_job_id";
  /**
   * How long the server keeps a job after it is done, in seconds, at least.
   *
   * @TJS-type integer
   * @minimum 1
   */
  retentionSeconds: number;
  /**
   * The most unfinished jobs one caller may have; null for no limit. A job
   * request beyond it gets `LIMIT_EXCEEDED`.
   *
   * @TJS-type ["integer", "null"]
   * @minimum 1
   */
  maxUnfinishedPerCaller: number | null;
  /** Whether unfinished jobs survive a restart of the server. When false, a job cut off by a restart ends `done` with a `Failure`. */
  keptAcrossRestart: boolean;
}

/* ----------------------------------------------------------------------------
 * Get input schema
 * ------------------------------------------------------------------------- */

/**
 * Asks which input this server needs for a selection.
 *
 * @example The server's suggested selection
 * {@includeCode ./examples/GetInputSchemaRequest/suggested-selection.json}
 *
 * @example An objective the server does not offer
 * {@includeCode ./examples/GetInputSchemaRequest/objective-not-offered.json}
 */
export interface GetInputSchemaRequest {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "GetInputSchemaRequest";
  /** The Problem Definition, as the server's capability names it. */
  problemDefinition: Reference;
  /** The objectives the client plans to select. */
  objectives: ObjectiveSelection[];
  /** The constraint instances the client plans to select. */
  constraints: ConstraintSelection[];
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** A field the selection needs. */
export interface RequiredField {
  /**
   * A JSON Pointer into the request: an input field, such as
   * `/input/visits/-/serviceDurationSeconds`, or a selection field, such as
   * `/objectives/0/parameters/scale`.
   *
   * @minLength 1
   */
  path: string;
  /** @minLength 1 */
  reason: string;
  /** Null for a field without a unit, such as an identifier. */
  unit: Unit | null;
}

/** A field worth sending for the selection, though it may be left out. */
export interface RecommendedField extends RequiredField {
  /**
   * The value used when the field is left out, as the Problem Definition
   * states; null when leaving it out turns off what it is for.
   */
  default: unknown;
}

interface GetInputSchemaResultBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "GetInputSchemaResult";
  /** The Problem Definition version the server applied, with its digest: the served version that matches the request's. */
  problemDefinition: ProblemDefinitionVersion;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** The server accepts the selection and states the input it needs. */
export interface ValidGetInputSchemaResult extends GetInputSchemaResultBase {
  /** Whether the server accepts the selection. */
  valid: true;
  /** The selection the server will apply, with the definition's parameter defaults filled in; null when it does not accept it. */
  appliedSelection: AppliedSelection;
  /** A standalone JSON Schema for the input this server accepts for that selection: the Problem Definition's, with the fields the selection requires made required, and narrowed where the server accepts fewer values; null when it does not accept the selection. */
  inputSchema: JsonObject | boolean;
  /** Each field the selection needs, with why and in which unit. */
  requiredFields: RequiredField[];
  /** Fields worth sending, with what is used when they are left out. */
  recommendedFields: RecommendedField[];
  /**
   * Why the server does not accept the selection. Empty when it does.
   *
   * @maxItems 0
   */
  issues: Issue[];
}

/** The server does not accept the selection: `issues` say where. */
export interface InvalidGetInputSchemaResult extends GetInputSchemaResultBase {
  /** Whether the server accepts the selection. */
  valid: false;
  /** The selection the server will apply, with the definition's parameter defaults filled in; null when it does not accept it. */
  appliedSelection: null;
  /** A standalone JSON Schema for the input this server accepts for that selection: the Problem Definition's, with the fields the selection requires made required, and narrowed where the server accepts fewer values; null when it does not accept the selection. */
  inputSchema: null;
  /**
   * Each field the selection needs, with why and in which unit.
   *
   * @maxItems 0
   */
  requiredFields: RequiredField[];
  /**
   * Fields worth sending, with what is used when they are left out.
   *
   * @maxItems 0
   */
  recommendedFields: RecommendedField[];
  /**
   * Why the server does not accept the selection. Empty when it does.
   *
   * @minItems 1
   */
  issues: Issue[];
}

/**
 * The input this server needs for a selection, or why it does not accept the
 * selection.
 *
 * @example The suggested selection
 * {@includeCode ./examples/GetInputSchemaResult/suggested-selection.json}
 *
 * @example An objective the server does not offer
 * {@includeCode ./examples/GetInputSchemaResult/objective-not-offered.json}
 */
export type GetInputSchemaResult = ValidGetInputSchemaResult | InvalidGetInputSchemaResult;

/* ----------------------------------------------------------------------------
 * Validate, solve and evaluate
 * ------------------------------------------------------------------------- */

/** The fields that validate, solve and evaluate share. */
interface ProblemFieldsBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  /** The Problem Definition, as the server's capability names it. The input follows it. */
  problemDefinition: Reference;
  /** The problem's data, in the form the Problem Definition's input schema gives. */
  input: JsonObject;
  /** The selected objectives, each with its weight and parameters. May be empty. */
  objectives: ObjectiveSelection[];
  /** The selected constraint instances, each hard or soft. */
  constraints: ConstraintSelection[];
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/**
 * One problem to solve.
 *
 * @example Two vans, four visits
 * {@includeCode ./examples/SolveRequest/two-vans-four-visits.json}
 *
 * @example A time limit above the server's maximum
 * {@includeCode ./examples/SolveRequest/time-limit-over-budget.json}
 *
 * @example A visit missing from the matrices
 * {@includeCode ./examples/SolveRequest/visit-missing-from-matrix.json}
 *
 * @example One constraint selected twice
 * {@includeCode ./examples/SolveRequest/duplicate-instance-id.json}
 */
export interface SolveRequest extends ProblemFieldsBase {
  kind: "SolveRequest";
  /**
   * Chosen by the client; names this one solve. A solve ID always stands for
   * the same request: a re-run is a new solve with a new ID.
   *
   * @minLength 1
   */
  solveId: string;
  /** Settings for the server's search, in the form its `solveParametersSchema` gives; `{}` for none. */
  solveParameters: JsonObject;
  /** The requested upper limit on the server's search. */
  budget: Budget;
}

/**
 * A solve request to check without solving it.
 *
 * @example Two vans, four visits
 * {@includeCode ./examples/ValidateRequest/two-vans-four-visits.json}
 *
 * @example A visit missing from the matrices
 * {@includeCode ./examples/ValidateRequest/visit-missing-from-matrix.json}
 */
export interface ValidateRequest extends ProblemFieldsBase {
  kind: "ValidateRequest";
  /**
   * Chosen by the client; names this one solve. A solve ID always stands for
   * the same request: a re-run is a new solve with a new ID.
   *
   * @minLength 1
   */
  solveId: string;
  /** Settings for the server's search, in the form its `solveParametersSchema` gives; `{}` for none. */
  solveParameters: JsonObject;
  /** The requested upper limit on the server's search. */
  budget: Budget;
}

/**
 * A solution to measure against a problem. Nothing is solved.
 *
 * @example A plan that overloads one van
 * {@includeCode ./examples/EvaluateRequest/overloaded-van.json}
 *
 * @example A plan that serves one visit twice
 * {@includeCode ./examples/EvaluateRequest/visit-served-twice.json}
 */
export interface EvaluateRequest extends ProblemFieldsBase {
  kind: "EvaluateRequest";
  /**
   * The solve whose solution is measured, when there is one. A plan made
   * another way, such as by hand, has none.
   *
   * @minLength 1
   */
  solveId?: string;
  /** The solution, in the form the Problem Definition's solution schema gives. */
  solution: JsonObject;
}

/** The time a client gives a solve. */
export interface Budget {
  /**
   * The requested upper limit on the server's search, in milliseconds. It
   * bounds the search only, not the whole call: checking the request, the
   * reference Evaluator and sending the answer come on top.
   *
   * @TJS-type integer
   * @minimum 1
   * @maximum 2147483647
   */
  timeLimitMs: number;
}

interface ValidateResultBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "ValidateResult";
  /**
   * The solve ID of the request.
   *
   * @minLength 1
   */
  solveId: string;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** The request is valid. Nothing was solved. */
export interface ValidValidateResult extends ValidateResultBase {
  /** Whether the request is valid. */
  valid: true;
  /**
   * Each problem found. Empty when `valid` is true, and not empty when it is false.
   *
   * @maxItems 0
   */
  issues: Issue[];
}

/** The request is not valid; `issues` lists each problem. */
export interface InvalidValidateResult extends ValidateResultBase {
  /** Whether the request is valid. */
  valid: false;
  /**
   * Each problem found. Empty when `valid` is true, and not empty when it is false.
   *
   * @minItems 1
   */
  issues: Issue[];
}

/**
 * Whether a request is valid, without solving it.
 *
 * @example A valid request
 * {@includeCode ./examples/ValidateResult/valid-request.json}
 *
 * @example A visit missing from the matrices
 * {@includeCode ./examples/ValidateResult/visit-missing-from-matrix.json}
 */
export type ValidateResult = ValidValidateResult | InvalidValidateResult;

/**
 * Why the search stopped. `search_limit`: a limit other than the time budget,
 * such as iterations, nodes, solutions found or no improvement, set by a solve
 * parameter or the server; its value is in `provenance.solveParameters`.
 */
export type Termination = "completed" | "time_limit" | "search_limit" | "cancelled" | "search_exhausted";

interface SolveResultBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "SolveResult";
  /**
   * The solve ID of the request.
   *
   * @minLength 1
   */
  solveId: string;
  /** The Problem Definition version the server applied, with its digest: the served version that matches the request's. */
  problemDefinition: ProblemDefinitionVersion;
  /** The selection the server applied, with the definition's parameter defaults filled in; null when the request has issues. */
  appliedSelection: AppliedSelection | null;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   */
  issues: Issue[];
  /**
   * Every metric the Problem Definition defines, measured on the solution as
   * returned, and any of the server's own metrics. Empty without a solution.
   */
  metrics: Metric[];
  /** One evaluation per constraint instance in the applied selection. Empty without a solution. */
  constraints: ConstraintEvaluation[];
  /**
   * The best bound the solver proved on the combined objective, if it proved
   * one: no solution has a lower combined objective, the one returned
   * included. Under `lexicographic`, a list with one item per rank used,
   * possibly only the first: item i is of the i-th rank used, in increasing
   * order, and bounds it among the plans that equal the result's list on
   * every earlier item.
   */
  objectiveBound: ObjectiveValue | null;
  /** The software that produced the result, and the solve parameters it used. */
  provenance: Provenance;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** A solution that satisfies the problem's hard constraints; not a claim of optimality. */
export interface FeasibleSolveResult extends SolveResultBase {
  /** The selection the server applied, with the definition's parameter defaults filled in. */
  appliedSelection: AppliedSelection;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   *
   * @maxItems 0
   */
  issues: Issue[];
  /** `feasible`, `optimal`, `infeasible` or `unknown`. */
  status: "feasible";
  /** Why the search stopped. */
  termination: Termination;
  /** The solution, in the form of the Problem Definition's solution schema, or as an extension the request used says; null for `infeasible` and `unknown` without a best plan. */
  solution: JsonObject;
  /** The combined objective of the solution as returned, as the Problem Definition computes it; null without a solution, or when a selected objective's metric has no value for it. */
  combinedObjective: ObjectiveValue | null;
  /** Why `optimal` or `infeasible` holds: the report of the solver named in `provenance`, or a certificate a named checker can check. Null for `feasible` and `unknown`. */
  proof: null;
}

/** A feasible solution that is optimal, as a proof states. */
export interface OptimalSolveResult extends SolveResultBase {
  /** The selection the server applied, with the definition's parameter defaults filled in. */
  appliedSelection: AppliedSelection;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   *
   * @maxItems 0
   */
  issues: Issue[];
  /** `feasible`, `optimal`, `infeasible` or `unknown`. */
  status: "optimal";
  /** Why the search stopped. */
  termination: "completed" | "search_exhausted";
  /** The solution, in the form of the Problem Definition's solution schema, or as an extension the request used says; null for `infeasible` and `unknown` without a best plan. */
  solution: JsonObject;
  /** The combined objective of the solution as returned, as the Problem Definition computes it: never null, since a solution whose combined objective is null cannot be shown optimal. */
  combinedObjective: ObjectiveValue;
  /** Why `optimal` or `infeasible` holds: the report of the solver named in `provenance`, or a certificate a named checker can check. Null for `feasible` and `unknown`. */
  proof: OptimalityProof;
}

/**
 * No feasible solution exists, as a proof states. It may carry the best plan
 * the server found: a plan that keeps every rule, whose constraint evaluations
 * show each hard instance it breaks.
 */
export interface InfeasibleSolveResult extends SolveResultBase {
  /** The selection the server applied, with the definition's parameter defaults filled in. */
  appliedSelection: AppliedSelection;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   *
   * @maxItems 0
   */
  issues: Issue[];
  /** `feasible`, `optimal`, `infeasible` or `unknown`. */
  status: "infeasible";
  /** Why the search stopped. */
  termination: "completed" | "search_exhausted";
  /** The solution, in the form of the Problem Definition's solution schema, or as an extension the request used says; null for `infeasible` and `unknown` without a best plan. */
  solution: JsonObject | null;
  /** The combined objective of the solution as returned, as the Problem Definition computes it; null without a solution, or when a selected objective's metric has no value for it. */
  combinedObjective: ObjectiveValue | null;
  /** Why `optimal` or `infeasible` holds: the report of the solver named in `provenance`, or a certificate a named checker can check. Null for `feasible` and `unknown`. */
  proof: InfeasibilityProof;
}

/**
 * Neither a feasible solution nor impossibility was established. It may carry
 * the best plan the server found: a plan that keeps every rule, whose
 * constraint evaluations show each hard instance it breaks.
 */
export interface UnknownSolveResult extends SolveResultBase {
  /** The selection the server applied, with the definition's parameter defaults filled in. */
  appliedSelection: AppliedSelection;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   *
   * @maxItems 0
   */
  issues: Issue[];
  /** `feasible`, `optimal`, `infeasible` or `unknown`. */
  status: "unknown";
  /** Why the search stopped. */
  termination: Termination;
  /** The solution, in the form of the Problem Definition's solution schema, or as an extension the request used says; null for `infeasible` and `unknown` without a best plan. */
  solution: JsonObject | null;
  /** The combined objective of the solution as returned, as the Problem Definition computes it; null without a solution, or when a selected objective's metric has no value for it. */
  combinedObjective: ObjectiveValue | null;
  /** Why `optimal` or `infeasible` holds: the report of the solver named in `provenance`, or a certificate a named checker can check. Null for `feasible` and `unknown`. */
  proof: null;
}

/**
 * Nothing was solved, because the request's input or selection has issues:
 * the same issues validate reports.
 */
export interface InvalidRequestSolveResult extends SolveResultBase {
  /** `feasible`, `optimal`, `infeasible` or `unknown`. */
  status: "unknown";
  /** Why the search stopped. */
  termination: "invalid_request";
  /** The selection the server applied, with the definition's parameter defaults filled in; null when the request has issues. */
  appliedSelection: null;
  /**
   * What is wrong with the request's input or selection, so that nothing was
   * solved. Empty unless the termination is `invalid_request`.
   *
   * @minItems 1
   */
  issues: Issue[];
  /**
   * Every metric the Problem Definition defines, measured on the solution as
   * returned, and any of the server's own metrics. Empty without a solution.
   *
   * @maxItems 0
   */
  metrics: Metric[];
  /**
   * One evaluation per constraint instance in the applied selection. Empty without a solution.
   *
   * @maxItems 0
   */
  constraints: ConstraintEvaluation[];
  /** The best bound the solver proved on the combined objective, if it proved one: no solution has a lower combined objective. */
  objectiveBound: null;
  /** The solution, in the form of the Problem Definition's solution schema, or as an extension the request used says; null for `infeasible` and `unknown` without a best plan. */
  solution: null;
  /** The combined objective of the solution as returned, as the Problem Definition computes it; null without a solution, or when a selected objective's metric has no value for it. */
  combinedObjective: null;
  /** Why `optimal` or `infeasible` holds: the report of the solver named in `provenance`, or a certificate a named checker can check. Null for `feasible` and `unknown`. */
  proof: null;
}

/**
 * The outcome of solving a request.
 *
 * @example A feasible plan of two routes
 * {@includeCode ./examples/SolveResult/feasible-two-routes.json}
 *
 * @example A visit missing from the matrices
 * {@includeCode ./examples/SolveResult/visit-missing-from-matrix.json}
 *
 * @example A time limit above the server's maximum
 * {@includeCode ./examples/SolveResult/time-limit-over-budget.json}
 *
 * @example Two constraint instances with one ID
 * {@includeCode ./examples/SolveResult/duplicate-instance-id.json}
 *
 * @example Infeasible, with a conflict set a named checker can check
 * {@includeCode ./examples/SolveResult/infeasible-conflict-set.json}
 */
export type SolveResult = FeasibleSolveResult | OptimalSolveResult | InfeasibleSolveResult | UnknownSolveResult | InvalidRequestSolveResult;

interface EvaluateResultBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "EvaluateResult";
  /** The request's `solveId`; null when the request has none. */
  solveId: Text | null;
  /** The Problem Definition version the server applied, with its digest: the served version that matches the request's. */
  problemDefinition: ProblemDefinitionVersion;
  /**
   * The selection the server applied, with the definition's parameter
   * defaults filled in; null when the request's input or selection has issues.
   */
  appliedSelection: AppliedSelection | null;
  /** The software that computed the evaluation. */
  evaluator: Implementation;
  /** What the evaluation does not cover. */
  limitations: Text[];
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/**
 * The solution is valid: measured against the selection. Broken hard
 * constraints are reported as violations; they do not make it invalid.
 */
export interface ValidEvaluateResult extends EvaluateResultBase {
  /** Whether the request is valid and its solution keeps every rule of the Problem Definition. */
  valid: true;
  /** The selection the server applied, with the definition's parameter defaults filled in. */
  appliedSelection: AppliedSelection;
  /** The combined objective of the solution; null when it is not valid, or when a selected objective's metric has no value for it. */
  combinedObjective: ObjectiveValue | null;
  /** Every metric the Problem Definition defines, measured on the solution. Empty when the solution is not valid. */
  metrics: Metric[];
  /** One evaluation per selected constraint instance. Empty when the solution is not valid. */
  constraints: ConstraintEvaluation[];
  /**
   * Each problem found: in the input, the selection or the solution, or a broken rule, with the place. Empty when valid.
   *
   * @maxItems 0
   */
  issues: Issue[];
}

/**
 * Nothing is measured: the request's input or selection has issues, the
 * solution does not have the solution schema's shape, or it breaks a rule of
 * the Problem Definition. `issues` say where.
 */
export interface InvalidEvaluateResult extends EvaluateResultBase {
  /** Whether the request is valid and its solution keeps every rule of the Problem Definition. */
  valid: false;
  /** The combined objective of the solution; null when it is not valid, or when a selected objective's metric has no value for it. */
  combinedObjective: null;
  /**
   * Every metric the Problem Definition defines, measured on the solution. Empty when the solution is not valid.
   *
   * @maxItems 0
   */
  metrics: Metric[];
  /**
   * One evaluation per selected constraint instance. Empty when the solution is not valid.
   *
   * @maxItems 0
   */
  constraints: ConstraintEvaluation[];
  /**
   * Each problem found: in the input, the selection or the solution, or a broken rule, with the place. Empty when valid.
   *
   * @minItems 1
   */
  issues: Issue[];
}

/**
 * A solution measured against a problem. Nothing is solved.
 *
 * @example A broken hard constraint
 * {@includeCode ./examples/EvaluateResult/capacity-exceeded.json}
 *
 * @example A broken validity rule
 * {@includeCode ./examples/EvaluateResult/visit-served-twice.json}
 */
export type EvaluateResult = ValidEvaluateResult | InvalidEvaluateResult;

/**
 * An error returned instead of the expected message.
 *
 * @example A request larger than the server accepts
 * {@includeCode ./examples/Failure/request-over-size-limit.json}
 */
export interface Failure {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "Failure";
  /**
   * The solve ID of the request, or null when the request carries none (get
   * capability, get input schema, get job, cancel job) or the server could not
   * read one from it (a body over the size limit, a body that is not JSON, a
   * message without a valid `solveId`).
   */
  solveId: Text | null;
  /** What went wrong. */
  error: FailureError;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** What went wrong: an error code, a message, whether trying again could succeed, and the issues behind it. */
export interface FailureError {
  /**
   * The error code (see the base protocol's error codes).
   *
   * @pattern ^[A-Z][A-Z0-9_]*$
   */
  code: string;
  /**
   * A message for people. It never exposes internal secrets or tracebacks.
   *
   * @minLength 1
   */
  message: string;
  /** Whether sending the same call again could succeed. Not an instruction to retry. */
  retryable: boolean;
  /** Detail: each field at fault, with a code and a message. */
  issues: Issue[];
  /**
   * With `VERSION_MISMATCH` on the protocol version only: every protocol
   * version the server supports, so the client can send one of them.
   */
  supportedProtocolVersions?: string[];
}

/* ----------------------------------------------------------------------------
 * Solve jobs
 * ------------------------------------------------------------------------- */

/**
 * Looks up a solve job.
 *
 * @example Look up a job
 * {@includeCode ./examples/GetJobRequest/get-job.json}
 */
export interface GetJobRequest {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "GetJobRequest";
  /**
   * The job, as the server named it.
   *
   * @minLength 1
   */
  jobId: string;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/**
 * Asks the server to cancel a solve job.
 *
 * @example Cancel a job
 * {@includeCode ./examples/CancelJobRequest/cancel-job.json}
 */
export interface CancelJobRequest {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "CancelJobRequest";
  /**
   * The job, as the server named it.
   *
   * @minLength 1
   */
  jobId: string;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

interface SolveJobBase {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "SolveJob";
  /**
   * Chosen by the server, unique among the jobs it keeps. Not a credential.
   * Separate from `solveId`, which the client chooses and may be guessable.
   *
   * @minLength 1
   */
  jobId: string;
  /**
   * The solve the job runs, as named by the client. Sending the same solve
   * again returns this job.
   *
   * @minLength 1
   */
  solveId: string;
  /** Whether the client has asked to cancel the job. */
  cancelRequested: boolean;
  /**
   * When the server created the job (RFC 3339).
   *
   * @format date-time
   */
  createdAt: string;
  /**
   * When the job last changed (RFC 3339).
   *
   * @format date-time
   */
  updatedAt: string;
  /**
   * Until when the server keeps the job and its outcome (RFC 3339).
   *
   * @format date-time
   */
  expiresAt: string;
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/** A solve job that has not finished. It carries no outcome yet. */
export interface PendingSolveJob extends SolveJobBase {
  /** `queued`, `running` or `done`. */
  state: "queued" | "running";
  /** How the solve ended, the `SolveResult` or `Failure` a direct answer would have been; null until the job is `done`. */
  outcome: null;
}

/** A finished solve job and how its solve ended. */
export interface DoneSolveJob extends SolveJobBase {
  /** `queued`, `running` or `done`. */
  state: "done";
  /** How the solve ended, the `SolveResult` or `Failure` a direct answer would have been; null until the job is `done`. */
  outcome: SolveResult | Failure;
}

/**
 * A solve that the server runs in the background and keeps until `expiresAt`.
 *
 * @example A running job
 * {@includeCode ./examples/SolveJob/running.json}
 *
 * @example A finished job
 * {@includeCode ./examples/SolveJob/done.json}
 *
 * @example A running job that the client asked to cancel
 * {@includeCode ./examples/SolveJob/cancel-requested.json}
 */
export type SolveJob = PendingSolveJob | DoneSolveJob;

/* ----------------------------------------------------------------------------
 * Conformance
 * ------------------------------------------------------------------------- */

/** One check a conformance suite ran, and its outcome. */
export interface ConformanceCheck {
  /**
   * The check's identifier within its suite.
   *
   * @minLength 1
   */
  id: string;
  /**
   * What the check tests: the protocol; a Problem Definition's input cases;
   * its evaluation cases; or whether the capability tells the truth.
   */
  layer: "protocol" | "problem_definition_input" | "problem_definition_evaluation" | "capability";
  /** The Problem Definition a definition-layer check is about; null for the other layers. */
  problemDefinition: Reference | null;
  /**
   * For a definition-layer check of a definition with a lock: the base or part
   * whose case it ran.
   */
  package?: PackageReference;
  /** The outcome of the check. */
  status: "PASS" | "FAIL" | "NOT_TESTED" | "NOT_APPLICABLE";
  /** @minLength 1 */
  reason: string;
}

/** An objective, constraint, metric or vendor data key of the server's own, as its capability declares it. */
export interface ServerDeclaredItem {
  /** What the capability declares it as. */
  kind: "objective" | "constraint" | "metric" | "vendorData";
  /** Its ID, under the server's prefix. */
  id: VendorId;
  /** Its meaning, as the server words it; null when the capability gives none. */
  definition: Text | null;
}

/**
 * What a checked server offers beyond a Problem Definition. It is listed so a
 * reader sees it; it changes no check's outcome.
 */
export interface OutsideDefinition {
  /** The Problem Definition the server goes beyond. */
  problemDefinition: Reference;
  /**
   * The server's own objectives, constraints and metrics: declared by the
   * server, not checked against the definition.
   */
  declaredByServer: ServerDeclaredItem[];
}

/**
 * A report of the checks a conformance suite ran against an implementation.
 *
 * @example A transcript check of a routing.vehicles server
 * {@includeCode ./examples/Conformance/routing-transcript.json}
 */
export interface Conformance {
  /** The protocol version, `2026-12-31`. */
  protocolVersion: ProtocolVersion;
  kind: "Conformance";
  /** The implementation that was checked. */
  implementation: Implementation;
  /**
   * The SHA-256 of the exact artifact that was checked, when the suite was
   * given it; a check of a running server, by its address, has none.
   */
  artifact?: Digest;
  /** The conformance suite and its version. */
  suite: Reference;
  /**
   * The Problem Definition versions checked.
   *
   * @minItems 1
   */
  problemDefinitions: Reference[];
  /**
   * Each check that ran, with its layer and outcome.
   *
   * @minItems 1
   */
  checks: ConformanceCheck[];
  /**
   * For each Problem Definition checked, what the server offers beyond it:
   * its own objectives, constraints and metrics. It does not change any
   * check's outcome.
   */
  outsideDefinition?: OutsideDefinition[];
  /** Extensions the message uses, each with its identifier and version. */
  extensions?: Extensions;
}

/* ----------------------------------------------------------------------------
 * Problem definitions: the document format, checked when a definition is
 * written or published, not sent between client and server
 * ------------------------------------------------------------------------- */

/**
 * An input field and when it must be present: always (`required`), or not
 * always (`optional`), with what absence means and the selections that make
 * it required.
 */
export interface InputFieldDefinition {
  /**
   * A JSON Pointer into the input; `-` stands for every array item. It
   * reaches the field's schema through `properties` and `items` alone.
   */
  path: string;
  /** @minLength 1 */
  description: string;
  unit: Unit | null;
  /**
   * Whether every input has it, or only some: `required` exactly when the
   * input schema lists it in its object's `required`.
   */
  presence: "required" | "optional";
  /**
   * For an optional field: the objectives, constraints or open enum values
   * whose selection makes it required.
   */
  requiredBy: string[];
  /**
   * For an optional field: the constraints that make it required only when
   * selected soft, such as a visit's penalty for leaving it unassigned.
   */
  requiredWhenSoft: string[];
  /** For an optional field: what absence means. No server substitutes its own default. */
  whenAbsent: Text | null;
  /** For an array or object field: what an empty value means; null when the schema forbids one. */
  whenEmpty: Text | null;
}

/** A field of the solution: a decision, with its unit. */
export interface SolutionFieldDefinition {
  /** A JSON Pointer into the solution; `-` stands for every array item. */
  path: string;
  /** @minLength 1 */
  description: string;
  unit: Unit | null;
}

/** An issue code the Problem Definition adds to Core's. */
export interface IssueCodeDefinition {
  /**
   * An UPPER_SNAKE_CASE code.
   *
   * @pattern ^[A-Z][A-Z0-9_]*$
   */
  code: string;
  /**
   * When the Evaluator reports it.
   *
   * @minLength 1
   */
  description: string;
}

/** A parameter of an objective, a metric or a constraint: its unit and what absence means. */
export interface ParameterField {
  /**
   * The parameter's name in the parameters object.
   *
   * @minLength 1
   */
  name: string;
  /** @minLength 1 */
  description: string;
  unit: Unit | null;
  /** What absence means, when that is not a constant default in the schema, such as "every vehicle". */
  whenAbsent: Text | null;
}

/**
 * A rule the definition always holds, which the client does not select. A
 * `validity` rule says what makes output a solution of this problem, such as
 * "each visit served at most once"; an `input_data` rule is what an input field
 * means, in force when the client sends it, such as a preassigned vehicle. A
 * solution that breaks either is invalid: it is rejected with issues naming the
 * rule, never measured.
 */
export interface DefinitionRule {
  /** @minLength 1 */
  id: string;
  kind: "validity" | "input_data";
  /** @minLength 1 */
  description: string;
  /**
   * The input fields the rule reads, as JSON Pointers; for an `input_data`
   * rule, the fields that bring it into force.
   */
  fields: string[];
}

/**
 * A number the Evaluator computes from an input, a solution and the metric's
 * own parameters, never from which other objectives or constraints are selected.
 */
export interface MetricDefinition {
  /** @minLength 1 */
  id: string;
  /** @minLength 1 */
  description: string;
  unit: Unit;
  /** A standalone JSON Schema for its parameters, with their defaults; absent when it has none. */
  parametersSchema?: JsonObject | boolean;
  parameterFields?: ParameterField[];
  /** How close a server's value must be to the Evaluator's; the definition's `tolerance` when absent. */
  tolerance?: Tolerance;
  /**
   * In a definition assembled from a lock: the base or the part that defines
   * it, as a case's `package` names one, so that conformance judges it under
   * that name. Absent in a version published whole, and in a base's or a
   * part's own document.
   */
  definedBy?: PackageReference;
}

/** An objective the Problem Definition defines: the metric it optimizes, its direction and its parameters. */
export interface ObjectiveDefinition {
  /** @minLength 1 */
  id: string;
  /** The metric it optimizes. */
  metric: string;
  direction: "minimize" | "maximize";
  /**
   * A standalone JSON Schema for its parameters, with their defaults: `scale`,
   * which the combined objective divides the value by, and its metric's
   * parameters, under the same names, which the metric is measured with. One
   * that accepts only the empty object when it has none.
   */
  parametersSchema: JsonObject | boolean;
  parameterFields: ParameterField[];
  /**
   * In a definition assembled from a lock: the objective part that defines
   * it, as a case's `package` names one, so that conformance judges it under
   * that name. Absent in a version published whole.
   */
  definedBy?: PackageReference;
}

/** A constraint the Problem Definition defines: what it measures, where it is broken, and its penalty when soft. */
export interface ConstraintDefinition {
  /** @minLength 1 */
  id: string;
  /** @minLength 1 */
  description: string;
  /** The unit of its violation, which the Evaluator computes. */
  unit: Unit;
  /** The unit of a soft instance's penalty, when it is not the violation's. */
  penaltyUnit?: Unit;
  /** How close a server's violation must be to the Evaluator's, when not the definition's tolerance. */
  tolerance?: Tolerance;
  /** A standalone JSON Schema for its parameters, such as a limit, with their defaults. */
  parametersSchema: JsonObject | boolean;
  parameterFields: ParameterField[];
  /**
   * What one place where it is broken is, such as "a late stop"; the
   * Evaluator reports each.
   *
   * @minLength 1
   */
  location: string;
  /**
   * A standalone JSON Schema for a location's `detail`, when its locations
   * carry one, such as `{date}` for a coverage row broken on several dates.
   */
  locationDetailSchema?: JsonObject;
  /**
   * The penalty a soft instance's weight multiplies, when it is not the
   * violation itself, such as "the sum of each stop's lateness to the power
   * `exponent`".
   */
  penalty: Text | null;
  /**
   * The violation at or below which the constraint counts as satisfied; 0 for
   * exact, as for integer data.
   *
   * @minimum 0
   */
  satisfiedWithin: number;
  /**
   * In a definition assembled from a lock: the constraint part that defines
   * it, as a case's `package` names one, so that conformance judges it under
   * that name. Absent in a version published whole.
   */
  definedBy?: PackageReference;
}

/**
 * A combined objective form: Core's `weighted_sum` or `lexicographic`;
 * `defined`, the own form of a version published whole; or a vendor's
 * form, a `VendorId`.
 *
 * @pattern ^(weighted_sum|lexicographic|defined|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
 */
export type CombinedObjectiveForm = string;

/**
 * How the selected objectives and soft constraints combine into the one value
 * the server minimizes, which the Evaluator computes. Core defines two forms.
 * `weighted_sum`: the sum of each objective's weight times its value (negated
 * for a maximized objective, divided by its `scale` parameter when it has one)
 * plus each soft instance's weight times its penalty. `lexicographic`: a list
 * with one such sum per rank used, the lowest rank first, each objective's
 * value first grouped into buckets of its resolution, compared item by item. A selection
 * with ranks is combined `lexicographic`, one without ranks `weighted_sum`.
 * Any other form is `defined`, the definition's own, or a vendor's, and
 * `description` states it.
 */
export interface CombinedObjectiveDefinition {
  form: CombinedObjectiveForm;
  /** `ordered_list` when the value is a list compared item by item. */
  value: "number" | "ordered_list";
  /** @minLength 1 */
  description: string;
  tolerance?: Tolerance;
}

/**
 * One of Core's two combined objective forms, as a base's definitions compute
 * it: its description in the base's terms and its agreement tolerance.
 */
export interface CoreCombinedObjectiveDefinition extends CombinedObjectiveDefinition {
  form: "weighted_sum" | "lexicographic";
}

/** An open enum: an input field whose known values the Problem Definition lists, while servers may accept others. */
export interface OpenEnumDefinition {
  /** A JSON Pointer to the field in the input. */
  field: string;
  /** @minItems 1 */
  knownValues: { value: string; description: string }[];
}

/** A file in the definition package, by its path in the package. */
export interface PackageFile {
  /** @minLength 1 */
  path: string;
  digest: Digest;
}

/** A file of cases in a Problem Definition package, with the conformance layer it tests. */
export interface ProblemDefinitionCase extends PackageFile {
  layer: "problem_definition_input" | "problem_definition_evaluation";
}

/**
 * The reference Evaluator: a program in the package, run as `command` in the
 * package's directory. It reads one `EvaluatorRequest` as JSON on standard
 * input and writes one `EvaluatorResponse` as JSON on standard output.
 */
export interface EvaluatorFile extends PackageFile {
  /**
   * The command and its arguments, such as `["python3", "evaluator.py"]`.
   *
   * @minItems 1
   */
  command: string[];
}

/**
 * What the Evaluator reads: an input, an applied selection and, to measure a
 * solution, the solution. Without `solution` it checks only the input and the
 * selection, as validate does. The fields sit as they do in an
 * `EvaluateRequest`, so an issue's path means the same in both.
 */
export interface EvaluatorRequest {
  input: JsonObject;
  objectives: AppliedObjective[];
  constraints: AppliedConstraint[];
  solution?: JsonObject;
}

/** A metric as the Evaluator computes it. */
export interface EvaluatorMetric {
  /** @minLength 1 */
  id: string;
  parameters?: JsonObject;
  value: number | null;
  /** Why the value is null; null when it has a value. */
  reason: string | null;
}

/** A constraint instance as the Evaluator measures it. */
export interface EvaluatorConstraint {
  /** @minLength 1 */
  instanceId: string;
  violation: number | null;
  penalty: number | null;
  locations: ViolationLocation[];
  /** Why the violation is null; null when it has one. */
  reason: string | null;
}

/**
 * What the Evaluator writes. `valid` is false when the input, the selection or
 * the solution breaks the definition's schemas, checks or rules; `issues` then
 * say where, and nothing is measured.
 */
export interface EvaluatorResponse {
  valid: boolean;
  combinedObjective: ObjectiveValue | null;
  metrics: EvaluatorMetric[];
  constraints: EvaluatorConstraint[];
  issues: Issue[];
}

/**
 * One case, as a file in the package: a request to the Evaluator and what it
 * must answer. Input cases have no solution and test validity; their input may
 * break the input schema, and the expected issues then say where. Evaluation
 * cases have a solution and test every number, within the definition's
 * tolerances.
 */
export interface ProblemDefinitionCaseFile {
  kind: "ProblemDefinitionCaseFile";
  /** @minLength 1 */
  name: string;
  layer: "problem_definition_input" | "problem_definition_evaluation";
  /**
   * Where the case comes from, such as a server's test fixture.
   *
   * @minLength 1
   */
  source: string;
  /**
   * For a definition assembled from a lock: the base or part the case belongs
   * to, or the lock for a combination case, so that a conformance report can
   * say which one a server fails.
   */
  package?: PackageReference;
  request: EvaluatorRequest;
  /** Issues are compared by `code`, `path` and `rule`, not by message. */
  expected: ProblemDefinitionCaseExpectation;
}

/**
 * What a case expects: the response the Evaluator must give, and, for a case
 * whose input and selection admit no plan, that statement.
 */
export interface ProblemDefinitionCaseExpectation extends EvaluatorResponse {
  /**
   * Present when the case states that its input and selection admit no plan.
   * It is not part of the Evaluator's response, which is compared without it.
   */
  infeasible?: CaseInfeasibility;
}

/**
 * A case's statement that its input and selection admit no plan: no
 * solution keeps the definition's rules and every hard instance the case
 * selects. A conformance suite then expects `infeasible` from a server for
 * that input and selection, and a feasible plan from a server refutes the
 * case, a defect of the definition.
 *
 * @example scheduling.shifts 0.3.0: two employees cannot cover three days
 * {@includeCode ./examples/CaseInfeasibility/two-employees-three-days.json}
 */
export interface CaseInfeasibility {
  /**
   * Hard instances of the case's selection that admit no solution together
   * with the definition's rules, in the form of a `conflict_set`
   * certificate's `data`. The definition check confirms it by trying every
   * solution of the case's input that the base's module lists, so the input
   * is small enough to try them all. Null when it is not, or for a version
   * published whole, which has no base module, and `reason` then says why.
   */
  conflictSet: ConflictSet | null;
  /**
   * Why the case gives no conflict set, such as the number of solutions its
   * input has; null when it gives one.
   *
   * @minLength 1
   */
  reason: string | null;
}

/**
 * A Problem Definition: what one problem means, as `definition.json` in its
 * package. Its reference Evaluator is the definition; the text only explains
 * it. A definition with a lock is assembled from it: `definition.json`, the
 * Evaluator and the cases are built from the base and parts the lock pins,
 * and published beside the lock. `definition.json` pins every other file of
 * the package by the SHA-256 of its bytes.
 */
export interface ProblemDefinition {
  kind: "ProblemDefinition";
  /**
   * A plain ID for a definition published with the specification;
   * a `VendorId` for any other.
   *
   * @pattern ^([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  /** @minLength 1 */
  title: string;
  /**
   * The lock the definition is assembled from, beside `definition.json`, and
   * its digest, the definition's identity. Absent only for a version
   * published whole before the first release.
   */
  lock?: LockFile;
  inputSchema: JsonObject;
  solutionSchema: JsonObject;
  inputFields: InputFieldDefinition[];
  solutionFields: SolutionFieldDefinition[];
  /** Issue codes the Evaluator may report beyond Core's. */
  issueCodes: IssueCodeDefinition[];
  /** Rules the definition always holds: validity rules and rules input data brings. */
  rules: DefinitionRule[];
  /** @minItems 1 */
  metrics: MetricDefinition[];
  /** @minItems 1 */
  objectives: ObjectiveDefinition[];
  constraints: ConstraintDefinition[];
  /** The combined objective of a selection without ranks. */
  combinedObjective: CombinedObjectiveDefinition;
  /**
   * For a definition assembled from a lock: every combined objective form it
   * offers, Core's `weighted_sum` and `lexicographic`; a selection with ranks
   * is combined `lexicographic`. Absent for a version published whole, which
   * offers `combinedObjective` only.
   */
  combinedObjectiveForms?: CombinedObjectiveDefinition[];
  /**
   * For a definition assembled from a lock: the vendor data keys its pinned
   * vendor parts read. A key's schema applies only when one of its readers is
   * selected, so it is not part of `inputSchema`.
   */
  vendorData?: VendorDataDeclaration[];
  openEnums: OpenEnumDefinition[];
  evaluator: EvaluatorFile;
  /**
   * Input cases (valid and invalid) and evaluation cases with expected results.
   *
   * @minItems 1
   */
  cases: ProblemDefinitionCase[];
  /** How close a server's number must be to the Evaluator's, unless a metric gives its own. */
  tolerance: Tolerance;
}

/* ----------------------------------------------------------------------------
 * Bases, parts and locks: the documents a Problem Definition is built from,
 * checked when they are written or published, not sent between client and
 * server
 * ------------------------------------------------------------------------- */

/** The lock a definition is assembled from: its file and the SHA-256 of its RFC 8785 form. */
export interface LockFile {
  path: "lock.json";
  digest: Digest;
}

/** A base, a part or a lock, by kind, ID and exact version. */
export interface PackageReference {
  /**
   * `base`, `constraint`, `objective`, `lock`, or a part kind under its
   * author's prefix, a `VendorId`.
   *
   * @pattern ^(base|constraint|objective|lock|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  kind: string;
  /** @minLength 1 */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
}

/**
 * The program that implements a base's or a part's share of the Evaluator,
 * by the module interface of its runtime, pinned by the SHA-256 of its bytes.
 */
export interface ModuleFile extends PackageFile {
  /**
   * How the module runs: `python3-stdlib`, a Python 3 module that uses the
   * standard library only, with the interface Problem Definitions' "Modules"
   * section gives. Core's runtimes have plain names, and this is the only one
   * of this protocol version; a runtime a vendor defines would have a name
   * under its prefix, as a part kind does. The field leaves room for others,
   * and a tool refuses a runtime it does not know.
   */
  runtime: "python3-stdlib";
}

/** The base a part is written for, and the versions of it the part works with. */
export interface BaseRange {
  /** @pattern ^([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$ */
  id: string;
  /**
   * A caret range, as npm and Cargo read it, which allows changes that keep
   * the left-most non-zero part (`^1.2.0` is 1.x from 1.2.0; `^0.3.0` is
   * 0.3.x; `^0.0.3` is 0.0.3 only), or one exact version. A caret range takes
   * a pre-release version only when it names a pre-release of the same x.y.z.
   *
   * @pattern ^\^?[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$
   */
  version: string;
}

/** An optional input field a public part adds to its base's input. */
export interface InputAddition {
  /**
   * A JSON Pointer to the field within the base's input, such as
   * `/coverage` or `/employees/-/hourlyCost`; `-` stands for every array item.
   * Its parent is an object of the base's input schema.
   *
   * @minLength 1
   */
  path: string;
  /** The field's JSON Schema, with the vendor data slot on every object in it. */
  schema: JsonObject | boolean;
}

/** A key a vendor part reads from the vendor data slots of its base's input. */
export interface PartVendorData {
  /** The key, under the part's own prefix. */
  key: VendorId;
  /**
   * A JSON Pointer to the input objects whose `vendorData` slot carries the
   * key; `-` stands for every array item, and the empty string for the input
   * itself.
   */
  at: string;
  /** @minLength 1 */
  definition: string;
  /**
   * A standalone JSON Schema for the key's value. It applies only when the
   * part is selected; otherwise the value is opaque vendor data.
   */
  schema: JsonObject | boolean;
  /** Whether the key must be present at every object `at` names when the part is selected. */
  requiredWhenRead: boolean;
}

/**
 * What a part adds to its base's input and which of the base's fields it
 * reads. A public part adds optional fields; a vendor part adds keys to the
 * vendor data slots, under its own prefix. A part never adds a field every
 * input must have, and never names another part's field.
 */
export interface PartInput {
  /** Optional fields the part adds. Empty for a vendor part. */
  fields: InputAddition[];
  /** Vendor data keys the part reads. Empty for a public part. */
  vendorData: PartVendorData[];
  /**
   * The base's optional input fields the part needs whenever it is selected,
   * as JSON Pointers; the assembled definition lists the part in each field's
   * `requiredBy`. A field the part adds itself is required by its own field
   * declaration's `requiredBy`, not here.
   */
  requires: string[];
  /**
   * The base's optional input fields the part needs only when it is selected
   * soft; the assembled definition lists the part in each field's
   * `requiredWhenSoft`. A field the part adds itself is declared so in its
   * own field declaration.
   */
  requiresWhenSoft: string[];
}

/**
 * A base: the entities a problem is about, the solution's shape, the rules,
 * the metrics and input fields that several parts share, and how Core's two
 * combined objective forms read in its terms, with the module that checks the
 * input, the selection's shared data and the rules, and builds the view that parts
 * measure with. A base names no part. There is one base per shape of solution
 * and meaning of its numbers.
 *
 * @example scheduling.shifts 0.3.0, shortened: two of its input fields, two rules, one issue code, two cases
 * {@includeCode ./examples/BasePackage/scheduling-shifts.json}
 */
export interface BasePackage {
  kind: "BasePackage";
  /**
   * A plain ID for a base published with the specification, such as
   * `scheduling.shifts`; a `VendorId` for any other.
   *
   * @pattern ^([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  /** @minLength 1 */
  title: string;
  /** The input schema before any part adds to it, with the vendor data slot on every object. */
  inputSchema: JsonObject;
  solutionSchema: JsonObject;
  /** The base's own input fields; `requiredBy` and `requiredWhenSoft` name no part. */
  inputFields: InputFieldDefinition[];
  solutionFields: SolutionFieldDefinition[];
  /** Issue codes the base's module may report beyond Core's, including any two parts share. */
  issueCodes: IssueCodeDefinition[];
  /** Rules that always hold, whatever is selected. */
  rules: DefinitionRule[];
  /** Metrics the base computes: those of its own fields and those several parts share. */
  metrics: MetricDefinition[];
  /**
   * Core's two combined objective forms, `weighted_sum` and `lexicographic`,
   * each once, with its description in this base's terms and its agreement
   * tolerance. Every definition built on the base offers both: a selection
   * without ranks is a weighted sum, one with ranks lexicographic.
   *
   * @minItems 2
   * @maxItems 2
   */
  combinedObjectiveForms: CoreCombinedObjectiveDefinition[];
  openEnums: OpenEnumDefinition[];
  module: ModuleFile;
  /** The base's cases: each selects no part. */
  cases: ProblemDefinitionCase[];
  /** How close a server's number must be to the Evaluator's, unless a metric gives its own. */
  tolerance: Tolerance;
  /** Extensions the document uses; `{}` or absent for none. */
  extensions?: Extensions;
}

/**
 * A constraint part: one constraint a client can select, with the input it
 * adds, the base fields it reads, and the module that measures it. It depends
 * on its base only, never on another part.
 *
 * @example min_rest 0.1.0, a constraint of scheduling.shifts
 * {@includeCode ./examples/ConstraintPackage/min-rest.json}
 */
export interface ConstraintPackage {
  kind: "ConstraintPackage";
  /**
   * A plain ID for a part its base's maintainers publish, such as `coverage`;
   * a `VendorId` for anyone else's, such as `com.example/max-hours`. The base
   * is the namespace.
   *
   * @pattern ^([a-z][a-z0-9_]*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  base: BaseRange;
  /** @minLength 1 */
  description: string;
  /** The unit of its violation, which the Evaluator computes. */
  unit: Unit;
  /** The unit of a soft instance's penalty, when it is not the violation's. */
  penaltyUnit?: Unit;
  /** How close a server's violation must be to the Evaluator's, when not the base's tolerance. */
  tolerance?: Tolerance;
  /** A standalone JSON Schema for its parameters, with their defaults. */
  parametersSchema: JsonObject | boolean;
  parameterFields: ParameterField[];
  /** @minLength 1 */
  location: string;
  locationDetailSchema?: JsonObject;
  penalty: Text | null;
  /** @minimum 0 */
  satisfiedWithin: number;
  input: PartInput;
  /** The declarations of the input fields it adds. */
  inputFields: InputFieldDefinition[];
  /** Issue codes only this part reports. */
  issueCodes: IssueCodeDefinition[];
  /** Metrics only this part computes. */
  metrics: MetricDefinition[];
  module: ModuleFile;
  /** The part's cases: each selects this constraint and nothing else. */
  cases: ProblemDefinitionCase[];
  /** Extensions the document uses; `{}` or absent for none. */
  extensions?: Extensions;
}

/**
 * An objective part: one objective a client can select, the metric it
 * optimizes and its direction, with the input it adds and, when it computes
 * its own metric or checks something of its own, its module. Its value is
 * always its metric's.
 *
 * @example minimize_labor_cost 0.1.0, an objective of scheduling.shifts that adds two input fields
 * {@includeCode ./examples/ObjectivePackage/minimize-labor-cost.json}
 */
export interface ObjectivePackage {
  kind: "ObjectivePackage";
  /**
   * A plain ID for a part its base's maintainers publish; a `VendorId` for
   * anyone else's.
   *
   * @pattern ^([a-z][a-z0-9_]*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  base: BaseRange;
  /** The metric it optimizes: the base's or its own. */
  metric: string;
  direction: "minimize" | "maximize";
  /** A standalone JSON Schema for its parameters, such as a scale, with their defaults. */
  parametersSchema: JsonObject | boolean;
  parameterFields: ParameterField[];
  input: PartInput;
  inputFields: InputFieldDefinition[];
  issueCodes: IssueCodeDefinition[];
  metrics: MetricDefinition[];
  /** Null when the base computes its metric and it checks nothing of its own. */
  module: ModuleFile | null;
  /** The part's cases: each selects this objective and nothing else. */
  cases: ProblemDefinitionCase[];
  /** Extensions the document uses; `{}` or absent for none. */
  extensions?: Extensions;
}

/**
 * A base or a part pinned by a lock: its ID, exact version, and the SHA-256
 * of its document's RFC 8785 form. A part's `base` range says which base
 * versions it is written for; the lock pins one exact version of each.
 */
export interface PackagePin {
  /** @minLength 1 */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  digest: Digest;
}

/**
 * A part of a kind Core does not define. Every pinned part is part of the
 * definition, so a tool that does not know the kind refuses the lock.
 */
export interface OtherPartPin extends PackagePin {
  /** The part's kind, under its author's prefix. */
  kind: VendorId;
}

/**
 * The program that assembles a lock into its package, pinned by the SHA-256
 * of its bytes. Assembly is a reproducible build: the same assembler and the
 * same lock always give the same package. For modules of the `python3-stdlib`
 * runtime, the assembler is also the code every assembled Evaluator runs to
 * check a request in phases and combine the objectives, so its digest pins
 * that code too. The pin names no protocol version: a new one leaves the
 * definition as it is.
 */
export interface Assembler {
  /** The assembler, under its author's prefix, such as `io.optimizationcontextprotocol/assembler`. */
  id: VendorId;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  /** The SHA-256 of the assembler's program, its exact bytes. */
  digest: Digest;
}

/**
 * A Problem Definition's lock: the assembler, the base and the parts it
 * includes, each pinned by ID, exact version and digest, and the combination
 * cases that select several parts together. The SHA-256 of its RFC 8785 form
 * is the definition's digest, its identity, and it pins everything the
 * definition means. The definition's package is assembled from it, as npm's
 * `package-lock.json`, Cargo's `Cargo.lock` and Go's `go.sum` fix the exact
 * dependencies a build uses.
 *
 * @example scheduling.shifts 0.3.0
 * {@includeCode ./examples/ProblemDefinitionLock/scheduling-shifts.json}
 */
export interface ProblemDefinitionLock {
  kind: "ProblemDefinitionLock";
  /**
   * The definition's ID: plain for one published with the specification,
   * a `VendorId` for any other.
   *
   * @pattern ^([a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*|[a-z]([a-z0-9-]*[a-z0-9])?(\.[a-z]([a-z0-9-]*[a-z0-9])?)+/[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?)$
   */
  id: string;
  /** @pattern ^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$ */
  version: string;
  /** @minLength 1 */
  title: string;
  /** The program that assembles the package, which the assembled Evaluator also runs. */
  assembler: Assembler;
  base: PackagePin;
  constraints: PackagePin[];
  /** @minItems 1 */
  objectives: PackagePin[];
  /** Parts of kinds Core does not define; a tool that does not know a kind refuses the lock. */
  parts: OtherPartPin[];
  /**
   * The combination cases, files beside the lock, each pinned by the SHA-256
   * of its bytes: requests that select several parts together, with the whole
   * response the Evaluator must give, the combined objective included. In a
   * lock that pins two parts or more, every part appears in at least one.
   */
  cases: ProblemDefinitionCase[];
  /** Extensions the document uses; `{}` or absent for none. */
  extensions?: Extensions;
}

/**
 * What a base's or a part's case expects: the response's fields that belong
 * to that base or part. The combined objective is left out, since it depends
 * on what else is selected, and so are the metrics of other parts; a lock's
 * combination cases assert it.
 */
export interface PackageCaseExpectation {
  valid: boolean;
  /**
   * The metrics the base or part defines; for an objective part, also the
   * metric it optimizes, which conformance judges under the base or part
   * that defines it (`definedBy`). Empty when `valid` is false.
   */
  metrics: EvaluatorMetric[];
  /** One entry per constraint instance selected. Empty when `valid` is false. */
  constraints: EvaluatorConstraint[];
  issues: Issue[];
  /** Present when the case states that its input and selection admit no plan. */
  infeasible?: CaseInfeasibility;
}

/**
 * One case of a base or a part: a request to the Evaluator that selects only
 * that part (for a base, no part), and what the response must hold for it.
 * A lock's combination cases are `ProblemDefinitionCaseFile`s instead.
 */
export interface PackageCaseFile {
  kind: "PackageCaseFile";
  /** @minLength 1 */
  name: string;
  layer: "problem_definition_input" | "problem_definition_evaluation";
  /** @minLength 1 */
  source: string;
  request: EvaluatorRequest;
  expected: PackageCaseExpectation;
}

/* ----------------------------------------------------------------------------
 * Any Core message
 * ------------------------------------------------------------------------- */

/** Any Core message. */
export type Message =
  | GetCapabilityRequest
  | GetCapabilityResult
  | GetInputSchemaRequest
  | GetInputSchemaResult
  | ValidateRequest
  | ValidateResult
  | SolveRequest
  | SolveResult
  | EvaluateRequest
  | EvaluateResult
  | GetJobRequest
  | CancelJobRequest
  | SolveJob
  | Failure
  | Conformance;
