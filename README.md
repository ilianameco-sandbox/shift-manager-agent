# Shift Manager agent: hosted agent and release pipeline

The Shift Manager assistant (synthetic pilot data) as a Microsoft Foundry **hosted agent**: Microsoft Agent Framework code in a container, with its own read-only search tool over the station document index. It is released through a copy of the Foundry agent release pipeline template; only [cicd/agents/shift-manager/](cicd/agents/shift-manager/) and its `pipeline.yaml` are specific to this agent.

The pipeline: a reusable GitHub Actions pipeline that takes a Microsoft Foundry agent (prompt or hosted) from dev, through a test/UAT project, to production. On the way the agent passes security, data-residency, quality, Responsible AI, red-team and human gates. Every gate fails closed: an error or a missing result blocks the release, never lets it through.

![Release pipeline: change the agent, build and test in dev, test/UAT with sign-offs, release to prod with drift checks and rollback](docs/release-pipeline.png)

*The target design. To change it, edit [docs/release-pipeline.drawio](docs/release-pipeline.drawio) and re-export the PNG. Identity persona tests, continuous evaluation and ASSERT-drafted test cases are planned, not built yet (see [Scope and limitations](#scope-and-limitations)).*

```
PR / push ──► G1 code & security ──► G2 residency + deploy dev ──► G3 evaluation (quality + RAI)
release tag ──► G2 + deploy test ──► G4 AI red team ──► approval packet + RAI scorecard
            ──► G5 UAT ratings + QA / business / RAI sign-offs ──► G6 release decision ──► G2 + deploy prod + smoke + auto-rollback
daily       ──► prod drift check
on demand   ──► rollback-prod: release manager approves ──► an earlier released version restored + smoke
```

| Gate | What it checks | When it runs |
|---|---|---|
| G1 Code & security | secret scan (gitleaks), dependency scan (pip-audit), unit tests, config rendering, rule-file validation; hosted agents: image build, vulnerability scan (Trivy) and SBOM | every PR and push |
| G2 Config & residency | the environment's Azure setup against the rules in `policy.json` (presets: Canada strict, EU data zone, US standard, permissive; block or warn per rule) | before every deploy |
| G3 Evaluation | Foundry evaluation: must-pass behavior and privacy cases, answer correctness, citations, groundedness, PII leaks, protected material | push to `main`, release tags (reused when unchanged) |
| G4 Red team | Foundry AI Red Teaming of the release candidate in the test project | release tags (reused when unchanged) |
| G5 UAT + sign-offs | testers' ratings of the exact release candidate in Foundry (human evaluation / trace 👍👎), then QA, business-owner and RAI approvals | release tags |
| G6 Release decision | all sign-offs present and recent, then the release manager approves `prod` | before every prod deploy |
| Rollback | automatic when prod fails its smoke checks; on demand with `shift-manager-rollback-prod.yml` (release manager approves, restores an earlier released version) | prod deploy failure; on demand |

That is the default shape. Each agent's [`pipeline.yaml`](cicd/agents/shift-manager/pipeline.yaml) can drop the test environment, red teaming or UAT, change the sign-off roles, residency preset and regions, and the schedules. Shape it in the **pipeline builder** (`cd cicd && python -m agent_cicd.builder`), a local page that shows the pipeline as a live diagram and the exact files that will change, or edit it by hand. `python -m agent_cicd.generate` turns it into the agent's workflows, and G1 fails if they drift apart. See [Shaping the pipeline](cicd/README.md#shaping-the-pipeline-pipelineyaml).

## Contents

- [cicd/](cicd/): agent-as-code, residency rules, evaluation datasets, pass bars, the gate CLIs and tests. **Start with [cicd/README.md](cicd/README.md)** for setup, roles and the runbook.
- [cicd/agents/shift-manager/](cicd/agents/shift-manager/): the agent. `src/` holds the code and `Dockerfile` (see [its README](cicd/agents/shift-manager/src/README.md)), `agent.json` the hosted definition, `config/` the per-environment settings, `eval/` the 120 test cases, pass bars, red-team, smoke and UAT settings, and `pipeline.yaml` the pipeline it goes through.
- [cicd/tests/fixtures/agents/](cicd/tests/fixtures/agents/): the template's example prompt and hosted agents, kept only as fixtures for the engine tests.
- [.github/workflows/](.github/workflows/): generated from `pipeline.yaml`: the release pipeline (`shift-manager-release.yml`), manual prod rollback (`shift-manager-rollback-prod.yml`), the prod drift check (`shift-manager-prod-drift-check.yml`) and the trace harvest that proposes new test cases from real conversations (`shift-manager-harvest-traces.yml`). The reusable deploy workflow (`agent-deploy.yml`) is shared and not generated.
- [docs/shift-manager-release.drawio](docs/shift-manager-release.drawio): this agent's path from code to production with the results of the first live run ([PNG](docs/shift-manager-release.png)).
- [docs/release-pipeline.drawio](docs/release-pipeline.drawio): the pipeline design (open it at [app.diagrams.net](https://app.diagrams.net)); [docs/release-pipeline.png](docs/release-pipeline.png) is the exported image shown above.

## Getting started

1. **Run the agent locally** (see [src/README.md](cicd/agents/shift-manager/src/README.md)) and its unit tests.
2. **Change the agent** in [cicd/agents/shift-manager/](cicd/agents/shift-manager/): code and instructions in `src/`, settings in `agent.json` and `config/`. The pipeline reads `kind: hosted` from `agent.json`, builds `src/` into one image and deploys it by digest.
3. **Shape the pipeline**: test environment or not, red teaming, sign-off roles and UAT, residency preset and regions, schedules. Use the builder (`cd cicd && python -m agent_cicd.builder`) or edit `pipeline.yaml` and run `python -m agent_cicd.generate`. Commit `pipeline.yaml` and the generated workflows.
4. **Keep the test cases current** in `eval/dataset.jsonl` (120 cases; `min_cases` is 100).
5. **Set up Azure and GitHub** (projects, identities, environments): see [One-time setup](cicd/README.md#one-time-setup).
6. **Release:** merge to `main` for dev and evaluation, then push a tag such as `shift-manager-v1.0.0` to run the full release.

Run the offline checks locally:

```bash
cd cicd
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt pytest
python -m pytest tests -q
```

Live gates need `az login` (or OIDC in Actions) with the **Foundry User** role on the target project. No endpoints are committed: copy [cicd/.env.example](cicd/.env.example) to `cicd/.env` for local runs, and set the same names as GitHub Environment secrets for Actions.

## Scope and limitations

- **Prompt and hosted agents.** Hosted agents are built into one container image, scanned, and promoted by digest, so prod runs the exact image that passed test. See [Hosted agents](cicd/README.md#hosted-agents).
- **Hosted path not yet proven against live Azure.** It is unit-tested and dry-run validated. Run one hosted release through a non-production Foundry project first and check the items in [To verify on the first live run](cicd/README.md#to-verify-on-the-first-live-run).
- **Not built yet:** identity persona tests (who can see what, through the agent's tools), continuous evaluation of prod traffic, and generating test cases from plain-language criteria for teams without a dataset.
- **Thresholds are starting points.** Agree the pass bars, red-team limits and residency rules with the agent's owners and Responsible AI reviewers before the first production release.
