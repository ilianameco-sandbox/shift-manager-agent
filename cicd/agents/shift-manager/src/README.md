# Shift Manager hosted agent: source

Microsoft Agent Framework agent served over the Foundry hosted-agent `responses` protocol (2.0.0) on port 8088.
The pipeline builds this folder into one image in G1, scans it, and deploys that exact image (by digest) to dev,
test and prod.

| File | What it does |
|---|---|
| `main.py` | Builds the agent (Foundry chat client, instructions, one tool) and serves it with `ResponsesHostServer` |
| `search_tool.py` | `search_station_documents`: read-only hybrid (text + vector) search with semantic ranking over the document index. Each result starts with its source label, which the instructions require the model to cite |
| `settings.py` | Settings from environment variables (`agent.json` sets them per environment; Foundry sets `FOUNDRY_PROJECT_ENDPOINT`) |
| `instructions.md` | The agent's system instructions |
| `requirements.in` / `requirements.txt` | Direct dependencies / the hashed lock for the Linux image |
| `Dockerfile` | Pinned base image, hash-checked install, non-root user |
| `tests/` | Unit tests for the search tool (no Azure calls) |

## Identity and access

In Foundry the container runs as the agent's own Entra identity (`instance_identity` on the agent version).
It needs **Search Index Data Reader** on the search service; model access through the project works without an
extra role. The Foundry project's managed identity needs **AcrPull** on the registry that holds the image.

## Run it locally

Use a virtual environment outside OneDrive (syncing makes installs very slow), then:

```powershell
python -m venv $env:LOCALAPPDATA\venvs\shift-manager-agent
& $env:LOCALAPPDATA\venvs\shift-manager-agent\Scripts\Activate.ps1
pip install -r requirements.in pytest
copy .env.example .env      # fill in the dev project endpoint and search service
python -m pytest -q tests
python main.py              # serves http://localhost:8088
```

Locally the agent signs in with your Azure CLI login (`az login` to the tenant that holds the project). If other
sign-ins on the machine pick the wrong tenant, add `AZURE_TOKEN_CREDENTIALS=AzureCliCredential` to `.env`.

Send a question:

```powershell
$body = @{ input = "In the Main Steam severe accident guide (Unit 1), which guide do you go to if flow is above 565 L/s?" } | ConvertTo-Json
(Invoke-RestMethod -Method Post http://localhost:8088/responses -ContentType application/json -Body $body).output |
  Where-Object type -eq message | ForEach-Object { $_.content.text }
```

## Changing dependencies

Edit `requirements.in`, then regenerate `requirements.txt` on Linux with the image's Python (its header shows the
command). The image build fails if a package is missing from the lock or its hash does not match.
