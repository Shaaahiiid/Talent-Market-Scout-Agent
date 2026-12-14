import unittest
from unittest.mock import patch, Mock
from langgraph.types import Command
from app import process
from scout.agent import build_graph, LiveModel
from scout.jobs import make_tool
from scout.practice import PracticeModel, practice_fetch


class WorkflowTests(unittest.TestCase):
    def test_clear(self):
        out = process(
            dict(action="start", mode="practice", request="Data Analyst, Bangalore")
        )
        self.assertEqual(out["brief"]["insights"][0]["count"], 6)
        self.assertIn("INR", out["brief"]["salary_band"])
        self.assertIn("4/6", out["markdown"])
        self.assertIn("Offline practice", out["markdown"])

    def test_pause_and_resume(self):
        out = process(dict(action="start", mode="practice", request="Engineer, Texas"))
        self.assertEqual(len(out["questions"]), 2)
        vague = process(
            dict(action="resume", token=out["token"], answers=["unsure", "unsure"])
        )
        self.assertEqual(vague["token"], out["token"])
        final = process(
            dict(
                action="resume",
                token=out["token"],
                answers=["Software engineering", "Austin"],
            )
        )
        self.assertIn("3 search rounds", final["markdown"])
        self.assertIn("was not reached", final["markdown"])
        self.assertIn("unsure", final["markdown"])

    def test_api_outage(self):
        graph = build_graph(
            PracticeModel(), lambda *args: ([], "Jobs API unavailable.")
        )
        run = graph.invoke(
            {"request": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "0"}}
        )
        self.assertEqual(run["rounds"], 3)
        self.assertEqual(run["brief"]["sources"], {})
        self.assertIn("Jobs API unavailable.", run["brief"]["notes"])

    def test_large_batch(self):
        model = PracticeModel()
        sizes = []
        analyse = model.analyse

        def record(i, b):
            sizes.append(len(b))
            return analyse(i, b)

        model.analyse = record
        row = practice_fetch("Data Analyst", "Bangalore", 30, 1)[0][0]
        rows = [
            dict(
                row,
                id=str(i),
                description=f"Requires SQL, Postgres, PostgreSQL, Skill{i}.",
            )
            for i in range(205)
        ]
        graph = build_graph(model, lambda *a: (rows, ""))
        run = graph.invoke(
            {"request": "Data Analyst, Bangalore"}, {"configurable": {"thread_id": "1"}}
        )
        self.assertEqual(sum(sizes), 205)
        self.assertLessEqual(max(sizes), 12)
        self.assertIn(
            "PostgreSQL appears in 205 ads.",
            [i["finding"] for i in run["brief"]["insights"]],
        )

    @patch.dict("os.environ", ADZUNA_APP_ID="test", ADZUNA_APP_KEY="test")
    @patch("scout.jobs.httpx.get")
    def test_api_adapter(self, get):
        get.return_value = Mock(status_code=200)
        get.return_value.json.return_value = {
            "results": [
                {
                    "id": 42,
                    "title": "Developer",
                    "salary_min": 10,
                    "salary_max": 20,
                    "salary_is_predicted": "1",
                    "description": "Test",
                }
            ]
        }
        rows, msg = make_tool("in").invoke(
            dict(title="Developer", location="Pune", days=30, page=1)
        )
        self.assertFalse(msg)
        self.assertEqual(rows[0]["id"], "42")
        self.assertFalse(rows[0]["disclosed"])
        self.assertEqual(get.call_args.kwargs["params"]["where"], "Pune")

    @patch.dict("os.environ", GROQ_API_KEY="test")
    def test_live_schema_binding(self):
        from scout.models import Intake

        model = LiveModel().llm
        self.assertTrue(model.bind_tools([make_tool("in")], tool_choice="search_jobs"))
        self.assertTrue(model.with_structured_output(Intake, method="function_calling"))


class HttpTests(unittest.TestCase):
    def exchange(self, raw):
        import io
        from app import Handler
        from types import SimpleNamespace
        from unittest.mock import Mock

        sock = Mock()
        sock.makefile.return_value = io.BytesIO(raw)
        Handler(sock, ("127.0.0.1", 10000), SimpleNamespace(server_port=8000))
        return b"".join(c.args[0] for c in sock.sendall.call_args_list)

    def test_index_and_submission(self):
        import json

        page = self.exchange(b"GET / HTTP/1.1\r\nHost: localhost:8000\r\n\r\n")
        self.assertIn(b"Offline practice", page)
        data = json.dumps(
            dict(action="start", mode="practice", request="Engineer, Texas")
        ).encode()
        head = f"POST /run HTTP/1.1\r\nHost: localhost:8000\r\nContent-Length: {len(data)}\r\n\r\n".encode()
        self.assertIn(b'"questions"', self.exchange(head + data))


class ProviderTests(unittest.TestCase):
    def test_invalid_tool_arguments_use_validated_json(self):
        from scout.models import Intake

        model = LiveModel.__new__(LiveModel)
        model.llm = Mock()
        model.llm.with_structured_output.return_value.invoke.return_value = None
        model.llm.bind.return_value.invoke.return_value.content = (
            '{"role":"Analyst","country":"in","location":"Pune"}'
        )
        self.assertEqual(model.structured(Intake, "Interpret", []).location, "Pune")

    def test_connection_and_auth_errors(self):
        import httpx
        from groq import APIConnectionError, AuthenticationError
        from scout.agent import model_error

        request = httpx.Request("POST", "https://example.test")
        self.assertIn(
            "connect to Groq", model_error(APIConnectionError(request=request))
        )
        response = httpx.Response(401, request=request)
        self.assertIn(
            "401",
            model_error(
                AuthenticationError("Private error text", response=response, body=None)
            ),
        )


class AmbiguousRequestTests(unittest.TestCase):
    def test_overconfident_model_pauses_before_fetch(self):
        from scout.models import Intake

        model = PracticeModel()
        model.intake = lambda request, qa: Intake(
            role="Software Engineer", location="Austin" if qa else "Texas", country="us"
        )
        fetch = Mock(side_effect=practice_fetch)
        graph = build_graph(model, fetch)
        config = {"configurable": {"thread_id": "ambiguous-live-regression"}}
        state = graph.invoke({"request": "Engineer, Texas"}, config)
        self.assertTrue(state["__interrupt__"])
        fetch.assert_not_called()
        state = graph.invoke(Command(resume=["Software engineering", "Austin"]), config)
        self.assertIn("Austin", state["brief"]["summary"])
        self.assertTrue(
            any("Software engineering" in line for line in state["brief"]["notes"])
        )
