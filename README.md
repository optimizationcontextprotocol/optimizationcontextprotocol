# Optimization Context Protocol (OCP) specification

OCP is an open protocol for asking an optimization server to solve a problem, and for reading and checking what it returns. The current protocol version is `2026-12-31`. Related repositories: the [Python SDK](https://github.com/optimizationcontextprotocol/python-sdk), the [conformance runner](https://github.com/optimizationcontextprotocol/conformance) and the [reference servers](https://github.com/optimizationcontextprotocol/servers).

This repository holds the specification, presented as a [Mintlify](https://mintlify.com) site from [`docs/`](docs/), in English and Korean. The layout follows MCP's specification repository:

| Path | What it holds |
| --- | --- |
| [`schema/draft/core.ts`](schema/draft/core.ts) | Core's schema, written in TypeScript; the source of truth |
| [`schema/draft/core.schema.json`](schema/draft/core.schema.json) | JSON Schema 2020-12, generated from `core.ts` |
| [`schema/draft/examples/`](schema/draft/examples/) | One file per example message, `{Type}/{name}.json`, named in `core.ts` by `@example` tags |
| [`problems/`](problems/) | Problem Definitions, `{id}/`: the base (`base/`) and parts (`constraints/`, `objectives/`), each versioned, and one folder per version, `{version}/`, with the lock that pins them and the assembled package (`definition.json`, the reference Evaluator and cases); versions before 0.3.0 were published whole, without a lock |
| [`viewer/`](viewer/) | The definition viewer: shows a Problem Definition to a person, in a registry's page, from the SDK's command or on a page of your own |
| [`scripts/`](scripts/) | Generators and checks |
| [`docs/`](docs/) | The site; pages with generated sections say so at the top of the section |

Edit `core.ts`, an example, or a package's parts, then run:

```sh
npm install
npm run generate   # core.schema.json, the schema reference page, each problem definition's definition.json and page section, the example sections
npm run check      # everything below; run before every push
```

`npm run check` type-checks `core.ts`, confirms the generated files are up to date, validates every example against the Core schema and its Problem Definition's schemas (`scripts/validate-examples.mjs`), checks what a schema cannot, such as that each example's numbers agree with the reference Evaluator (`scripts/render_examples.py`), compares the messages and the published packages with the last release (`scripts/check_release.py`), and runs Mintlify's validation and link check. `npm run serve:docs` previews the site.

Problem Definition schemas are plain JSON Schema.

[AGENTS.md](AGENTS.md) says which branch a change goes to, `main` or `draft`, for people and agents alike.

What each release contains is in [CHANGELOG.md](CHANGELOG.md), and what does not work yet is on [Status and known limits](docs/learn/status.mdx). To report a problem or propose a change, see [CONTRIBUTING.md](CONTRIBUTING.md); for a vulnerability, [SECURITY.md](SECURITY.md).

Specifications and code are licensed under the Apache License, Version 2.0, and other documentation under CC-BY-4.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).

OCP 규격 저장소입니다. [`docs/`](docs/)를 [Mintlify](https://mintlify.com) 사이트로 영어와 한국어로 제공하며, 두 언어가 다르면 영어를 기준으로 합니다. Core 스키마는 [`schema/draft/core.ts`](schema/draft/core.ts)에 TypeScript로 작성하고, [`schema/draft/core.schema.json`](schema/draft/core.schema.json)(JSON Schema 2020-12)은 여기서 생성합니다. 예시는 [`schema/draft/examples/`](schema/draft/examples/)에, Problem Definition의 베이스와 파트, lock, 조립한 패키지는 [`problems/`](problems/)에 있습니다. 수정한 뒤에는 위의 명령을 실행하십시오. 릴리스별 내용은 [CHANGELOG.md](CHANGELOG.md)에, 아직 되지 않는 것은 [현재 상태와 알려진 한계](docs/ko/learn/status.mdx)에 있습니다. 문제를 알리거나 변경을 제안하려면 [CONTRIBUTING.md](CONTRIBUTING.md)를, 취약점을 알리려면 [SECURITY.md](SECURITY.md)를 참고하십시오. 규격과 코드는 Apache License 2.0, 그 밖의 문서는 CC-BY-4.0을 따릅니다. 자세한 내용은 [LICENSE](LICENSE)와 [NOTICE](NOTICE)를 참고하십시오.
