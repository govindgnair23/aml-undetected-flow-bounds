"""Tests for agent.py without a language model: python3 test_agent.py (seconds). For a real one: python3 eval_agent.py."""
import http.client
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

import agent
import app
from scenarios import clean

GOOD = dict(name="Many senders", type="sender_count", scope="customer", window_days=7, X=8000, k=4)
WORDS = "alert when a customer receives more than $8,000 in a week from at least 4 senders"


def scripted(*answers):
    """A stand-in model that gives these answers in turn, and records what it was sent."""
    seen, left = [], list(answers)
    def reply(messages, info):
        seen.append(messages)
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, left.pop(0) if len(left) > 1 else left[0])])
    return FunctionModel(reply), seen


class Translate(unittest.TestCase):
    def test_valid_answer(self):
        out = agent.translate(WORDS, model=scripted(dict(result="scenario", scenario=GOOD))[0])
        self.assertEqual((out["scenario"]["X"], out["scenario"]["k"], out["scenario"]["window"]), (8000, 4, 7))
        self.assertEqual((out["unstated"], out["unused"]), ([], []))

    def test_invalid_answer_is_sent_back_with_the_reason(self):
        model, seen = scripted(dict(result="scenario", scenario={**GOOD, "window_days": 90}), dict(result="scenario", scenario=GOOD))
        self.assertEqual(agent.translate(WORDS, model=model)["scenario"]["window"], 7)
        self.assertIn("not valid", str(seen[1]))

    def test_never_valid_is_an_error_not_a_scenario(self):
        with self.assertRaises(agent.AgentError):
            agent.translate(WORDS, model=scripted(dict(result="scenario", scenario={**GOOD, "X": -5}))[0])

    def test_question_then_answer(self):
        model, seen = scripted(dict(result="question", message="How many senders?"), dict(result="scenario", scenario=GOOD))
        text = "over $8,000 in a week from many senders, per customer"
        q = agent.translate(text, model=model)
        self.assertEqual((q["result"], q["scenario"]), ("question", None))
        out = agent.translate(text, [(q["message"], "at least 4")], model=model)
        self.assertEqual(out["unstated"], [])
        self.assertIn("at least 4", str(seen[1]))

    def test_unsupported(self):
        out = agent.translate("alert on payments after midnight", model=scripted(dict(result="unsupported", message="No time of day."))[0])
        self.assertEqual((out["result"], out["message"]), ("unsupported", "No time of day."))


class Compare(unittest.TestCase):
    def check(self, text, rule, unstated=(), unused=()):
        got = agent.compare(text, clean(dict(id="A", name="A", **rule)))
        self.assertEqual((tuple(got[0]), tuple(got[1])), (tuple(unstated), tuple(unused)), text)

    def test_numbers(self):
        s = dict(type="sender_count", X=8000, k=4, window=7, scope="customer")
        for t in (WORDS, "customer: more than 8k from more than three senders within 7 days",
                  "over eight thousand dollars from four people in one week per account"):
            self.check(t, s)
        self.check("customer gets over $80,000 from 4 senders weekly", s, ["the amount of $8,000"], ["$80,000"])
        self.check("customer gets over $8,000 from 4 senders in 5 days, 80% new", s, ["the window of 7 days"], ["5 days", "80%"])
        self.check("customer gets lots of money", s, ["the amount of $8,000", "the window of 7 days", "the count of at least 4"])
        self.check("customer gets over $8,000 from more than 4 senders in a week", s, ["the count of at least 4"], ["4"])
        c = dict(type="amount_count", grp="CASH", X=0, k=3, window=10, scope="customer")
        self.check("a customer deposits a lot of cash in 10 days, 3 or more deposits", c, ["that any amount counts, with no minimum"])
        self.check("customer: cash over $500 in 10 days", {**c, "X": 500, "k": 1}, ["that one transaction is enough"])
        p = dict(type="sender_count", X=5000, k=11, window=7, scope="customer")
        self.check("a customer pays more than 10 different people in a week, over $5,000 in total", p, ["that it only watches money coming in"])
        self.check("more than 10 people each pay a customer in a week, over $5,000 in total", p)
        self.check("an account receives over $900 in 3 payments in a day", dict(type="amount_count", grp="OUT", X=900, k=3, window=1, scope="account"),
                   ["that it only watches money going out"])
        f = dict(type="flow_through", src="IN", dst="OUT", x_on="dst", X=10000, p=0.8, window=2, scope="account")
        self.check("80% out within 48 hours, over $10K, per account", f)
        self.check("over 10,000.00 with 0.8 of it out in two days", f, ["whether it is checked per account or per customer"])


class Provider(BaseHTTPRequestHandler):
    """A stand-in OpenAI-compatible service, so the real network path is tested."""
    status, seen = 200, []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Provider.seen.append(body)
        call = dict(id="c1", type="function", function=dict(name=body["tools"][0]["function"]["name"],
                                                            arguments=json.dumps(dict(result="scenario", scenario=GOOD))))
        out = dict(id="x", object="chat.completion", created=0, model="m", choices=[dict(index=0, finish_reason="tool_calls",
                   message=dict(role="assistant", content=None, tool_calls=[call]))]) if self.status == 200 else dict(error=dict(message="secret detail"))
        data = json.dumps(out).encode()
        self.send_response(self.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass


class ThroughTheApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers = [ThreadingHTTPServer(("127.0.0.1", 0), Provider), app.serve(0)]
        for s in cls.servers:
            threading.Thread(target=s.serve_forever, daemon=True).start()
        cls.env = patch.dict(os.environ, AML_MODEL="openai-chat:m", OPENAI_API_KEY="k", AML_OUTPUT="tool",
                             OPENAI_BASE_URL=f"http://127.0.0.1:{cls.servers[0].server_address[1]}/v1")
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()
        for s in cls.servers:
            s.shutdown()
            s.server_close()

    def call(self, method, path, body=None):
        port = self.servers[1].server_address[1]
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
        r = c.getresponse()
        out = r.status, json.loads(r.read())
        c.close()
        return out

    def body(self, **kw):
        t = self.call("GET", "/api/catalogue")[1]["typologies"][0]
        s = t["segments"]["Retail"]
        return dict(typology=t["id"], segment="Retail", assumptions=t["assumptions"], limits=s["limits"], text=WORDS, turns=[], **kw)

    def test_describe(self):
        self.assertTrue(self.call("GET", "/api/agent")[1]["ready"])
        code, out = self.call("POST", "/api/describe", self.body())
        self.assertEqual(code, 200, out)
        self.assertIn("$8,000", out["text"])
        sent = json.dumps(Provider.seen[-1])
        self.assertIn("at least 4 senders", sent)
        self.assertNotIn("30000", sent)  # the setup's limits stay here

    def test_bad_requests(self):
        for bad in (dict(text=""), dict(text="x" * 2000), dict(text=5), dict(turns="x"), dict(turns=[["a"]]), dict(turns=[["a", "b"]] * 9)):
            self.assertEqual(self.call("POST", "/api/describe", {**self.body(), **bad})[0], 400, bad)

    def test_refused_key_is_explained_without_the_providers_text(self):
        with patch.object(Provider, "status", 401):
            code, out = self.call("POST", "/api/describe", self.body())
        self.assertEqual(code, 400)
        self.assertIn("refused the key", json.dumps(out))
        self.assertNotIn("secret", json.dumps(out))

    def test_not_set_up(self):
        with patch.dict(os.environ, AML_MODEL=""):
            self.assertFalse(self.call("GET", "/api/agent")[1]["ready"])
            self.assertEqual(self.call("POST", "/api/describe", self.body())[0], 400)


if __name__ == "__main__":
    unittest.main()
