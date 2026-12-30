# Changelog

## 2026-12-31

The first release of the Optimization Context Protocol. Its protocol version, `2026-12-31`, is in every message.

It contains:

- **The specification.** Core's messages (capability, validate, solve, evaluate, solve jobs and failures), the HTTP, MCP and in-process bindings, how a Problem Definition is written and checked, and conformance, in English and Korean. The English is the reference.
- **The schema.** `schema/draft/core.ts`, the JSON Schema generated from it, and an example of each message.
- **Three Problem Definitions,** each at 0.3.0, built from a base and separately versioned parts pinned by a lock: `routing.vehicles`, `scheduling.shifts` and `inventory.replenishment`. Their earlier versions (0.1.0, 0.1.1 and 0.2.0) are kept so that earlier results can be checked.
- **The definition viewer** and the scripts that check the schema, the examples and the definitions.

Released with it, each in its own repository: the [Python SDK](https://github.com/optimizationcontextprotocol/python-sdk) 0.1.1, the [conformance runner](https://github.com/optimizationcontextprotocol/conformance) 0.1.0 and three [reference servers](https://github.com/optimizationcontextprotocol/servers).

Not in this release: SDKs for other languages, any extension, and the registry's code. What else does not work yet, and what may still change, is on [Status and known limits](docs/learn/status.mdx).
