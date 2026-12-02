"""Read-only search over the station document index (Azure AI Search, hybrid + semantic ranking).

Each indexed chunk's content_text already starts with its source label, for example
"[NK38-SAM-1-64302 | Rev R003 | page 1 | U1 | Current]", which the instructions tell the model to cite.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable

from azure.core.credentials_async import AsyncTokenCredential
from azure.core.exceptions import HttpResponseError
from azure.search.documents.aio import SearchClient
from azure.search.documents.models import QueryType, VectorizableTextQuery

from settings import Settings

LOGGER = logging.getLogger("shift_manager.search")

NO_RESULTS = "No results for this query. Try the exact identifier on its own, or rephrase with the system name and document type."
UNAVAILABLE = "Document search is unavailable right now; no documents were read."
SELECT_FIELDS = ["content_id", "content_text", "doc_number", "revision", "page_number", "unit_scope", "doc_status",
                 "content_type"]
MAX_QUERY_CHARS = 500


def format_results(results: Iterable[dict[str, Any]]) -> str:
    """Join result texts, each led by its source label; adds the label from fields when a text lacks one."""
    chunks: list[str] = []
    for result in results:
        text = str(result.get("content_text") or "").strip()
        if not text:
            continue
        if not text.startswith("["):
            label = " | ".join(str(v) for v in (result.get("doc_number"), f"Rev {result.get('revision')}",
                                                f"page {result.get('page_number')}", result.get("unit_scope"),
                                                result.get("doc_status")) if v)
            if result.get("content_type") == "figure":
                label += " | figure"
            text = f"[{label}]\n{text}"
        chunks.append(text)
    return "\n\n---\n\n".join(chunks) if chunks else NO_RESULTS


class DocumentSearch:
    def __init__(self, settings: Settings, credential: AsyncTokenCredential) -> None:
        self._settings = settings
        self._client = SearchClient(settings.search_endpoint, settings.search_index, credential)

    async def search(self, query: str) -> str:
        query = (query or "").strip()[:MAX_QUERY_CHARS]
        if not query:
            return NO_RESULTS
        try:
            rows = await self._query(query, semantic=True)
        except HttpResponseError as error:
            # Semantic ranking can be unavailable (for example the free monthly quota is used up, HTTP 402).
            # Plain hybrid search still finds the document but often ranks its title page above the page
            # with the answer, so the fallback returns more results.
            LOGGER.warning("Semantic ranking failed (%s); retrying as hybrid search", error.status_code)
            try:
                rows = await self._query(query, semantic=False)
            except Exception:
                LOGGER.exception("Document search failed")
                return UNAVAILABLE
        except Exception:
            LOGGER.exception("Document search failed")
            return UNAVAILABLE
        LOGGER.info("search hits=%d", len(rows))
        return format_results(rows)

    async def _query(self, query: str, *, semantic: bool) -> list[dict[str, Any]]:
        settings = self._settings
        options: dict[str, Any] = {}
        top = settings.search_top_k if semantic else max(settings.search_top_k, settings.search_fallback_top_k)
        if semantic:
            options = {"query_type": QueryType.SEMANTIC, "semantic_configuration_name": settings.semantic_configuration}
        results = await self._client.search(
            search_text=query,
            vector_queries=[VectorizableTextQuery(text=query, k_nearest_neighbors=50, fields=settings.vector_field)],
            select=SELECT_FIELDS,
            top=top,
            **options,
        )
        return [dict(row) async for row in results]

    async def close(self) -> None:
        await self._client.close()
