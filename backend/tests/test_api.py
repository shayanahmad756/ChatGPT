import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from fastapi.testclient import TestClient
from ddgs.exceptions import DDGSException, TimeoutException

from backend.app.main import create_app
from backend.app.repositories.chat_repository import ChatRepository
from backend.app.services import graph_service
from backend.app.services.graph_service import close_checkpointer_connection
from backend.app.services.chat_service import ChatService, logger


def tearDownModule():
    close_checkpointer_connection()


class FakeGraph:
    def __init__(self, events=(), error=None):
        self.checkpointer = SimpleNamespace(list=lambda _: iter(()))
        self.events = events
        self.error = error
        self.calls = []

    def stream(self, graph_input, config, stream_mode):
        self.calls.append((graph_input, config, stream_mode))
        yield from self.events
        if self.error:
            raise self.error


class ChatAPITests(unittest.TestCase):
    def setUp(self):
        with graph_service._search_cache_lock:
            graph_service._search_cache.clear()
        self.graph = FakeGraph()
        self.temporary_graph = FakeGraph(
            events=[
                (
                    "messages",
                    (
                        SimpleNamespace(content="Temporary reply", tool_calls=[]),
                        {"langgraph_node": "chat"},
                    ),
                )
            ]
        )
        service = ChatService(
            repository=ChatRepository(self.graph),
            persistent_graph=self.graph,
            temporary_graph=self.temporary_graph,
        )
        self.client = TestClient(create_app(service))

    def tearDown(self):
        self.client.close()
        with graph_service._search_cache_lock:
            graph_service._search_cache.clear()

    def test_health_and_draft_chat(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

        created = self.client.post("/api/chats")
        self.assertEqual(created.status_code, 200)
        chat = created.json()
        self.assertEqual(chat["title"], "New chat")

        detail = self.client.get(f"/api/chats/{chat['id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["messages"], [])

    def test_unknown_chat_and_blank_message_are_rejected(self):
        self.assertEqual(
            self.client.get("/api/chats/missing-chat").status_code,
            404,
        )
        chat = self.client.post("/api/chats").json()
        response = self.client.post(
            f"/api/chats/{chat['id']}/messages",
            json={"text": "   "},
        )
        self.assertEqual(response.status_code, 422)

    def test_persistent_stream_includes_tool_and_token_events(self):
        self.graph.events = [
            (
                "updates",
                {
                    "chat": {
                        "messages": [
                            SimpleNamespace(
                                tool_calls=[
                                    {
                                        "id": "call-1",
                                        "name": "web_search",
                                        "args": {"query": "weather"},
                                    }
                                ]
                            )
                        ]
                    }
                },
            ),
            (
                "updates",
                {
                    "tools": {
                        "messages": [
                            SimpleNamespace(
                                content="Forecast result",
                                tool_call_id="call-1",
                            )
                        ]
                    }
                },
            ),
            (
                "messages",
                (
                    SimpleNamespace(content="It will be sunny.", tool_calls=[]),
                    {"langgraph_node": "chat"},
                ),
            ),
        ]
        chat = self.client.post("/api/chats").json()

        response = self.client.post(
            f"/api/chats/{chat['id']}/messages",
            json={"text": "Weather?"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('event: tool_start\ndata: {"id": "call-1"', response.text)
        self.assertIn('event: tool_end\ndata: {"id": "call-1"', response.text)
        self.assertIn('event: token\ndata: {"text": "It will be sunny."}', response.text)
        self.assertTrue(response.text.rstrip().endswith("event: done\ndata: {}"))

    def test_stream_errors_are_reported_as_sse_events(self):
        self.graph.error = RuntimeError("model unavailable")
        chat = self.client.post("/api/chats").json()

        with self.assertLogs(logger, level="ERROR"):
            response = self.client.post(
                f"/api/chats/{chat['id']}/messages",
                json={"text": "Hello"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("event: error", response.text)
        self.assertIn("event: done", response.text)

    def test_temporary_chat_uses_client_history_without_persisting(self):
        response = self.client.post(
            "/api/chats/temporary-session/messages",
            json={
                "text": "Continue",
                "temporary": True,
                "history": [
                    {"role": "user", "content": "Earlier question"},
                    {"role": "assistant", "content": "Earlier answer"},
                ],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.temporary_graph.calls[0][0],
            {
                "messages": [
                    ("user", "Earlier question"),
                    ("assistant", "Earlier answer"),
                    ("user", "Continue"),
                ]
            },
        )
        self.assertEqual(self.graph.calls, [])
        self.assertIn("Temporary reply", response.text)

    @patch.object(graph_service, "DDGS")
    def test_web_search_retries_transient_failure(self, ddgs_factory):
        first_client = Mock()
        second_client = Mock()
        first_client.text.side_effect = TimeoutException("temporary timeout")
        second_client.text.return_value = [
            {"title": "LangGraph", "href": "https://example.test", "body": "Docs"}
        ]
        ddgs_factory.side_effect = [first_client, second_client]

        with self.assertLogs(graph_service.logger, level="WARNING"):
            result = graph_service.web_search.invoke({"query": "LangGraph"})

        self.assertIn("LangGraph\nhttps://example.test\nDocs", result)
        self.assertEqual(
            ddgs_factory.call_args_list,
            [call(timeout=6), call(timeout=6)],
        )
        self.assertEqual(first_client.text.call_args, call("LangGraph", max_results=3))

    @patch.object(graph_service, "DDGS")
    def test_web_search_surfaces_final_failure(self, ddgs_factory):
        client = Mock()
        client.text.side_effect = TimeoutException("search timed out")
        ddgs_factory.return_value = client

        with self.assertLogs(graph_service.logger, level="ERROR"):
            result = graph_service.web_search.invoke({"query": "LangGraph"})

        self.assertIn("Search failed:", result)
        self.assertEqual(ddgs_factory.call_count, 2)

    @patch.object(graph_service, "DDGS")
    def test_web_search_does_not_retry_no_results(self, ddgs_factory):
        client = Mock()
        client.text.side_effect = DDGSException("No results found.")
        ddgs_factory.return_value = client

        result = graph_service.web_search.invoke({"query": "unknown"})

        self.assertEqual(result, "No search results were found.")
        self.assertEqual(ddgs_factory.call_count, 1)

    @patch.object(graph_service, "DDGS")
    def test_web_search_retries_wrapped_connection_error(self, ddgs_factory):
        first_client = Mock()
        second_client = Mock()
        first_client.text.side_effect = DDGSException(ConnectionError("offline"))
        second_client.text.return_value = [
            {"title": "LangGraph", "href": "https://example.test", "body": "Docs"}
        ]
        ddgs_factory.side_effect = [first_client, second_client]

        with self.assertLogs(graph_service.logger, level="WARNING"):
            result = graph_service.web_search.invoke({"query": "LangGraph connection"})

        self.assertIn("LangGraph\nhttps://example.test\nDocs", result)
        self.assertEqual(ddgs_factory.call_count, 2)

    @patch.object(graph_service, "DDGS")
    def test_web_search_caches_normalized_queries(self, ddgs_factory):
        client = Mock()
        client.text.return_value = [
            {"title": "LangGraph", "href": "https://example.test", "body": "Docs"}
        ]
        ddgs_factory.return_value = client
        with graph_service._search_cache_lock:
            graph_service._search_cache.clear()

        first_result = graph_service.web_search.invoke({"query": "LangGraph Docs"})
        second_result = graph_service.web_search.invoke({"query": "  langgraph   docs "})

        self.assertEqual(first_result, second_result)
        self.assertEqual(ddgs_factory.call_count, 1)
        with graph_service._search_cache_lock:
            graph_service._search_cache.clear()

    @patch.object(graph_service, "DDGS")
    def test_web_search_refreshes_expired_cache_entry(self, ddgs_factory):
        client = Mock()
        client.text.return_value = [
            {"title": "Fresh", "href": "https://example.test", "body": "Updated"}
        ]
        ddgs_factory.return_value = client
        with graph_service._search_cache_lock:
            graph_service._search_cache["langgraph"] = (0, "stale result")

        result = graph_service.web_search.invoke({"query": "LangGraph"})

        self.assertIn("Fresh\nhttps://example.test\nUpdated", result)
        self.assertEqual(ddgs_factory.call_count, 1)

    @patch.object(graph_service, "DDGS")
    def test_web_search_limits_result_snippets(self, ddgs_factory):
        client = Mock()
        client.text.return_value = [
            {"title": "Long result", "href": "https://example.test", "body": "x" * 800}
        ]
        ddgs_factory.return_value = client

        result = graph_service.web_search.invoke({"query": "long result"})

        self.assertEqual(len(result.split("\n")[-1]), 500)


if __name__ == "__main__":
    unittest.main()
