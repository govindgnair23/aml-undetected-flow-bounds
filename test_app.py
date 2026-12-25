"""Tests for the app: python3 test_app.py (about a minute)."""
import http.client
import json
import threading
import time
import unittest

import app
from engine import Txn, evaluate_scoped
from scenarios import clean, describe, notes, typologies
from typology import NO_HISTORY, load

RULE = dict(id="T1", name="Test", type="flow_through", src="IN", dst="OUT", x_on="dst", window=7, X=10000, p=0.5, scope="customer")


class Scenarios(unittest.TestCase):
    def test_library_is_valid_and_described(self):
        for t in typologies():
            for seg in t["segments"].values():
                for r in seg["scenarios"]:
                    self.assertTrue(describe(clean(r)).startswith("Alert when "))

    def test_bad_scenarios_are_refused(self):
        for bad in (dict(type="nope"), dict(type=["x"]), dict(X="10"), dict(X=True), dict(X=float("nan")), dict(X=0), dict(X=50), dict(X=None),
                    dict(p=0), dict(p=1.2), dict(window=0), dict(window=31), dict(window=2.5), dict(src="HR"), dict(src=[]), dict(x_on="x"),
                    dict(scope="bank"), dict(name=""), dict(name="x" * 200), dict(applies_to=["old"])):
            with self.assertRaises(ValueError, msg=bad):
                clean({**RULE, **bad})
        self.assertNotIn("extra", clean({**RULE, "extra": 1}))

    def test_sender_window_must_cover_the_period(self):
        r = clean(dict(id="S", name="S", type="sender_count", window=7, X=1000, k=5, scope="customer"))
        self.assertTrue(notes(r, dict(window_days=30, account_status="new"))[0])
        self.assertFalse(notes(r, dict(window_days=5, account_status="new"))[0])

    def test_optional_scenarios_stay_out_of_the_reports(self):
        ids = {r["id"] for r in load("typologies/mule.toml")["rules"]}
        self.assertNotIn("M05", ids)
        self.assertIn("M05", {r["id"] for r in load("typologies/mule.toml", ["M05"])["rules"]})

    def test_engine_one_sender_total(self):
        r = clean(dict(id="S", name="S", type="sender_total", window=7, X=1000, scope="customer"))
        def alerts(amounts):
            return bool(evaluate_scoped([r], [Txn(9 + d, "ELEC", c, a, s) for d, c, a, s in amounts], NO_HISTORY)[0])
        self.assertFalse(alerts([(0, 100000, 1, 1), (0, 100000, 1, 2)]))   # exactly at the threshold
        self.assertTrue(alerts([(0, 60000, 1, 1), (3, 60000, 2, 1)]))      # one sender over two accounts
        self.assertFalse(alerts([(0, 60000, 1, 1), (8, 60000, 1, 1)]))     # outside the window


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = app.serve(0)
        cls.port = cls.s.server_address[1]
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown()
        cls.s.server_close()

    def call(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        c.request(method, path, None if body is None else json.dumps(body), {"Content-Type": "application/json", **headers})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def setup_for(self, tid, seg, on=None, **change):
        t = app.CATALOGUE[tid]
        s = t["segments"][seg]
        keep = [r for r in s["scenarios"] if (r["on"] if on is None else r["id"] in on)]
        return dict(typology=tid, segment=seg, assumptions={**t["assumptions"], **change}, limits=s["limits"], scenarios=keep)

    def finish(self, body):
        code, data = self.call("POST", "/api/run", body)
        self.assertEqual(code, 200, data)
        rid = json.loads(data)["id"]
        for _ in range(1200):
            s = json.loads(self.call("GET", "/api/run/" + rid)[1])
            if s["state"] != "running":
                return s
            time.sleep(0.1)
        self.fail("run did not finish")

    def test_refuses_other_sites_and_bad_input(self):
        ok = self.setup_for("mule", "Retail")
        self.assertEqual(self.call("GET", "/", Host="evil.example")[0], 403)
        self.assertEqual(self.call("POST", "/api/run", ok, Origin="http://evil.example")[0], 403)
        self.assertEqual(self.call("POST", "/api/run", ok, **{"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(self.call("GET", "/../library.py")[0], 404)
        for bad in (dict(typology="x"), dict(typology=[]), dict(segment="x"), dict(limits={}), dict(scenarios="x"), dict(effort=[] and 1 or "max"),
                    dict(assumptions=dict(accounts=0)), dict(assumptions=dict(accounts=1.5)), dict(assumptions=dict(colour=1)),
                    dict(assumptions=dict(funding=[])), dict(assumptions=dict(repeats=True, window_days=99)),
                    dict(scenarios=ok["scenarios"][:1] * 2), dict(limits=dict(in_cap=1000, cash_cap=2000, count_cap=10))):
            self.assertEqual(self.call("POST", "/api/run", {**ok, **bad})[0], 400, bad)

    def test_mule_matches_the_report(self):
        s = self.finish(self.setup_for("mule", "Retail"))
        self.assertEqual({k: round(v["upper"]) for k, v in s["results"].items()}, {"none": 30000, "all": 10000, "part": 13750})
        self.assertTrue(all(v["exact"] and v["plan"] for v in s["results"].values()))

    def test_optional_scenario_binds(self):
        on = [r["id"] for r in app.CATALOGUE["mule"]["segments"]["Retail"]["scenarios"] if r["on"]] + ["M05"]
        s = self.finish(self.setup_for("mule", "Retail", on=on))
        # 5 senders of $1,500 and $15,000 cash come in; at most half may leave
        self.assertEqual(round(s["results"]["part"]["upper"]), 11250)
        self.assertTrue(s["results"]["part"]["exact"])

    def test_no_scenarios_and_test_each(self):
        s = self.finish(self.setup_for("mule", "Retail", on=[]))
        self.assertEqual(round(s["results"]["all"]["upper"]), 30000)
        s = self.finish({**self.setup_for("mule", "Retail", on=["R15", "M03"]), "test_each": "all"})
        self.assertEqual(set(s["results"]), {"without:R15", "without:M03"})

    def test_a_new_run_replaces_the_old_one(self):
        first = json.loads(self.call("POST", "/api/run", self.setup_for("trafficking", "Retail"))[1])["id"]
        self.finish(self.setup_for("mule", "Retail", on=["R15"]))
        self.assertEqual(json.loads(self.call("GET", "/api/run/" + first)[1])["state"], "stopped")


if __name__ == "__main__":
    unittest.main()
