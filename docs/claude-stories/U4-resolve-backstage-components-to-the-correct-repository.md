# U4 · Resolve Backstage components to the correct repository

As a Backstage user, I want the charts and benchmarks on an entity page to refer to the repository behind that component, even when its catalog name differs.

Check the current state of [PR #183](https://github.com/DevoteamNL/opendora/pull/183) and issues #182 and #59 before editing. Inspect `backstage-plugin/plugins/open-dora/src/components/DashboardComponent/`, both metric hooks, `MetricContext`, `DoraDataService` and the API project predicates. Fork reference is `9565fc9`.

## Implementation

1. Trace an entity named `checkout-api` annotated with `github.com/project-slug: north/payments`. Confirm whether the server accepts a full slug and distinguishes `south/payments`. If it cannot, prepare a scoped backend prerequisite with tests first. Do not strip the owner and claim isolation.
2. Reuse the existing project context. Prefer a valid catalog slug, preserve the entity-name fallback for absent annotations and define visible behavior for malformed input. Preserve existing team and aggregation behavior.
3. Ensure changing entities cannot display the prior entity’s result or error. Keep the standalone dashboard unfiltered. Document a catalog example, precedence, fallback and shared-board limitations.
4. If #183 is pending, keep its changes out of the diff. Test combined behavior on a disposable branch or identify the merge dependency.

## Acceptance

- [ ] Capture both metric and benchmark requests with MSW. Assert the decoded project for annotated, unannotated and global views. Include a project change with the earlier response arriving last.
- [ ] Demonstrate owner isolation in the database using equal repository names under two owners. Record remaining limits for shared boards.
- [ ] From `backstage-plugin` run the workspace coverage suite, TypeScript, lint, formatting and build. Include request examples, test counts and any dependency on #183.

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
