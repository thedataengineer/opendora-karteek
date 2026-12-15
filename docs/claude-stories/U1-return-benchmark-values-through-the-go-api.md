# U1 · Return benchmark values through the Go API

As a dashboard user, I want to see the measured value alongside the performance band so I can tell whether delivery changed within the same band.

Start with the HTTP validator, `devlake-go/api/service/benchmark_service.go`, `api/sql_client/client.go` under the Go module, the embedded benchmark SQL, response model, mock OpenAPI and Backstage consumer. Use fork commit `faa4307` as a reference. Related discussion is upstream issue #164. Do not claim to resolve the whole issue.

## Implementation

1. Inventory which types the public route actually accepts. Trace one deployment-frequency request with a fixed date range and project. Capture the SQL aliases, scanned fields and serialized JSON. Reproduce the first failure with a test.
2. Preserve the existing key and carry the display value as a string through the SQL client, interface, test doubles, service and HTTP response. Check missing repository joins and parameter binding on supported queries. Fix only blockers for those queries.
3. Define how a known no-data row differs from a query returning no rows and a database failure. Keep existing no-data keys, avoid indexing an empty result and preserve error propagation. Update the API schema and examples.
4. Limit this patch to currently supported types. Record any additional type enablement, threshold changes or UI formatting as separate follow-ups.

## Acceptance

- [ ] A stub returning `week-high` and `2.0` yields both exact strings in the HTTP body. An existing key-only consumer still decodes the response.
- [ ] A measured zero remains distinguishable from missing data. A no-data key has an empty display value. An invalid type retains its prior HTTP behavior.
- [ ] Verify project and time bounds with real SQL in a disposable MariaDB database. Include one unrelated repository. Show the returned key and value for each supported type and a project with no records.
- [ ] Supply a before/after HTTP example and separate mock evidence from database evidence.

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
