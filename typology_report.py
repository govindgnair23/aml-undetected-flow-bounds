"""Full report for one typology file (see typology.py)."""
import multiprocessing as mp
import os
import time

from library import SEGMENTS
from model import EXACT_TOL as T
from typology import case, limits_for, money, rng, rules_for, write_plan

ACCOUNTS, SENDERS = (1, 2, 3, 6), (500, 1000, 2500, 5000, 10000, 0)
LEAVES = (("all", "all"), ("part", "some stays"))


def cut(inh, r):
    a, b = max(0, 1 - r["upper"] / inh["upper"]), 1 - r["lower"] / inh["upper"]
    return f"{a:.0%}" if r["upper"] - r["lower"] <= T else f"{a:.0%} – {b:.0%}"


def write(path, spec, scope=None):
    t0, segs, A = time.time(), list(SEGMENTS), spec["assumptions"]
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
            acc={(lv, n, m): k(s, lib, sc, lv, accounts=m, own_transfers=tr) for lv, _ in LEAVES for m in ACCOUNTS
                 for n, sc, tr in (("sep", "account", False), ("own", "account", True), ("cust", "customer", True))},
            combo={(n, v): k(s, ids, sender_limit=v) for n, ids in combos for v in (A["sender_limit"], 0)},
            send={(lv, v): k(s, lv=lv, sender_limit=v) for lv, _ in LEAVES for v in SENDERS},
            drop={i: k(s, [x for x in every if x != i]) for i in live},
            only={i: k(s, [i]) for i in live},
            status={(lv, st): k(s, lv=lv, account_status=st) for lv, _ in LEAVES for st in ("established", "new", "dormant")})
    print(f"{len(jobs)} cases", flush=True)
    R = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for key, r in pool.imap_unordered(case, jobs.values()):
            R[key] = r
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
            for m in ACCOUNTS:
                le(c["acc"][(lv, "sep", m)], c["acc"][(lv, "own", m)])
                le(c["acc"][(lv, "cust", m)], c["acc"][(lv, "own", m)])
            for m, n in zip(ACCOUNTS, ACCOUNTS[1:]):
                le(c["acc"][(lv, "own", m)], c["acc"][(lv, "own", n)])
            for v, u in zip(SENDERS, SENDERS[1:]):
                le(c["send"][(lv, v)], c["send"][(lv, u)])
        for n in ("lib", "all", "cust"):
            le(c["head"][(n, "all")], c["head"][(n, "part")])
        for i in live:
            le(c["head"][("all", "part")], c["drop"][i])
            le(c["head"][("all", "part")], c["only"][i])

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
      "the two did not meet.\n")
    w("## Assumptions\n")
    table(["Assumption", "Value"], [
        ["Window: money arrives and leaves within", f"{A['window_days']} days, arrival day included"],
        ["Accounts held by the customer", str(A["accounts"])],
        ["Most one sender pays in per episode", lim + " (electronic credits)"],
        ["Transfers between own accounts", "allowed, and ignored by the rules" if A["own_transfers"] else "not allowed"],
        ["Account status", A["account_status"]], ["Funding", " and ".join(A["funding"])]]
        + [[f"Customer limits, {s} (any 30 days)", f"{money(e['in_cap'])} in, {money(e['cash_cap'])} of it cash, {e['count_cap']} transactions"]
           for s in segs for e in [limits_for(spec, s)]])
    w(f"Change them in `{path}`, or try one with `python3 typology.py {path} --ask --set sender_limit=5000`.\n")
    w("## Results: one episode\n")
    w("*No rules* is what the assumptions alone allow. *All leaves*: the customer keeps nothing. *Some stays*: money "
      "may be left behind to avoid a rule, and only what leaves is counted.\n")
    hd = [("lib", "Library rules"), ("all", "Library and added rules"), ("cust", "The same, all per customer")]
    table(["Segment", "Leaves", "No rules"] + [x for _, n in hd for x in (n, "Reduction")],
          [[s, name, rng(R[S[s]["inh"]])] + [x for n, _ in hd for r in [R[S[s]["head"][(n, lv)]]] for x in (f"**{rng(r)}**", cut(R[S[s]["inh"]], r))]
           for s in segs for lv, name in LEAVES])
    w("## Rules in this typology\n")
    full = {s: {r["id"]: r for st in ("established", "new", "dormant") for r in rules_for(spec, s, st)} for s in segs}
    table(["Rule", "Name", "Scope", "Source"],
          [[i, full[segs[0]][i]["name"], scope or full[segs[0]][i]["scope"],
            ("added for this typology" + (f"; only {' or '.join(full[segs[0]][i]['applies_to'])} accounts" if "applies_to" in full[segs[0]][i] else ""))
            if i in added else "library.py"] for i in every])
    w("## Per account or per customer\n")
    w("Library rules only. *Separate*: per-account rules, no transfers between accounts. *With own transfers*: "
      "per-account rules, but money can arrive in one account and leave from another. *Per customer*: every rule "
      "checks the total.\n")
    table(["Segment", "Leaves", "Accounts", "Separate", "With own transfers", "Per customer"],
          [[s, name, str(m)] + [rng(R[S[s]["acc"][(lv, n, m)]]) for n in ("sep", "own", "cust")]
           for s in segs for lv, name in LEAVES for m in ACCOUNTS])
    w("## Which added rules put a ceiling on the exposure\n")
    w("Some stays. If the figure without a sender limit is much higher, the rule depends on that assumption.\n")
    table(["Rules"] + [f"{s}, {x}" for s in segs for x in ((f"{lim} per sender", "no sender limit") if A["sender_limit"] else ("no sender limit",))],
          [[n] + [rng(R[S[s]["combo"][(n, v)]]) for s in segs for v in dict.fromkeys((A["sender_limit"], 0))] for n, _ in combos])
    w("## Most one sender pays in\n")
    w("All rules.\n")
    table(["Segment", "Leaves"] + [money(v) if v else "no limit" for v in SENDERS],
          [[s, name] + [rng(R[S[s]["send"][(lv, v)]]) for v in SENDERS] for s in segs for lv, name in LEAVES])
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
    w("## Account status\n")
    table(["Segment", "Leaves", "Established", "New", "Dormant"],
          [[s, name] + [rng(R[S[s]["status"][(lv, st)]]) for st in ("established", "new", "dormant")] for s in segs for lv, name in LEAVES])
    w("## Limits of this analysis\n")
    w("- One customer and one episode. Likelihood, alert handling and other controls are not covered.\n"
      "- Every sender is treated as a different person. One person behind several names defeats the sender rules.\n"
      "- Cash has no sender, so the sender rules and the sender limit cover electronic credits only.\n"
      "- Nothing else happens in the accounts, and the episode follows a quiet week.\n"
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
