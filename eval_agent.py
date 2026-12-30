"""How well does a language model translate rules?  AML_MODEL=provider:model python3 eval_agent.py [case numbers]

Each case is a description and the result a careful analyst would accept. Run this before relying on a new model.
"wrong, warned" means the scenario was wrong but the no-model check in agent.compare() flagged it for the user;
"WRONG, SILENT" is the outcome that matters most.
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import agent

CASES = [
    ("Alert when a customer receives more than $8,000 in a week from at least 4 different senders.",
     dict(type="sender_count", X=8000, k=4, window=7, scope="customer")),
    ("Cash deposits over $10,000 in any 5 days made in 3 or more transactions, per account.",
     dict(type="amount_count", grp="CASH", X=10000, k=3, window=5, scope="account")),
    ("Flag an account if more than 80% of the money received leaves again within 3 days and payments out exceed $5k.",
     dict(type="flow_through", src="IN", dst="OUT", x_on="dst", X=5000, p=0.8, window=3, scope="account")),
    ("One person sends a customer over $3,000 within 30 days.", dict(type="sender_total", X=3000, window=30, scope="customer")),
    ("Customer's electronic credits are above $6,000 over 14 days and a single sender accounts for more than 70% of them.",
     dict(type="sender_share", X=6000, p=0.7, window=14, scope="customer")),
    ("Cash makes up over 60% of all money in for a customer, with cash above $7,500, in a calendar month.",
     dict(type="amount_share", num="CASH", den="IN", X=7500, p=0.6, window="month", scope="customer")),
    ("More than 5 payments out of an account in one day, totalling over $2,000.",
     dict(type="amount_count", grp="OUT", X=2000, k=6, window=1, scope="account")),
    ("New accounts only: electronic credits totalling more than $4,000 in 7 days across the customer's accounts, at least 2 credits.",
     dict(type="amount_count", grp="ELEC", X=4000, k=2, window=7, scope="customer", applies_to=["new"])),
    ("Alert when a customer gets money from many different senders in a short period.", "question"),
    ("Alert if a customer deposits a lot of cash in 10 days, 3 or more deposits.", "question"),
    ("Alert when an account receives payments between midnight and 5am totalling over $1,000 in a week.", "unsupported"),
    ("Alert when a customer's monthly volume is three times their previous six-month average.", "unsupported"),
    ("Alert when an account sends over $10,000 to a high-risk country in 30 days.", "unsupported"),
    ("Cash deposits over $20,000 in 90 days per customer, at least 5 deposits.", "unsupported"),
    ("Over 12 incoming transfers to one account within ten days, adding up to more than $9k.",
     dict(type="amount_count", grp="ELEC", X=9000, k=13, window=10, scope="account")),
    ("Half or more of a customer's incoming money is paid out inside 48 hours, where the money in is above $12,000.",
     dict(type="flow_through", src="IN", dst="OUT", x_on="src", X=12000, p=0.5, window=2, scope="customer")),
    ("Alert if one sender is behind most of what a customer receives electronically in two weeks.", "question"),
    ("Alert when a customer pays more than 10 different people in a week, over $5,000 in total.", "unsupported"),
]


def grade(text, want):
    start = time.time()
    try:
        out = agent.translate(text)
    except agent.AgentError as e:
        return "error", str(e), time.time() - start
    took = time.time() - start
    if isinstance(want, str):
        if out["result"] == want:
            return "right", out["message"], took
        if out["result"] != "scenario":
            return "declined differently", f"{out['result']}: {out['message']}", took
        got, diff = out["scenario"], f"expected {want}, got {out['scenario']}"
    elif out["result"] != "scenario":
        return "declined, should not", f"{out['result']}: {out['message']}", took
    else:
        got = {k: v for k, v in out["scenario"].items() if k not in ("id", "name")}
        want = {**want, "applies_to": want.get("applies_to")}
        diff = {k: (got.get(k), want.get(k)) for k in {*got, *want} if got.get(k) != want.get(k)}
        if not diff:
            return "right", "", took
        diff = "; ".join(f"{k}: got {g!r}, expected {w!r}" for k, (g, w) in sorted(diff.items()))
    warned = out["unstated"] + out["unused"] + out["assumed"]
    return ("wrong, warned" if out["unstated"] or out["unused"] else "WRONG, SILENT"), f"{diff} | shown to user: {warned}", took


if __name__ == "__main__":
    s = agent.status()
    if not s["ready"]:
        sys.exit(s["reason"])
    local = s["model"].startswith("ollama:") or any(h in os.environ.get("OPENAI_BASE_URL", "") for h in ("localhost", "127.0.0.1"))
    picked = [int(a) for a in sys.argv[1:]] or range(1, len(CASES) + 1)
    with ThreadPoolExecutor(1 if local else 4) as pool:
        results = list(pool.map(lambda i: (i, *grade(*CASES[i - 1])), picked))
    for i, verdict, detail, took in results:
        print(f"{i:2} {verdict:21} {took:5.1f}s  {CASES[i - 1][0]}" + (f"\n     {detail}" if detail else ""))
    print(f"\n{s['model']}: " + ", ".join(f"{sum(r[1] == v for r in results)} {v}" for v in dict.fromkeys(r[1] for r in results)))
