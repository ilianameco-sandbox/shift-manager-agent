# Repository Agent Guidance

This project was built with the microsoft-foundry skill. Before working on or answering questions about Foundry agents, read the microsoft-foundry skill first.

- The agent lives in `cicd/agents/shift-manager/` (hosted, container). The release pipeline engine is in `cicd/agent_cicd/`.
- Workflows in `.github/workflows/shift-manager-*.yml` are generated from `cicd/agents/shift-manager/pipeline.yaml` by `python -m agent_cicd.generate`; do not edit them by hand.
