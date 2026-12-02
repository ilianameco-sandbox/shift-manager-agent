"""Runtime settings, read from environment variables.

Foundry sets FOUNDRY_PROJECT_ENDPOINT in every hosted container; agent.json sets the rest per environment.
For local runs, copy .env.example to .env.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    project_endpoint: str
    model_deployment: str
    search_endpoint: str
    search_index: str
    search_top_k: int = 5
    search_fallback_top_k: int = 10
    semantic_configuration: str = "shift-manager-v2-semantic"
    vector_field: str = "content_embedding"
    reasoning_effort: str = "low"


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Environment variable {name} is required")
    return value


def load_settings() -> Settings:
    return Settings(
        project_endpoint=_required("FOUNDRY_PROJECT_ENDPOINT"),
        model_deployment=_required("AZURE_AI_MODEL_DEPLOYMENT_NAME"),
        search_endpoint=_required("SEARCH_ENDPOINT").rstrip("/"),
        search_index=_required("SEARCH_INDEX"),
        search_top_k=int(os.environ.get("SEARCH_TOP_K") or 5),
        search_fallback_top_k=int(os.environ.get("SEARCH_FALLBACK_TOP_K") or 10),
        semantic_configuration=os.environ.get("SEARCH_SEMANTIC_CONFIGURATION") or "shift-manager-v2-semantic",
        vector_field=os.environ.get("SEARCH_VECTOR_FIELD") or "content_embedding",
        reasoning_effort=os.environ.get("REASONING_EFFORT") or "low",
    )
