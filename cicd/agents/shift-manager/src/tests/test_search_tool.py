import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from azure.core.exceptions import HttpResponseError  # noqa: E402

import search_tool  # noqa: E402
from search_tool import NO_RESULTS, DocumentSearch, format_results  # noqa: E402
from settings import Settings  # noqa: E402

SETTINGS = Settings(project_endpoint="https://p", model_deployment="m", search_endpoint="https://s",
                    search_index="idx", search_top_k=3)


def test_labelled_text_is_returned_as_is():
    text = "[NK38-SAM-1-64302 | Rev R003 | page 1 | U1 | Current]\nGo to SAG-7."
    assert format_results([{"content_text": text}]) == text


def test_missing_label_is_built_from_fields():
    out = format_results([{"content_text": "Valve open.", "doc_number": "NK38-OM-1-1", "revision": "R002",
                           "page_number": 4, "unit_scope": "U2", "doc_status": "Current", "content_type": "figure"}])
    assert out == "[NK38-OM-1-1 | Rev R002 | page 4 | U2 | Current | figure]\nValve open."


def test_empty_results():
    assert format_results([]) == NO_RESULTS
    assert format_results([{"content_text": "  "}]) == NO_RESULTS


class _Results:
    def __init__(self, rows):
        self._rows = rows

    def __aiter__(self):
        async def gen():
            for row in self._rows:
                yield row
        return gen()


class _Client:
    def __init__(self, rows=None, error=None):
        self.rows, self.error, self.kwargs = rows or [], error, None

    async def search(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return _Results(self.rows)


def _search(client, query):
    documents = DocumentSearch.__new__(DocumentSearch)
    documents._settings, documents._client = SETTINGS, client
    return asyncio.run(documents.search(query))


def test_search_uses_hybrid_semantic_query():
    client = _Client(rows=[{"content_text": "[A | Rev R1 | page 1 | U1 | Current]\nx"}])
    assert _search(client, "  main steam  ").endswith("x")
    kwargs = client.kwargs
    assert kwargs["search_text"] == "main steam"
    assert kwargs["top"] == 3
    assert kwargs["semantic_configuration_name"] == "shift-manager-v2-semantic"
    assert kwargs["vector_queries"][0].fields == "content_embedding"
    assert "content_text" in kwargs["select"]


def test_blank_query_skips_search():
    client = _Client()
    assert _search(client, "   ") == NO_RESULTS
    assert client.kwargs is None


def test_search_failure_is_reported_not_raised():
    assert "unavailable" in _search(_Client(error=RuntimeError("boom")), "x")


class _SemanticUnavailableClient(_Client):
    def __init__(self, rows):
        super().__init__(rows=rows)
        self.calls = []

    async def search(self, **kwargs):
        self.calls.append(kwargs)
        if "semantic_configuration_name" in kwargs:
            raise HttpResponseError(message="quota exceeded")
        return _Results(self.rows)


def test_semantic_failure_falls_back_to_wider_hybrid_search():
    client = _SemanticUnavailableClient(rows=[{"content_text": "[A | Rev R1 | page 4 | U1 | Current]\nsetpoint"}])
    assert _search(client, "alarm setpoint").endswith("setpoint")
    assert len(client.calls) == 2
    fallback = client.calls[1]
    assert "query_type" not in fallback
    assert fallback["top"] == SETTINGS.search_fallback_top_k


def test_long_query_is_truncated():
    client = _Client()
    _search(client, "a" * 2000)
    assert len(client.kwargs["search_text"]) == search_tool.MAX_QUERY_CHARS
