# U3 · Make MariaDB regression tests mandatory in Go CI

As a maintainer, I want CI to execute the embedded queries against a real database so a query that compiles but cannot run fails before merge.

Inspect `devlake-go/api/sql_client/integration_test.go` if present, the Go module, `.github/workflows/test-go-api.yaml` and its callers. Fork references are `6797022` and `b57b240`. Use the supported query inventory on the target branch. If formula fixes are pending, establish a passing baseline for verified queries and list the uncovered cases.

## Implementation

1. Provision an isolated MariaDB service in the Go test job with a bounded readiness check, throwaway credentials and an empty database. Keep credentials out of output. Never point the fixture at a shared DevLake database.
2. Use `OPENDORA_TEST_DSN` and connection-local temporary tables on a pinned connection. Seed fixed UTC dates, two repositories, production releases, pull requests, incident links and mapped boards. Reset client state and release resources on failure.
3. Execute the same embedded SQL and scan paths the API uses. Assert independently calculated results, including period keys and units. Name each case by metric and period. Run twice without cached results.
4. Allow a clearly explained local skip without a DSN. Make the database job fail if its DSN is absent, the service is unreachable or the integration test did not run.

## Acceptance

- [ ] With all fork fixes available, the target matrix is five series × three periods and four benchmarks. Report actual counts against the target branch. Do not silently skip unsupported types or add production changes to make tests pass.
- [ ] Verify at least one empty project, duplicate join, scoped query and empty period. A deliberate wrong expectation fails locally and is reverted before handoff.
- [ ] Include verbose output from `go test -count=1 -v ./api/sql_client` in the verification summary. Document the local invocation, database version and the difference between this fixture and a full DevLake installation.

## Working agreement for Claude Code

Work as an upstream OpenDORA contributor. Read CONTRIBUTING.md and the PR template. Inspect the latest upstream main and relevant open work. Use a clean, isolated branch based on upstream main. Preserve the fork checkout. Compare the referenced fork changes selectively. Exclude Accion-specific code, private data, semantic tooling and unrelated fixes. If the issue is already resolved, demonstrate that with a test and report the result.

For Go changes, run gofmt on touched files, then `go test -count=1 ./...`, `go vet ./...` and the repository lint and build checks from devlake-go. Use only a disposable database for integration tests. Confirm the test actually ran. For plugin changes, run the checks below from backstage-plugin.

```sh
yarn workspace @devoteam-nl/open-dora-backstage-plugin test:coverage --runInBand --watchAll=false
node_modules/.bin/tsc --pretty false
yarn lint:all
yarn prettier:check
yarn workspace @devoteam-nl/open-dora-backstage-plugin build
```

Start with a short gap analysis and proceed through verification. Add a failing regression test for changed behavior, implement the smallest complete change and document how to reproduce it. Keep changes in focused local micro-commits. Do not push, open a PR or publish artifacts. Return the commit IDs, changed files, checks run, evidence for each acceptance criterion, skipped checks and remaining risks. Include a proposed PR title and body with a relevant issue link when available.
