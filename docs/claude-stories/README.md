# Claude Code stories for OpenDORA

Open one file and paste its entire contents into Claude Code from the repository root. Each prompt includes its own scope, examples and handoff instructions. The proposed behaviors are acceptance targets. Recheck the current code before implementing them.

## Upstream contributions

Start with **U1** and use a disposable database immediately. U3 can provide a small reusable fixture in parallel. Expand its matrix as U2 fixes land. Run U2 once per metric. U4 depends on the benchmark request work in PR #183 and server support for full slugs.

## Semantic Engineering in the fork

Start **F1** with a reviewed request-to-release mapping. F2 and F3 can begin with synthetic data. F4 and F5 share evidence validation and can proceed independently. Bring the results together in F6. Rehearse P1 at any stage and reserve real pilot conclusions for verified inputs.

| Story | Prompt | Expected deliverable |
| --- | --- | --- |
| U1 | [Return benchmark values through the Go API](U1-return-benchmark-values-through-the-go-api.md) | API contract and regression tests |
| U2 | [Correct one DORA calculation at a time](U2-correct-one-dora-calculation-at-a-time.md) | One calculation fix and worked example |
| U3 | [Make MariaDB regression tests mandatory in Go CI](U3-make-mariadb-regression-tests-mandatory-in-go-ci.md) | Database fixture and CI job |
| U4 | [Resolve Backstage components to the correct repository](U4-resolve-backstage-components-to-the-correct-repository.md) | Catalog resolution and isolation tests |
| F1 | [Follow accepted specifications into production](F1-follow-accepted-specifications-into-production.md) | Request linkage and release measures |
| F2 | [Audit traceability across the four ontologies](F2-audit-traceability-across-the-four-ontologies.md) | Coverage audit and gap list |
| F3 | [Explain ECL results and replay the evidence](F3-explain-ecl-results-and-replay-the-evidence.md) | Evidence explanations and replay tests |
| F4 | [Show AI-DLC evidence by lifecycle phase](F4-show-ai-dlc-evidence-by-lifecycle-phase.md) | Phase breakdown and review actions |
| F5 | [Make secure coding reviews actionable](F5-make-secure-coding-reviews-actionable.md) | Framework review guidance and redacted results |
| F6 | [Compare productivity with quality and business outcomes](F6-compare-productivity-with-quality-and-business-outcomes.md) | Cohort comparison and outcome evidence |
| P1 | [Run a one-component Semantic Engineering pilot](P1-run-a-one-component-semantic-engineering-pilot.md) | Private pilot memo and sanitized runbook |
