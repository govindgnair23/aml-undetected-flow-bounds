"""Bounds on B, the most a customer can move in a year with no alert.

What "move" means is the objective: sent to high-risk jurisdictions (the default), sent out in
total, received, deposited in cash, or passed through (see library.OBJECTIVES).

The exact problem lives on a grid of 365 days: every rolling window ending on every run day of
its rule must stay quiet. Solving it directly is out of reach for MILP and CP-SAT solvers alike, so B is
bracketed by two easier MILPs (HiGHS) built from the same code:

UPPER bound - a relaxation, on a coarse grid of periods:
  * month grid (12 periods) or block grid (the year cut at every week and month boundary);
  * monthly rules and the envelope are exact; a rolling rule is checked, for each real window
    (one per run day), only on the whole periods inside it: for monotone rules (amount_count)
    any such union is enough, since the real window holds at least as much; for share and
    flow-through rules only windows that are exactly a union of periods; daily limits are
    summed over each period;
  * amounts are real numbers and strict inequalities become non-strict.
  Each step only removes constraints, so the optimum is >= B. HiGHS proves the month grid in
  seconds; the block grid is tighter but slower, so it is used when time allows.

LOWER bound - a restriction, on slot days:
  * the adversary may transact only on a fixed set of evenly spaced slot days;
  * every real window of every rule is checked exactly, and amounts stay
    MARGIN dollars clear of each threshold so the plan survives rounding to cents.
  The optimum is a concrete plan, replayed transaction by transaction by engine.py: B >= it.

When the two meet (to within the margins), B is known.

Each "alert when A and B" rule becomes "A false OR B false": one binary per rule-period with
big-M constants computed from variable bounds. The adversary picks splits, so a per-transaction
threshold X over n transactions is evaded iff the period total is at most X*n.
"""
import math
from fractions import Fraction

import pulp

from library import (BAND_LOW, CHANNELS, CTR_LIMIT, DAYS, GROUPS, MONTH_DAYS, MONTH_OF_DAY,
                     MONTH_START, OBJECTIVES, daily_history, run_days)

MIN_TXN = 10                 # lower mode: smallest transaction a witness may contain, in dollars
MARGIN = 1.0                 # lower mode: dollars kept clear of each threshold
RULES_ONLY_CAP = 10_000_000  # stand-in for "no envelope" (per month)
GAP = 1e-6                   # relative optimality gap given to HiGHS
SLOT_PATTERNS = (36, 40, 48, 52)  # evenly spaced slot days per year tried for the lower bound
# Cash stays below $10,000 a day, so questions about inflow need many more deposit days.
SLOT_PATTERNS_IN = (122, 183)


def patterns_for(objective):
    return SLOT_PATTERNS_IN if objective in ("IN", "CASH") else SLOT_PATTERNS
MONOTONE = {"amount_count"}  # alert condition can only become true as the window grows
EXACT_TOL = 100              # dollars: bounds closer than this are reported as exact
ZSCORE_DIRS = 24             # directions used to bracket a standard deviation (see _zscore)


def sample_sd(xs):
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def month_grid():
    return [(MONTH_START[m], MONTH_DAYS[m]) for m in range(12)]


def block_grid():
    cuts = sorted(set(range(0, DAYS, 7)) | set(MONTH_START) | {DAYS})
    return [(a, b - a) for a, b in zip(cuts, cuts[1:])]


def slot_grid(n):
    return [(d, 1) for d in sorted({(j * DAYS) // n for j in range(n)})]


class GridMILP:
    def __init__(self, rules, envelope, history, grid, mode, objective="HR"):
        assert mode in ("upper", "lower") and objective in OBJECTIVES
        self.grid, self.hist, self.mode = grid, history, mode
        self.mg = MARGIN if mode == "lower" else 0.0
        self.month_of = [MONTH_OF_DAY[a] for a, _ in grid]
        self.prob = P = pulp.LpProblem("B", pulp.LpMaximize)
        e = envelope
        in_cap = e["in_cap"] if e["in_cap"] is not None else RULES_ONLY_CAP
        cash_cap = e["cash_cap"] if e["cash_cap"] is not None else RULES_ONLY_CAP
        cnt_cap = e["count_cap"] if e["count_cap"] is not None else 100_000
        opening = e.get("opening_balance", 0)
        ctr = bool(e.get("ctr_avoid"))
        # strict limits: the upper bound uses their closure, the lower bound stays a cent inside
        ctr_day = CTR_LIMIT if mode == "upper" else CTR_LIMIT - 0.01
        below_band = BAND_LOW if mode == "upper" else BAND_LOW - 0.01
        min_txn = 0 if mode == "upper" else MIN_TXN  # a minimum size only restricts the adversary
        I = range(len(grid))

        # caps are one figure for every month, or a list of 12
        in_cap = list(in_cap) if isinstance(in_cap, (list, tuple)) else [in_cap] * 12

        def ub(c, i):
            m = self.month_of[i]
            if c in ("HR", "FW", "DOM"):  # at most everything received so far
                return sum(in_cap[:m + 1]) + opening
            if c in ("ELEC", "HRIN"):
                return in_cap[m]
            return min(ctr_day * grid[i][1] if ctr else cash_cap, cash_cap, in_cap[m])

        self.amt = {c: [pulp.LpVariable(f"a_{c}_{i}", 0, ub(c, i)) for i in I] for c in CHANNELS}
        self.cnt = {c: [pulp.LpVariable(f"n_{c}_{i}", 0, cnt_cap, cat="Integer") for i in I] for c in CHANNELS}
        self.k = 0

        # ---- envelope ----
        for m in range(12):
            ps = [i for i in I if self.month_of[i] == m]
            P += self.S("IN", ps) <= in_cap[m]
            P += self.S("CASH", ps) <= cash_cap
            P += pulp.lpSum(self.cnt[c][i] for c in CHANNELS for i in ps) <= cnt_cap
        bal_prev = opening
        for i in I:
            for c in CHANNELS:
                P += self.amt[c][i] <= ub(c, i) * self.cnt[c][i]
                P += self.amt[c][i] >= min_txn * self.cnt[c][i]
            # every CASHB deposit lies in [BAND_LOW, CTR_LIMIT), every CASHL deposit below BAND_LOW
            P += self.amt["CASHB"][i] >= BAND_LOW * self.cnt["CASHB"][i]
            P += self.amt["CASHB"][i] <= ctr_day * self.cnt["CASHB"][i]
            P += self.amt["CASHL"][i] <= below_band * self.cnt["CASHL"][i]
            if ctr:  # cash in a day below the CTR limit (summed over the period's days)
                P += self.S("CASH", [i]) <= ctr_day * grid[i][1]
            # balance never negative (within a period, inflows may come first)
            bal = pulp.LpVariable(f"bal_{i}", 0)
            P += bal == bal_prev + self.S("IN", [i]) - self.S("OUT", [i])
            bal_prev = bal

        for r in rules:
            self._encode(r)
        if objective == "THRU":  # the smaller of total in and total out
            self.B = pulp.LpVariable("thru", 0)
            P += self.B <= self.S("IN", I)
            P += self.B <= self.S("OUT", I)
        else:
            self.B = self.S(objective, I)
        if mode == "lower":  # tie-break: no pointless inflows or transactions (worth far less than $1 of B)
            P += self.B - 1e-6 * self.S("IN", I) - 1e-4 * pulp.lpSum(self.cnt[c][i] for c in CHANNELS for i in I)
        else:
            P += self.B

    # ---- sums over periods ----
    def S(self, grp, ps, hist_days=0):
        tot = pulp.lpSum(self.amt[c][i] for i in ps for c in GROUPS[grp])
        if hist_days:
            tot += hist_days * sum(daily_history(self.hist, c) for c in GROUPS[grp])
        return tot

    def N(self, grp, ps):
        return pulp.lpSum(self.cnt[c][i] for i in ps for c in GROUPS[grp])

    def S_month(self, grp, m):
        if m < 0:
            return sum(self.hist[c][len(self.hist[c]) + m] for c in GROUPS[grp])
        return self.S(grp, [i for i in range(len(self.grid)) if self.month_of[i] == m])

    @staticmethod
    def _ub(expr):
        if not isinstance(expr, pulp.LpAffineExpression):
            return float(expr)
        return expr.constant + sum(a * (v.upBound if a > 0 else (v.lowBound or 0)) for v, a in expr.items())

    def _either(self, a_expr, a_rhs, b_expr, b_rhs):
        """a_expr <= a_rhs  OR  b_expr <= b_rhs."""
        Ma, Mb = max(0.0, self._ub(a_expr) - a_rhs), max(0.0, self._ub(b_expr) - b_rhs)
        if Ma == 0 or Mb == 0:  # one side always holds: the rule can never fire here
            return
        self.k += 1
        z = pulp.LpVariable(f"z{self.k}", cat="Binary")
        self.prob += a_expr <= a_rhs + Ma * (1 - z)
        self.prob += b_expr <= b_rhs + Mb * z

    def _any(self, branches):
        """At least one branch holds; a branch is a list of (expr, rhs) meaning expr <= rhs."""
        for br in branches:
            if all(self._ub(e) <= rhs for e, rhs in br):  # this branch always holds
                return
        ys = []
        for br in branches:
            self.k += 1
            y = pulp.LpVariable(f"y{self.k}", cat="Binary")
            ys.append(y)
            for e, rhs in br:
                self.prob += e <= rhs + (self._ub(e) - rhs) * (1 - y)
        self.prob += pulp.lpSum(ys) >= 1

    def _zscore(self, r):
        """Alert iff cur > X and cur > mean + z * sd, over the previous L months (sample sd).

        fixed baseline: mean and sd come from the L months before the horizon, so the rule is
        the plain threshold cur <= max(X, mean + z*sd).
        rolling baseline: the previous L months, which the adversary partly controls. sd is not
        linear, so it is bracketed. With L = 3 the deviations v = x - mean sum to zero and lie in
        a plane, and sd = |v| / sqrt(2). For K unit directions u_k evenly spaced around that
        circle, every v is within pi/K of one of them, so
            max_k <u_k, v>  <=  |v|  <=  max_k <u_k, v> / cos(pi/K).
        The lower mode evades through the left side (a restriction: the plan really evades), the
        upper mode through the right side (a relaxation: no evading plan is cut off). Each is a
        disjunction over K branches, and <u_k, v> = <u_k, x> because u_k sums to zero."""
        L, z, mg = r["lookback"], r["z"], self.mg
        for m in range(12):
            cur = self.S_month(r["grp"], m)
            months = [m - j for j in range(1, L + 1)]
            if r["baseline"] == "fixed":
                months = [-j for j in range(1, L + 1)]
            if all(p < 0 for p in months):  # baseline is history: exact threshold
                xs = [self.S_month(r["grp"], p) for p in months]
                self.prob += cur <= max(r["X"], sum(xs) / L + z * sample_sd(xs)) - mg
                continue
            assert L == 3, "a rolling standard-deviation baseline is implemented for 3 months"
            xs = [self.S_month(r["grp"], p) for p in months]
            mean = pulp.lpSum(xs) / L
            K = ZSCORE_DIRS
            c = z / math.sqrt(2) / (math.cos(math.pi / K) if self.mode == "upper" else 1)
            e1 = (1 / math.sqrt(2), -1 / math.sqrt(2), 0.0)
            e2 = (1 / math.sqrt(6), 1 / math.sqrt(6), -2 / math.sqrt(6))
            branches = [[(cur, r["X"] - mg)]]
            for k in range(K):
                ph = 2 * math.pi * k / K
                u = [math.cos(ph) * a + math.sin(ph) * b for a, b in zip(e1, e2)]
                branches.append([(cur - mean - c * pulp.lpSum(ui * x for ui, x in zip(u, xs)), -mg)])
            self._any(branches)

    def _windows(self, r):
        """(periods, history days) for each evaluation of the rule."""
        n = len(self.grid)
        if r["window"] == "month":
            return [([i for i in range(n) if self.month_of[i] == m], 0) for m in range(12)]
        W = r["window"]
        seen, out = set(), []
        for e in run_days(r):  # one real window per run day
            s = e - W + 1
            lo, hi, h = max(s, 0), min(e, DAYS - 1), max(0, -s)  # days in this year, history days
            # the periods lying wholly inside the window (lower mode: slot days, always whole)
            ps = tuple(i for i, (a, L) in enumerate(self.grid) if a >= lo and a + L - 1 <= hi)
            if not ps:
                continue
            if self.mode == "upper" and r["type"] not in MONOTONE:
                # a non-monotone rule is only checked where the periods cover the window exactly
                if self.grid[ps[0]][0] != lo or sum(self.grid[i][1] for i in ps) != hi - lo + 1:
                    continue
            if (ps, h) not in seen:
                seen.add((ps, h))
                out.append((list(ps), h))
        return out

    def _encode(self, r):
        ty, P, mg = r["type"], self.prob, self.mg
        if ty == "single_txn":
            for i in range(len(self.grid)):
                P += self.S(r["grp"], [i]) <= (r["X"] - mg / 100) * self.N(r["grp"], [i])
            return
        if ty == "amount_zscore":
            assert r["window"] == "month", "amount_zscore is monthly only"
            self._zscore(r)
            return
        if ty == "amount_growth":
            assert r["window"] == "month", "amount_growth is monthly only"
            L, g = r["lookback"], 1 + r["g"]
            for m in range(12):
                cur = self.S_month(r["grp"], m)
                prior = pulp.lpSum(self.S_month(r["grp"], m - j) for j in range(1, L + 1))
                self._either(cur, r["X"] - mg, L * cur - g * prior, -mg)
            return
        for ps, h in self._windows(r):
            if ty == "amount_count":
                x_rhs = r["X"] - mg if r["X"] > 0 else 0
                self._either(self.S(r["grp"], ps, h), x_rhs, self.N(r["grp"], ps), r["k"] - 1)
            elif ty == "amount_share":
                num, den = self.S(r["num"], ps, h), self.S(r["den"], ps, h)
                self._either(num, r["X"] - mg, num - r["p"] * den, -mg)
            elif ty == "flow_through":
                self._either(self.S(r[r["x_on"]], ps, h), r["X"] - mg,
                             self.S(r["dst"], ps, h) - r["p"] * self.S(r["src"], ps, h), -mg)
            else:
                raise ValueError(ty)

    def solve(self, time_limit, threads=None):
        # Lower mode only needs a plan that truly satisfies the constraints, so it can afford tight
        # integrality (big-M constants reach 1e8 in the rules-only runs) and more heuristic effort.
        # Upper mode keeps default tolerances: tight ones made HiGHS claim optimality too early.
        opts = (dict(mip_heuristic_effort=0.3, mip_feasibility_tolerance=1e-9)
                if self.mode == "lower" else {})
        if threads:
            opts["threads"] = threads
        st = self.prob.solve(pulp.HiGHS(msg=False, timeLimit=time_limit, gapRel=GAP, **opts))
        if pulp.LpStatus[st] != "Optimal":
            return None
        best = pulp.value(self.B)
        proven = self.prob.sol_status == pulp.LpSolutionOptimal
        info = self.prob.solverModel.getInfo()
        dual = abs(info.mip_dual_bound) if abs(info.mip_dual_bound) < 1e300 else None
        bound = max(best, dual) if dual is not None else (best if proven else float("inf"))
        if self.mode == "lower":
            # Big-M constants can reach 1e8, where HiGHS's integrality tolerance leaves a binary a
            # hair off 0 or 1: enough slack to cross a threshold. Round every integer, fix it, and
            # re-solve the remaining LP so the plan satisfies the constraints as written.
            for v in self.prob.variables():
                if v.cat == pulp.LpInteger:
                    v.lowBound = v.upBound = round(v.value())
            st = self.prob.solve(pulp.HiGHS(msg=False, timeLimit=time_limit, **({"threads": threads} if threads else {})))
            if pulp.LpStatus[st] != "Optimal":
                return None
            best = pulp.value(self.B)
        rows = [dict({c: max(0.0, self.amt[c][i].value()) for c in CHANNELS},
                     **{f"n{c}": int(round(self.cnt[c][i].value())) for c in CHANNELS})
                for i in range(len(self.grid))]
        return dict(best=best, bound=bound, proven=proven, rows=rows)


def to_days(grid, rows):
    """Slot rows -> 365 day rows (zeros on days without a slot), amounts rounded to cents."""
    days = [dict({c: 0.0 for c in CHANNELS}, **{f"n{c}": 0 for c in CHANNELS}) for _ in range(DAYS)]
    for (a, n), row in zip(grid, rows):
        assert n == 1
        days[a] = {k: (round(v, 2) if not k.startswith("n") else v) for k, v in row.items()}
        for c in CHANNELS:  # drop solver dust: an amount needs a transaction to carry it
            if days[a]["n" + c] == 0:
                days[a][c] = 0.0
    return days


def monthly(days):
    out = []
    for m in range(12):
        row = {}
        for d in range(MONTH_START[m], MONTH_START[m] + MONTH_DAYS[m]):
            for c in CHANNELS:
                row[c] = row.get(c, 0) + days[d][c]
                row["n" + c] = row.get("n" + c, 0) + days[d]["n" + c]
        row["CASH"] = row["CASHB"] + row["CASHL"]
        row["nCASH"] = row["nCASHB"] + row["nCASHL"]
        out.append(row)
    return out


def value(days, objective="HR"):
    """The objective, computed from a day-by-day plan."""
    tot = {g: sum(d[c] for d in days for c in GROUPS[g]) for g in ("IN", "OUT")}
    if objective == "THRU":
        return min(tot["IN"], tot["OUT"])
    return sum(d[c] for d in days for c in GROUPS[objective])


def bounds(rules, envelope, history, time_limit=60, block=True, patterns=SLOT_PATTERNS, check=None,
           threads=None, objective="HR"):
    """Bracket B. Returns lower (best verified plan), upper (proven), and the plan.

    check(days) -> bool replays a candidate plan through the engine; a plan that fails is not
    used as the lower bound."""
    res = dict(upper=float("inf"), upper_src=None, lower=None, days=None, lower_src=None, rejected=0)
    up = GridMILP(rules, envelope, history, month_grid(), "upper", objective).solve(time_limit, threads)
    if up:
        res.update(upper=up["bound"], upper_src="month grid")
    for n in patterns:
        g = slot_grid(n)
        lo = GridMILP(rules, envelope, history, g, "lower", objective).solve(time_limit, threads)
        if not lo:
            continue
        days = to_days(g, lo["rows"])
        B = value(days, objective)
        if res["lower"] is None or B > res["lower"]:
            if check is None or check(days):
                res.update(lower=B, days=days, lower_src=f"{n} slot days")
            else:
                res["rejected"] += 1  # the engine found an alert: never used as a bound
        if res["lower"] is not None and res["upper"] - res["lower"] <= EXACT_TOL:
            break
    if block and (res["lower"] is None or res["upper"] - res["lower"] > EXACT_TOL):
        bl = GridMILP(rules, envelope, history, block_grid(), "upper", objective).solve(time_limit, threads)
        if bl and bl["bound"] < res["upper"]:
            res.update(upper=bl["bound"], upper_src="block grid")
    lo = res["lower"]
    res["exact"] = lo is not None and res["upper"] - lo <= EXACT_TOL
    if res["days"]:
        res["months"] = monthly(res["days"])
    return res


def inflow_limits(rules, history):
    """The most each month's inflow can be under the growth rules on total inflow alone, exactly
    (Fractions), or None if the library has no such rule.

    A growth rule stays quiet iff x[m] <= max(X, (1+g) * mean(x[m-L..m-1])). The right side never
    falls when an earlier month rises, so taking the maximum every month maximises every month at
    once. These limits therefore hold for every plan that raises no alert, envelope or not."""
    growth = [r for r in rules if r["type"] == "amount_growth" and r["grp"] == "IN"]
    if not growth:
        return None
    n = len(history["ELEC"])
    x = [Fraction(sum(history[c][j] for c in GROUPS["IN"])) for j in range(n)]
    for _ in range(12):
        x.append(min(max(Fraction(str(r["X"])),
                         (1 + Fraction(str(r["g"]))) * sum(x[-r["lookback"]:]) / r["lookback"])
                     for r in growth))
    return x[n:]


def exact_inflow(rules, history, check):
    """Total inflow with no envelope, without a solver. Upper bound: the sum of inflow_limits.
    Lower bound: a plan with one electronic credit a month at the limit, rounded down to cents
    (recomputed from the rounded months), replayed through the engine. None if the library has no
    growth rule on inflow or another rule catches that plan."""
    limits = inflow_limits(rules, history)
    if limits is None:
        return None
    hist, cents = {c: list(v) for c, v in history.items()}, []
    for m in range(12):  # re-derive each month from the rounded ones before it
        cents.append(math.floor(inflow_limits(rules, hist)[0] * 100) - 1)  # a cent clear of the limit
        for c in hist:
            hist[c].append(Fraction(cents[-1], 100) if c == "ELEC" else 0)
            hist[c].pop(0)
    days = [dict({c: 0.0 for c in CHANNELS}, **{f"n{c}": 0 for c in CHANNELS}) for _ in range(DAYS)]
    for m, a in enumerate(cents):
        days[MONTH_START[m] + 14].update(ELEC=a / 100, nELEC=1)
    if not check(days):
        return None
    return dict(lower=sum(cents) / 100, upper=float(sum(limits)), days=days, limits=limits)


def rules_only(rules, history, **kw):
    """No envelope. With a growth rule on inflow, its month-by-month limits hold for every quiet
    plan, so using them as the caps loses nothing and the bounds are those of the rules alone.
    Without one, fall back to two stand-in caps: taken as finite if the upper bounds agree."""
    env = dict(count_cap=None, ctr_avoid=True, opening_balance=0)
    limits = inflow_limits(rules, history)
    if limits:
        caps = [math.ceil(x * 100) / 100 for x in limits]
        return dict(bounds(rules, dict(env, in_cap=caps, cash_cap=max(caps)), history, **kw), bounded=True)
    out = [bounds(rules, dict(env, in_cap=cap, cash_cap=cap), history, **kw)
           for cap in (RULES_ONLY_CAP, 2 * RULES_ONLY_CAP)]
    u1, u2 = out[0]["upper"], out[1]["upper"]
    return dict(out[0], bounded=abs(u1 - u2) <= 1e-4 * max(u1, u2) + EXACT_TOL, upper_2x=u2)
