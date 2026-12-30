# Security policy

## Report a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/optimizationcontextprotocol/optimizationcontextprotocol/security/advisories/new).
Report here a weakness in the protocol itself, in a published Problem Definition or its Evaluator, or in this
repository's scripts and definition viewer. Include the page, schema type or package version affected and a minimal
example using synthetic data. Omit credentials, customer data and private infrastructure details. Keep sensitive
reports out of public issues.

For the [Python SDK](https://github.com/optimizationcontextprotocol/python-sdk), the
[conformance runner](https://github.com/optimizationcontextprotocol/conformance) or the
[reference servers](https://github.com/optimizationcontextprotocol/servers), report in that repository.

## Use Problem Definitions safely

- An Evaluator is a program, and checking a result runs it. Review a definition package from someone you do not know,
  and run it where it can do no harm.
- A digest identifies content and provides no assurance about its safety. A definition's digest pins its lock, not the
  files built from it.
- Before you open a server to others, read [Put a server online](docs/develop/deploy.mdx): it covers TLS, identifying
  callers, limits and private inputs.
