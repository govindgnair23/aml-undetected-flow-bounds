"""Scenarios as structured data: what kinds exist, how to check one, and how to say one in plain English.

A scenario is a flat dict, for example
  {"id": "M03", "name": "Pass-through", "type": "flow_through", "src": "IN", "dst": "OUT", "x_on": "dst",
   "window": 7, "X": 10000, "p": 0.5, "scope": "customer"}
clean() is the only way into the optimiser from outside: it accepts these fields, rejects everything else and
explains why. describe() turns the result back into a sentence. Together they are the contract for anything
that writes scenarios, a person or an agent: produce the dict, pass clean(), confirm the sentence.
"""
import glob
import math
import os

from library import library
from typology import SENDER_RULES, limits_for, load

HERE = os.path.dirname(os.path.abspath(__file__))
GROUP = {"CASH": "cash deposits", "CASHB": "cash deposits of $8,000 to $9,999", "ELEC": "electronic credits",
         "OUT": "payments out", "IN": "money in", "INTL": "international wires out"}
PARAMS = {
    "X": dict(label="Amount over", unit="$", min=0, max=100_000_000, step=100),
    "k": dict(label="At least", unit="count", min=1, max=10_000, step=1),
    "p": dict(label="Share", unit="%", min=0.01, max=1, step=0.01),
    "window": dict(label="Days", unit="days", min=1, max=30, step=1),
}
# type -> the group fields it needs, the numbers it needs, and what it is for
TYPES = {
    "amount_count": dict(groups=["grp"], params=["X", "k"], about="a total above X made of at least k transactions"),
    "amount_share": dict(groups=["num", "den"], params=["X", "p"], about="a total above X that is more than a share p of another total"),
    "flow_through": dict(groups=["src", "dst"], params=["X", "p"], about="money out that is at least a share p of money in"),
    "sender_count": dict(groups=[], params=["X", "k"], about="electronic credits above X from at least k senders"),
    "sender_share": dict(groups=[], params=["X", "p"], about="electronic credits above X with one sender above a share p"),
    "sender_total": dict(groups=[], params=["X"], about="one sender paying in more than X"),
}
STATUSES = ("established", "new", "dormant")
ASSUMPTIONS = {
    "window_days": dict(label="Episode length", unit="days", min=1, max=21, help="Money arrives and leaves inside this many days"),
    "accounts": dict(label="Accounts held", unit="", min=1, max=6, help="Accounts the customer has"),
    "sender_limit": dict(label="Most one sender pays in", unit="$", min=0, max=100_000_000, help="Per period, electronic only. 0 = no limit"),
    "payment_limit": dict(label="Largest electronic payment", unit="$", min=0, max=100_000_000, help="0 = no limit"),
    "payments_per_day": dict(label="Electronic payments per day", unit="", min=0, max=1000, help="Most received in a day. 0 = no limit"),
    "own_transfers": dict(label="Can move money between own accounts", choice="bool", help="The scenarios ignore these transfers"),
    "account_status": dict(label="Account status", choice=list(STATUSES), help="Some scenarios only watch new or dormant accounts"),
    "funding": dict(label="Money arrives as", choice="funding", help=""),
}
LIMITS = {
    "in_cap": dict(label="Money in, 30 days", unit="$", min=100, max=100_000_000),
    "cash_cap": dict(label="Cash part of that", unit="$", min=0, max=100_000_000),
    "count_cap": dict(label="Transactions, 30 days", unit="", min=2, max=5000),
}


def number(v, name, lo, hi, whole=False):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ValueError(f"{name} must be a number")
    if not lo <= v <= hi:
        raise ValueError(f"{name} must be between {lo:,} and {hi:,}")
    if whole and v != int(v):
        raise ValueError(f"{name} must be a whole number")
    return int(v) if v == int(v) else float(v)


def clean(rule):
    """A checked copy of a scenario holding only known fields. Raises ValueError with a reason to show the user."""
    if not isinstance(rule, dict):
        raise ValueError("a scenario must be an object")
    ty = rule.get("type")
    if not isinstance(ty, str) or ty not in TYPES:
        raise ValueError(f"unknown kind of scenario; choose from {', '.join(TYPES)}")
    out = {"type": ty}
    for f, most in (("id", 12), ("name", 120)):
        if not isinstance(rule.get(f), str) or not 0 < len(rule[f]) <= most:
            raise ValueError(f"{f} must be text of at most {most} characters")
        out[f] = rule[f]
    for g in TYPES[ty]["groups"]:
        if not isinstance(rule.get(g), str) or rule[g] not in GROUP:
            raise ValueError(f"{g} must be one of {', '.join(GROUP)}")
        out[g] = rule[g]
    for q in TYPES[ty]["params"]:
        m = PARAMS[q]
        out[q] = number(rule.get(q), m["label"].lower(), m["min"], m["max"], whole=q != "p")
    if 0 < out["X"] < 100 or (out["X"] == 0 and ty != "amount_count"):
        raise ValueError("the amount must be at least $100")
    if ty == "flow_through":
        if rule.get("x_on") not in ("src", "dst"):
            raise ValueError("x_on must be src or dst")
        out["x_on"] = rule["x_on"]
    w = rule.get("window")
    out["window"] = "month" if w == "month" else number(w, "days", 1, 30, whole=True)
    if rule.get("scope") not in ("account", "customer"):
        raise ValueError("scope must be account or customer")
    out["scope"] = rule["scope"]
    if ty == "sender_total" and out["scope"] != "customer":
        raise ValueError("this scenario is checked per customer only")
    if rule.get("applies_to"):
        if not isinstance(rule["applies_to"], list) or not all(s in STATUSES for s in rule["applies_to"]):
            raise ValueError(f"applies_to must list {', '.join(STATUSES)}")
        out["applies_to"] = list(rule["applies_to"])
    return out


def describe(r):
    """A cleaned scenario as one sentence."""
    X, w = f"${r['X']:,}", r["window"]
    when = "in a calendar month" if w == "month" else "in one day" if w == 1 else f"in any {w} days"
    pct = f"{r['p'] * 100:g}%" if "p" in r else ""
    ty = r["type"]
    if ty == "amount_count":
        g = GROUP[r["grp"]]
        s = f"there are at least {r['k']} {g} {when}" + (f", totalling more than {X}" if r["X"] else "")
        if r["grp"] == "IN":
            s = s.replace("money in", "incoming payments", 1)
    elif ty == "amount_share":
        s = f"{GROUP[r['num']]} total more than {X} {when} and are more than {pct} of {GROUP[r['den']]}"
    elif ty == "flow_through":
        s = f"{GROUP[r[r['x_on']]]} {'comes to' if r[r['x_on']] == 'IN' else 'total'} more than {X} {when}, and {GROUP[r['dst']]} are at least {pct} of {GROUP[r['src']]}"
    elif ty == "sender_count":
        s = f"electronic credits total more than {X} {when} and come from at least {r['k']} different senders"
    elif ty == "sender_share":
        s = f"electronic credits total more than {X} {when} and one sender is more than {pct} of them"
    else:
        s = f"one sender's electronic credits total more than {X} {when}"
    each = "within one account" if r["scope"] == "account" else "over all accounts"
    only = f" Only for {' or '.join(r['applies_to'])} accounts." if r.get("applies_to") else ""
    return f"Alert when {s}, {each}.{only}"


def notes(r, a):
    """(problem, note): why a scenario cannot run under these assumptions, or why it does nothing."""
    if r["type"] in SENDER_RULES and (r["window"] == "month" or r["window"] < a["window_days"]):
        return f"Needs a window of at least {a['window_days']} days here, in days rather than calendar months.", ""
    if "INTL" in (r.get("grp"), r.get("src"), r.get("dst"), r.get("num"), r.get("den")):
        return "", "Never fires here: international wires are not modelled."
    if a["account_status"] not in r.get("applies_to", [a["account_status"]]):
        return "", f"Not active: the account status is {a['account_status']}."
    return "", ""


def clean_assumptions(given, base):
    """Checked assumptions: every key of the typology's own set, nothing else. Whether it repeats is fixed."""
    if not isinstance(given, dict) or set(given) - set(base):
        raise ValueError("unknown assumption")
    a = dict(base, **given)
    a["repeats"], out = base["repeats"], {}
    for k, v in a.items():
        m = ASSUMPTIONS.get(k)
        if k == "repeats":
            out[k] = v
        elif k == "window_days" and base["repeats"]:
            out[k] = 30
        elif m.get("choice") == "bool":
            if not isinstance(v, bool):
                raise ValueError(f"{m['label']}: yes or no")
            out[k] = v
        elif m.get("choice") == "funding":
            if not isinstance(v, list) or not v or not all(x in ("electronic", "cash") for x in v):
                raise ValueError("Money must arrive as electronic, cash or both")
            out[k] = sorted(set(v), reverse=True)
        elif "choice" in m:
            if v not in m["choice"]:
                raise ValueError(f"{m['label']}: choose from {', '.join(m['choice'])}")
            out[k] = v
        else:
            out[k] = number(v, m["label"], m["min"], m["max"], whole=True)
    return out


def clean_limits(given):
    if not isinstance(given, dict) or set(given) != set(LIMITS):
        raise ValueError("customer limits must be " + ", ".join(m["label"] for m in LIMITS.values()))
    out = {k: number(given[k], m["label"], m["min"], m["max"], whole=True) for k, m in LIMITS.items()}
    if out["cash_cap"] > out["in_cap"]:
        raise ValueError("The cash limit cannot be above the limit on money in")
    return out


def typologies():
    """Everything the app shows, from typologies/*.toml: assumptions, customer limits, and the scenario library."""
    out = []
    for path in sorted(glob.glob(os.path.join(HERE, "typologies", "*.toml"))):
        spec = load(path, "all")
        t = dict(id=os.path.splitext(os.path.basename(path))[0], name=spec["name"], question=spec["question"],
                 assumptions=spec["assumptions"], views=spec["views"], missing=spec.get("missing", []), segments={})
        for seg in spec["segments"]:
            lib, scen = {r["id"]: r for r in library(seg)}, []
            for r in spec["rules"]:
                full = dict(r, X=r["X"][seg]) if "type" in r else dict(lib[r["id"]], scope=r["scope"])
                scen.append(dict(clean(full), on=not r.get("optional", False), basis=r.get("basis", ""),
                                 source="typology" if "type" in r else "library"))
            lim = limits_for(spec, seg)
            t["segments"][seg] = dict(limits={k: lim[k] for k in LIMITS}, scenarios=scen)
        out.append(t)
    return out
