"""Full report for one typology file (see typology.py)."""
import multiprocessing as mp
import os
import time

from model import EXACT_TOL as T
from typology import VIEWS, case, limits_for, money, rng, rules_for, write_plan

NAMES = {"sender_limit": "Most one sender pays in", "payment_limit": "Largest single electronic payment",
         "payments_per_day": "Most electronic payments in a day"}
HARDER = {"all": 0, "part": 1, "received": 2}  # a plan for one view is also a plan for every later one


def looser(x, y, A):
    """Every plan for case x is also a plan for case y."""
    (s1, ids1, sc1, lv1, c1), (s2, ids2, sc2, lv2, c2) = x, y
    if s1 != s2 or sc1 != sc2 or not set(ids2) <= set(ids1) or HARDER[lv1] > HARDER[lv2]:
        return False
    a, b, big = dict(A, **dict(c1)), dict(A, **dict(c2)), float("inf")
    return all((a[k] or big) <= (b[k] or big) if k in NAMES else a[k] <= b[k] if k in ("accounts", "own_transfers")
               else a[k] == b[k] for k in A)


def cut(inh, r):
    a, b = max(0, 1 - r["upper"] / inh["upper"]), 1 - r["lower"] / inh["upper"]
    return f"{a:.0%}" if r["upper"] - r["lower"] <= T else f"{a:.0%} – {b:.0%}"


def write(path, spec, scope=None):
    t0, segs, A = time.time(), spec["segments"], spec["assumptions"]
    LEAVES = [(v, VIEWS[v]) for v in spec["views"]]
    sweeps = dict(spec["sweeps"])
    ACCOUNTS = sweeps.pop("accounts")
    outs = [v for v in LEAVES if v[0] != "received"]
    main = "part"
    period = "month" if A["repeats"] else "episode"
    every = [r["id"] for r in spec["rules"]]
    added = [r["id"] for r in spec["rules"] if r.get("added")]
    lib = [i for i in every if i not in added]
    live = [r["id"] for r in rules_for(spec, segs[0], A["account_status"])]
    jobs = {}

    def k(seg, ids=None, sc=scope, lv="part", **change):
        """Key of a case, queued once however many tables use it."""
        change = {c: v for c, v in change.items() if v != A[c]}
        ids = tuple(i for i in every if ids is None or i in ids)
        key = (seg, ids, sc, lv, tuple(sorted(change.items())))
        jobs[key] = (key, spec, seg, change, ids, sc, lv)
        return key

    by_status = any("applies_to" in r for r in spec["rules"])
    combos = [("Library rules only", lib)] + [(f"+ {i}", lib + [i]) for i in added if i in live]
    pair = [r["id"] for r in spec["rules"] if r.get("type") in ("sender_count", "sender_share")]
    if len(pair) == 2:
        combos.append((f"+ {pair[0]} and {pair[1]}", lib + pair))
    combos.append(("All rules", every))
    S = {}
    for s in segs:
        S[s] = dict(
            inh=k(s, (), lv="all"),
            head={(n, lv): k(s, ids, sc, lv) for lv, _ in LEAVES for n, ids, sc in
                  (("lib", lib, scope), ("all", every, scope), ("cust", every, "customer"))},
            acc={(lv, n, m): k(s, lib, sc, lv, accounts=m, own_transfers=tr) for lv, _ in outs for m in ACCOUNTS
                 for n, sc, tr in (("sep", "account", False), ("own", "account", True), ("cust", "customer", True))},
            combo={(n, v): k(s, ids, sender_limit=v) for n, ids in combos for v in (A["sender_limit"], 0)},
            sweep={(n, lv, v): k(s, lv=lv, **{n: v}) for n, vs in sweeps.items() for lv, _ in LEAVES for v in vs},
            drop={i: k(s, [x for x in every if x != i]) for i in live},
            only={i: k(s, [i]) for i in live},
            status={(lv, st): k(s, lv=lv, account_status=st) for lv, _ in LEAVES for st in ("established", "new", "dormant")} if by_status else {})
    print(f"{len(jobs)} cases", flush=True)
    R = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for key, r in pool.imap_unordered(case, jobs.values()):
            R[key] = r
        # cases still more than 2% apart get a second, longer try
        wide = [job + (60,) for key, job in jobs.items() if R[key]["lower"] < 0.98 * R[key]["upper"]]
        print(f"{time.time() - t0:.0f}s; second try for {len(wide)}", flush=True)
        for key, r in pool.imap_unordered(case, wide):
            old = R[key]
            R[key] = dict(r if r["lower"] > old["lower"] else old, upper=min(r["upper"], old["upper"]))
        for key, r in R.items():
            if r["upper"] - r["lower"] > T:
                print("range:", key, rng(r), flush=True)

    bad = [f"no verified plan: {key}" for key, r in R.items() if r["plan"] is None]

    def le(x, y):
        if R[x]["lower"] > R[y]["upper"] + T:
            bad.append(f"{x} should not exceed {y}")
    for s in segs:
        c = S[s]
        for lv, _ in LEAVES:
            le(c["head"][("all", lv)], c["head"][("lib", lv)])
            le(c["head"][("cust", lv)], c["head"][("all", lv)])
            for m in ACCOUNTS if lv != "received" else ():
                le(c["acc"][(lv, "sep", m)], c["acc"][(lv, "own", m)])
                le(c["acc"][(lv, "cust", m)], c["acc"][(lv, "own", m)])
            for m, n in zip(ACCOUNTS, ACCOUNTS[1:]) if lv != "received" else ():
                le(c["acc"][(lv, "own", m)], c["acc"][(lv, "own", n)])
            for n, vs in sweeps.items():
                for v, u in zip(vs, vs[1:]):
                    le(c["sweep"][(n, lv, v)], c["sweep"][(n, lv, u)])
        for n in ("lib", "all", "cust"):
            order = sorted((v for v, _ in LEAVES), key=HARDER.get)
            for v, u in zip(order, order[1:]):
                le(c["head"][(n, v)], c["head"][(n, u)])
        for i in live:
            le(c["head"][("all", "part")], c["drop"][i])
            le(c["head"][("all", "part")], c["only"][i])

    # after the checks on raw values: a better plan or a tighter bound carries over to every looser or stricter case
    raw = {key: dict(r) for key, r in R.items()}
    for y in R:
        for x in raw:
            if x != y and looser(x, y, A) and raw[x]["lower"] > R[y]["lower"]:
                R[y].update({f: raw[x][f] for f in ("lower", "plan", "startup")})
            if x != y and looser(y, x, A):
                R[y]["upper"] = min(R[y]["upper"], raw[x]["upper"])

    L = []
    w = L.append

    def table(head, rows):
        w("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
        for r in rows:
            w("| " + " | ".join(r) + " |")
        w("")
    lim = f"${A['sender_limit']:,}" if A["sender_limit"] else "none"
    w(f"# {spec['name']}: worst-case undetected exposure per customer\n")
    w(f"**Question:** {spec['question']}\n")
    w("These are worst cases for a customer who knows every rule, not expected losses. Thresholds and limits are "
      "made up. Figures are proven maximums, each with a plan within $100 of it that raises no alert; a range means "
      "the two did not meet." + (" All figures are per month.\n" if A["repeats"] else "\n"))
    w("## Assumptions\n")
    table(["Assumption", "Value"], [
        ["Period", "a 30-day month, with the same schedule every month"] if A["repeats"] else
        ["Window: money arrives and leaves within", f"{A['window_days']} days, arrival day included"],
        ["Accounts held by the customer", str(A["accounts"])],
        [f"Most one sender pays in per {period}", lim + " (electronic credits)"],
        ["Transfers between own accounts", "allowed, and ignored by the rules" if A["own_transfers"] else "not allowed"],
        ["Account status", A["account_status"]], ["Funding", " and ".join(A["funding"])]]
        + [[NAMES[n], f"{A[n]:,}" if n == "payments_per_day" else money(A[n])] for n in ("payment_limit", "payments_per_day") if A[n]]
        + [[f"Customer limits, {s} (any 30 days)", f"{money(e['in_cap'])} in, {money(e['cash_cap'])} of it cash, {e['count_cap']} transactions"]
           for s in segs for e in [limits_for(spec, s)]])
    w(f"Change them in `{path}`, or try one with `python3 typology.py {path} --ask --set sender_limit=5000`.\n")
    w(f"## Results: one {period}\n")
    w("*No rules* is what the assumptions alone allow. *All leaves*: the customer keeps nothing. *Some stays*: money "
      "may be left behind to avoid a rule, and only what leaves is counted."
      + (" *Money received*: everything that comes in, whether it leaves or not.\n" if len(outs) < len(LEAVES) else "\n"))
    hd = [("lib", "Library rules"), ("all", "Library and added rules"), ("cust", "The same, all per customer")]
    table(["Segment", "Leaves", "No rules"] + [x for _, n in hd for x in (n, "Reduction")],
          [[s, name, rng(R[S[s]["inh"]])] + [x for n, _ in hd for r in [R[S[s]["head"][(n, lv)]]] for x in (f"**{rng(r)}**", cut(R[S[s]["inh"]], r))]
           for s in segs for lv, name in LEAVES])
    if A["repeats"]:
        w("These hold once the pattern is running. Starting it from nothing can alert, because the rules then see a "
          "part-empty month. Rules that would catch the first month of the plans found:\n")
        for s in segs:
            for lv, name in LEAVES:
                w(f"- {s}, {name}: {', '.join(R[S[s]['head'][('all', lv)]]['startup']) or 'none'}")
        w("")
    w("## Rules in this typology\n")
    full = {s: {r["id"]: r for st in ("established", "new", "dormant") for r in rules_for(spec, s, st)} for s in segs}
    basis = any("basis" in r for r in spec["rules"])
    table(["Rule", "Name", "Scope", "Source"] + ["Published indicator"] * basis,
          [[i, full[segs[0]][i]["name"], scope or full[segs[0]][i]["scope"],
            ("added for this typology" + (f"; only {' or '.join(full[segs[0]][i]['applies_to'])} accounts" if "applies_to" in full[segs[0]][i] else ""))
            if i in added else "library.py"] + [full[segs[0]][i].get("basis", "")] * basis for i in every])
    w("## Per account or per customer\n")
    w("Library rules only. *Separate*: per-account rules, no transfers between accounts. *With own transfers*: "
      "per-account rules, but money can arrive in one account and leave from another. *Per customer*: every rule "
      "checks the total.\n")
    table(["Segment", "Leaves", "Accounts", "Separate", "With own transfers", "Per customer"],
          [[s, name, str(m)] + [rng(R[S[s]["acc"][(lv, n, m)]]) for n in ("sep", "own", "cust")]
           for s in segs for lv, name in outs for m in ACCOUNTS])
    w("## Which added rules put a ceiling on the exposure\n")
    w("Some stays. If the figure without a sender limit is much higher, the rule depends on that assumption.\n")
    table(["Rules"] + [f"{s}, {x}" for s in segs for x in ((f"{lim} per sender", "no sender limit") if A["sender_limit"] else ("no sender limit",))],
          [[n] + [rng(R[S[s]["combo"][(n, v)]]) for s in segs for v in dict.fromkeys((A["sender_limit"], 0))] for n, _ in combos])
    for n, vs in sweeps.items():
        w(f"## {NAMES[n]}\n")
        w("All rules.\n")
        table(["Segment", "Leaves"] + [("no limit" if not v else str(v) if n == "payments_per_day" else money(v)) for v in vs],
              [[s, name] + [rng(R[S[s]["sweep"][(n, lv, v)]]) for v in vs] for s in segs for lv, name in LEAVES])
    w("## Value of each rule\n")
    w("Some stays. *Added if removed*: how much more could move without the rule. *On its own*: the exposure if it "
      "were the only rule.\n")
    rows = []
    for i in live:
        row = [i, full[segs[0]][i]["name"]]
        for s in segs:
            b, d, o, h = R[S[s]["head"][("all", "part")]], R[S[s]["drop"][i]], R[S[s]["only"][i]], R[S[s]["inh"]]
            plus = d["upper"] - b["upper"]
            row += [f"+{money(plus)}" if plus > T else "$0", rng(o) if h["upper"] - o["upper"] > T else "no effect"]
        rows.append(row)
    table(["Rule", "Name"] + [f"{s}: {x}" for s in segs for x in ("added if removed", "on its own")], rows)
    if by_status:
        w("## Account status\n")
        table(["Segment", "Leaves", "Established", "New", "Dormant"],
              [[s, name] + [rng(R[S[s]["status"][(lv, st)]]) for st in ("established", "new", "dormant")] for s in segs for lv, name in LEAVES])
    if spec.get("missing"):
        w("## Indicators this model cannot use\n")
        table(["Indicator", "Data needed", "Basis"], [[m["name"], m["needs"], m["basis"]] for m in spec["missing"]])
    w("## Limits of this analysis\n")
    w(f"- One customer and one {period}. Likelihood, alert handling and other controls are not covered.\n"
      "- Every sender is treated as a different person. One person behind several names defeats the sender rules.\n"
      "- Cash has no sender, so the sender rules and the sender limit cover electronic credits only.\n"
      + ("- Nothing else happens in the accounts. Genuine business in the same accounts could hide more.\n"
         "- Every month has 30 days and the same schedule. Uneven months are not covered.\n" if A["repeats"] else
         "- Nothing else happens in the accounts, and the episode follows a quiet week.\n") +
      "- Payees are not tracked, so there is no first-time payee rule.\n"
      "- Wires to and from high-risk countries are left out, with their rules.\n")
    w("Every plan is replayed through `engine.py`, with the limits and the money trail rechecked separately. "
      "Consistency checks: " + ("all pass." if not bad else "FAILED\n" + "\n".join(f"- {b}" for b in bad)))
    base = os.path.splitext(path)[0]
    open(base + "_report.md", "w").write("\n".join(L) + "\n")
    for s in segs:
        for lv, _ in LEAVES:
            r = R[S[s]["head"][("all", lv)]]
            if r["plan"]:
                write_plan(f"{base}_plan_{s.lower().replace(' ', '_')}_{lv}.csv", r["plan"])
    print(f"checks: {bad or 'all pass'}; ranges: {sum(r['upper'] - r['lower'] > T for r in R.values())} of {len(R)}; "
          f"{time.time() - t0:.0f}s -> {base}_report.md")
