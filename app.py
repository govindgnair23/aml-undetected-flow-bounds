"""Local web app over the typology optimiser.

  python3 app.py            then open http://127.0.0.1:8765

Choose a typology, edit its assumptions, pick scenarios from its library, and see the most that can move
without an alert. Listens on this computer only. Standard library plus the optimiser's own requirements.
To describe scenarios in words as well, see agent.py:  python3 app.py --model provider:model
"""
import argparse
import datetime
import json
import multiprocessing as mp
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agent
from library import YEAR
from model import EXACT_TOL
from scenarios import (ASSUMPTIONS, HERE, LIMITS, PARAMS, TYPES, clean, clean_assumptions, clean_limits, describe,
                       notes, typologies)
from typology import case

VIEWS = {"received": "Money received", "part": "Passed through, some may stay behind", "all": "Passed through, nothing kept"}
EFFORT = {"quick": 8, "thorough": 30}  # seconds per solve; one figure takes several solves
MAX_BODY, MAX_RULES, KEEP = 200_000, 40, 50
CATALOGUE = {t["id"]: t for t in typologies()}
RUNS, LOCK = {}, threading.Lock()


def run_case(job):
    """In a worker process. Never raises: an exception (or SystemExit) here would lose the case silently."""
    t = time.time()
    try:
        r = case(job)[1]
        plan = [dict(day=x.day, account=x.account, kind="out" if x.channel == "DOM" else "cash" if x.channel == "CASH" else "electronic",
                     sender=x.sender, cents=x.amount_cents) for x in r["plan"] or []]
        return job[0], dict(lower=round(r["lower"], 2), upper=round(r["upper"], 2), exact=r["upper"] - r["lower"] <= EXACT_TOL,
                            startup=r["startup"], plan=plan, seconds=round(time.time() - t, 1))
    except BaseException as e:
        return job[0], dict(error=f"{type(e).__name__}: {e}")


def read_setup(body):
    """Validate a whole request: (typology, segment, assumptions, limits, scenarios)."""
    t = CATALOGUE.get(body.get("typology")) if isinstance(body.get("typology"), str) else None
    if not t:
        raise ValueError("unknown typology")
    seg = body.get("segment")
    if not isinstance(seg, str) or seg not in t["segments"]:
        raise ValueError("unknown segment")
    rules = body.get("scenarios")
    if not isinstance(rules, list) or len(rules) > MAX_RULES:
        raise ValueError(f"scenarios must be a list of at most {MAX_RULES}")
    return t, seg, clean_assumptions(body.get("assumptions", {}), t["assumptions"]), clean_limits(body.get("limits")), rules


def check(body):
    """Per scenario: its sentence, or what is wrong with it."""
    t, seg, a, lim, rules = read_setup(body)
    out = []
    for r in rules:
        try:
            c = clean(r)
            problem, note = notes(c, a)
            out.append(dict(text=describe(c), problem=problem, note=note))
        except ValueError as e:
            out.append(dict(text="", problem=str(e), note=""))
    return dict(scenarios=out)


def start(body):
    t, seg, a, lim, rules = read_setup(body)
    effort = body.get("effort", "quick")
    if effort not in EFFORT:
        raise ValueError("unknown effort")
    rules = [clean(r) for r in rules]
    if len({r["id"] for r in rules}) != len(rules):
        raise ValueError("two scenarios share an id")
    for r in rules:
        if notes(r, a)[0]:
            raise ValueError(f"{r['name']}: {notes(r, a)[0]}")
    each = body.get("test_each")
    if each is not None and each not in t["views"]:
        raise ValueError("unknown measure")
    spec = dict(assumptions=a, limits={seg: lim}, rules=[dict(r, X={seg: r["X"]}) for r in rules])
    ids = [r["id"] for r in rules]

    def job(key, keep, view):
        return key, spec, seg, {}, keep, None, view, EFFORT[effort]
    if each:
        jobs = [job(f"without:{i}", [x for x in ids if x != i], each) for i in ids]
    else:
        jobs = [job("none", [], t["views"][0])] + [job(v, ids, v) for v in t["views"]]
    rid = secrets.token_hex(8)
    run = dict(id=rid, state="running", total=len(jobs), results={}, started=time.time(), stop=threading.Event())
    with LOCK:
        for old in RUNS.values():  # one run at a time: a new one replaces it
            old["stop"].set()
        while len(RUNS) >= KEEP:
            RUNS.pop(next(iter(RUNS)))
        RUNS[rid] = run
    threading.Thread(target=work, args=(run, jobs), daemon=True).start()
    return dict(id=rid)


def work(run, jobs):
    with mp.get_context("spawn").Pool(min(4, os.cpu_count() or 1, len(jobs) or 1)) as pool:  # leaving terminates it
        waiting = [pool.apply_async(run_case, (j,)) for j in jobs]
        while waiting and not run["stop"].is_set():
            for w in [w for w in waiting if w.ready()]:
                key, r = w.get()
                run["results"][key] = r
                waiting.remove(w)
            run["stop"].wait(0.1)
    run["seconds"] = round(time.time() - run["started"], 1)
    run["state"] = "stopped" if waiting else "done"


def describe_in_words(body):
    """The agent's proposal for a described rule, with the sentence and warnings the user confirms it by."""
    t, seg, a, lim, _ = read_setup({**body, "scenarios": []})
    text, turns = body.get("text"), body.get("turns", [])
    if not isinstance(text, str) or not 0 < len(text.strip()) <= agent.MAX_TEXT:
        raise ValueError(f"Describe the scenario in at most {agent.MAX_TEXT:,} characters")
    if not isinstance(turns, list) or len(turns) > 5 or not all(
            isinstance(x, list) and len(x) == 2 and all(isinstance(s, str) and 0 < len(s) <= agent.MAX_TEXT for s in x) for x in turns):
        raise ValueError("Start again with a fuller description")
    try:
        out = agent.translate(text.strip(), turns, t["name"])
    except agent.AgentError as e:
        raise ValueError(str(e))
    if out["scenario"]:
        out["text"], (out["problem"], out["note"]) = describe(out["scenario"]), notes(out["scenario"], a)
    return out


def status(rid):
    run = RUNS.get(rid)
    if not run:
        return None
    return dict(id=rid, state=run["state"], total=run["total"], done=len(run["results"]), results=dict(run["results"]),
                seconds=run.get("seconds", round(time.time() - run["started"], 1)))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                     ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                     ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                      "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Only pages served by this app may call it, so another website cannot drive it through the browser."""
        port = self.server.server_address[1]
        ok = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (origin is None or origin in {"http://" + h for h in ok})

    def do_GET(self):
        if not self.local():
            return self.reply(403, dict(error="open the app at 127.0.0.1"))
        files = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/app.css": ("app.css", "text/css")}
        if self.path in files:
            name, kind = files[self.path]
            with open(os.path.join(HERE, "app", name), "rb") as f:
                return self.reply(200, f.read(), kind)
        if self.path == "/api/catalogue":
            return self.reply(200, dict(typologies=list(CATALOGUE.values()), assumptions=ASSUMPTIONS, limits=LIMITS,
                                        params=PARAMS, types=TYPES, views=VIEWS, year=YEAR,
                                        day0=datetime.date(YEAR, 1, 1).isoformat()))
        if self.path == "/api/agent":
            return self.reply(200, agent.status())
        if self.path.startswith("/api/run/"):
            s = status(self.path[len("/api/run/"):])
            return self.reply(200, s) if s else self.reply(404, dict(error="unknown run"))
        self.reply(404, dict(error="not found"))

    def do_POST(self):
        if not self.local() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.reply(403, dict(error="not allowed"))
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 <= n <= MAX_BODY:
                return self.reply(413, dict(error="request too large"))
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("expected an object")
            if self.path == "/api/check":
                return self.reply(200, check(body))
            if self.path == "/api/describe":
                return self.reply(200, describe_in_words(body))
            if self.path == "/api/run":
                return self.reply(200, start(body))
            if self.path == "/api/stop":
                for r in list(RUNS.values()):
                    r["stop"].set()
                return self.reply(200, {})
            self.reply(404, dict(error="not found"))
        except ValueError as e:
            self.reply(400, dict(error=str(e)))


def serve(port):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--model", help="language model for describing scenarios, as provider:model (or set AML_MODEL)")
    args = ap.parse_args()
    if args.model:
        os.environ["AML_MODEL"] = args.model
    server = serve(args.port)
    print(f"Open http://127.0.0.1:{server.server_address[1]}  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
