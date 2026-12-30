# Contributing to the OCP specification

Use [issues](https://github.com/optimizationcontextprotocol/optimizationcontextprotocol/issues) for errors,
unclear rules and proposals. Name the page or the schema type, say how you read it and what you expected, and use
synthetic data in examples. For a problem in the SDK, the conformance runner or a reference server, open the issue in
that repository. For sensitive reports, follow the [security policy](SECURITY.md).

## Local checks

From the repository root, with Node.js 22 or newer and Python 3.12 or newer installed, run

```sh
npm ci
npm run generate
npm run check
```

`npm run generate` writes the generated files from their sources; never edit those by hand. `npm run serve:docs`
previews the site. The [README](README.md) says what each folder holds.

## Propose a change

1. For a change to a message, a meaning or what belongs in Core, open an issue first. Say what cannot be done today,
   with an example, and who would have to change something.
2. Choose the branch with the question in the [repository guide](AGENTS.md): `main` for fixes that leave the last
   release's messages and their meaning as they are, `draft` for everything else.
3. Change the English and the Korean page together. If you do not write Korean, say so in the pull request.
4. A published version of a Problem Definition, a base or a part never changes. A correction is a new version.
5. Sign off commits with `git commit -s`, which certifies the
   [Developer Certificate of Origin](https://developercertificate.org), and say in the pull request how you checked
   the change.

A feature that not every server needs can start as an [extension](docs/extensions/overview.mdx) under your own prefix,
without approval.
