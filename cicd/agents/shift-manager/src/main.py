"""Shift Manager hosted agent: Microsoft Agent Framework served over the Foundry Responses protocol (port 8088)."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Annotated

from agent_framework import Agent, tool
from agent_framework.foundry import FoundryChatClient
from agent_framework_foundry_hosting import ResponsesHostServer
from azure.identity import DefaultAzureCredential
from azure.identity.aio import DefaultAzureCredential as AsyncDefaultAzureCredential
from dotenv import load_dotenv
from pydantic import Field

from search_tool import DocumentSearch
from settings import load_settings

INSTRUCTIONS_PATH = Path(__file__).with_name("instructions.md")
# In Foundry the agent's managed identity is used. Locally the developer CLI login is, and az can be slow to start.
CLI_PROCESS_TIMEOUT = 30


def build_agent() -> Agent:
    settings = load_settings()
    instructions = INSTRUCTIONS_PATH.read_text(encoding="utf-8").strip()
    documents = DocumentSearch(settings, AsyncDefaultAzureCredential(process_timeout=CLI_PROCESS_TIMEOUT))

    @tool(
        name="search_station_documents",
        description=(
            "Search the station's controlled documents (line-ups, alarm responses, operating manuals, drawings, "
            "flowsheets, forms, shift logs). Read-only. Each result starts with its source label "
            "[document number | Rev | page | unit | status], plus '| figure' for images."
        ),
    )
    async def search_station_documents(
        query: Annotated[str, Field(description="Key terms: equipment tag, system, unit, document type, or an exact identifier")],
    ) -> str:
        return await documents.search(query)

    client = FoundryChatClient(
        project_endpoint=settings.project_endpoint,
        model=settings.model_deployment,
        credential=DefaultAzureCredential(process_timeout=CLI_PROCESS_TIMEOUT),
    )
    return Agent(
        client=client,
        name="shiftmanager-hosted",
        instructions=instructions,
        tools=[search_station_documents],
        # One tool call at a time: with parallel calls on, the model sometimes wraps its searches in a made-up
        # "multi_tool_use.parallel" call that never runs, then answers "No source found".
        default_options={"store": False, "reasoning": {"effort": settings.reasoning_effort},
                         "allow_multiple_tool_calls": False},
    )


async def main() -> None:
    load_dotenv()
    logging.basicConfig(level=logging.INFO)
    await ResponsesHostServer(build_agent()).run_async()


if __name__ == "__main__":
    asyncio.run(main())
