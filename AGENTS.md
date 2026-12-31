# Working in this repository

[README.md](README.md) says what each folder holds. Edit the sources, run `npm run generate`, and run `npm run check`
before every push.

## Which branch: `main` or `draft`

`main` holds the last release and its fixes. `draft` holds the next release: its messages carry the protocol version
`draft`, and it promises nothing until it is released
([Releases, previews and the draft](docs/specification/draft/basic/versioning.mdx)). `draft` is created right after the
first release, `2026-12-31`; until that tag exists, all work is on `main`.

Before you edit, ask: **would a server and an app built on the last release still work unchanged, and would their
messages look the same and mean the same?** Tell the maintainer the answer and the branch before you start.

| Answer | Branch | Examples |
| --- | --- | --- |
| Yes | `main` | Wording, translation, a page, an example, a tool; a new version of a definition or a part in today's format |
| No | `draft` | A field added (even an optional one), renamed or removed; a value with a new meaning; a score computed another way; a new file format |
| Not sure | `draft` | Moving a change from `draft` to `main` later is easy; taking one back out of `main` is not |

- `npm run check:release` compares the working tree with the last release's tag. It fails when a message or a file format
  changed, or when a published package did. It cannot see a meaning that changed only in text: that is what the
  question is for.
- A fix on `main` is merged into `draft` the same day (`git switch draft && git merge main`), so the next release has it.
- This rule is for the specification. The SDKs, the conformance runner and the servers have their own versions and do
  most work on `main`; each repository's `AGENTS.md` says when, if ever, it uses `draft`.
- A released version never changes and its number is never used again. A correction is a new version.
- A preview is a numbered tag on `draft`, for someone who asked to try a change. Do not build on `draft` without one.
- Only the maintainer decides on a release. Never create or move a release tag without being asked.

## Rules

- **English and Korean together.** Every page in `docs/` has both; the English is the reference.
- **Terms stay in English on Korean pages.** A term the specification defines (Problem Definition, capability,
  objective, constraint, metric, base, part, case, solution, selection, binding, Extension and so on) is written in
  English and never translated, so a reader finds the same word in the page, the schema and the code. Ordinary words
  (서버, 클라이언트, 요청, 입력, 가중치) stay in Korean. `npm run check:docs:terms` finds a translated term.
- **Neutral.** Nothing in this repository describes one company's practice, products, people or decisions.
- **[CHANGELOG.md](CHANGELOG.md)** gets an entry for a change to a term, a meaning, or what belongs in Core: what
  changed, why, and who has to do something about it. Editorial changes need only a commit message.
- **Git:** conventional commit messages, signed off (`git commit -s`).
