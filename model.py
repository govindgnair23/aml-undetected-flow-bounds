"""MILP: maximise flow to high-risk jurisdictions over the horizon, subject to no rule alerting.

Each "alert when A and B" rule becomes "A false OR B false", encoded with one binary per
rule-month (big-M, with M computed from variable bounds). The adversary picks splits, so a
per-transaction threshold X over n transactions is evaded iff the total is at most X*n.

Solve in three passes:
  1. maximise B = sum of HR outflows;
  2. holding B, minimise total inflow (the least cover needed to move B);
  3. fix every integer at its value and re-solve the LP, so the witness is free of
     integrality-tolerance noise.
"""
import pulp

from library import CHANNELS, CTR_LIMIT, GROUPS, HORIZON, IN_CH, OUT_CH

MARGIN = 1.0       # dollars kept below a threshold, so rounding to cents cannot trip it
MIN_TXN = 10.0     # smallest transaction the model may create
RULES_ONLY_CAP = 10_000_000  # stand-in for "no envelope" (per month)
GAP = 1e-4         # relative optimality gap: B is proven to within 0.01%
TIME_LIMIT = 60    # seconds per solver pass; a pass that hits it is marked as not proven


class Model:
    def __init__(self, rules, envelope, history, horizon=HORIZON):
        self.rules, self.env, self.hist, self.T = rules, envelope, history, horizon
        self.prob = pulp.LpProblem("undetected_flow", pulp.LpMaximize)
        e = envelope
        in_cap = e["in_cap"] if e["in_cap"] is not None else RULES_ONLY_CAP
        cash_cap = e["cash_cap"] if e["cash_cap"] is not None else RULES_ONLY_CAP
        cnt_cap = e["count_cap"] if e["count_cap"] is not None else 100_000
        self.in_cap, self.cash_cap, self.cnt_cap = in_cap, cash_cap, cnt_cap
        cum_ub = in_cap * self.T + e.get("opening_balance", 0)
        ub = {"HR": cum_ub, "FW": cum_ub, "DOM": cum_ub, "CASH": min(cash_cap, in_cap), "ELEC": in_cap}

        T = range(self.T)
        self.amt = {c: [pulp.LpVariable(f"amt_{c}_{t}", lowBound=0, upBound=ub[c]) for t in T] for c in CHANNELS}
        self.cnt = {c: [pulp.LpVariable(f"cnt_{c}_{t}", lowBound=0, upBound=cnt_cap, cat="Integer") for t in T] for c in CHANNELS}
        self.z = {}
        P = self.prob

        # ---- envelope ----
        for t in T:
            P += self.S("IN", t) <= in_cap, f"env_in_{t}"
            P += self.amt["CASH"][t] <= cash_cap, f"env_cash_{t}"
            P += pulp.lpSum(self.cnt[c][t] for c in CHANNELS) <= cnt_cap, f"env_cnt_{t}"
            for c in CHANNELS:
                P += self.amt[c][t] <= ub[c] * self.cnt[c][t], f"link_hi_{c}_{t}"
                P += self.amt[c][t] >= MIN_TXN * self.cnt[c][t], f"link_lo_{c}_{t}"
            if e.get("ctr_avoid"):
                P += self.amt["CASH"][t] <= (CTR_LIMIT - 0.01) * self.cnt["CASH"][t], f"ctr_{t}"
            # money out cannot exceed money in so far
            P += (e.get("opening_balance", 0)
                  + pulp.lpSum(self.S("IN", s) - self.S("OUT", s) for s in range(t + 1)) >= 0), f"bal_{t}"

        # ---- rules ----
        for r in rules:
            for t in T:
                self._encode(r, t)

        self.B = pulp.lpSum(self.amt["HR"][t] for t in T)
        P += self.B

    # sum of a channel group in month t; months before the horizon come from history
    def S(self, grp, t):
        if t < 0:
            return sum(self.hist[c][len(self.hist[c]) + t] for c in GROUPS[grp])
        return pulp.lpSum(self.amt[c][t] for c in GROUPS[grp])

    def N(self, grp, t):
        return pulp.lpSum(self.cnt[c][t] for c in GROUPS[grp])

    @staticmethod
    def _ub(expr):
        """Upper bound of an affine expression over the variable box."""
        if not isinstance(expr, pulp.LpAffineExpression):
            return float(expr)
        tot = expr.constant
        for v, a in expr.items():
            tot += a * (v.upBound if a > 0 else (v.lowBound or 0))
        return tot

    def _either(self, name, a_expr, a_rhs, b_expr, b_rhs):
        """Constrain: a_expr <= a_rhs  OR  b_expr <= b_rhs. z=1 picks a, z=0 picks b."""
        z = pulp.LpVariable(name, cat="Binary")
        Ma = max(0.0, self._ub(a_expr) - a_rhs)
        Mb = max(0.0, self._ub(b_expr) - b_rhs)
        self.prob += a_expr <= a_rhs + Ma * (1 - z), name + "_a"
        self.prob += b_expr <= b_rhs + Mb * z, name + "_b"
        self.z[name] = z

    def _encode(self, r, t):
        n, P = f"z_{r['id']}_{t}", self.prob
        ty = r["type"]
        if ty == "single_txn":
            P += self.S(r["grp"], t) <= (r["X"] - 0.01) * self.N(r["grp"], t), n
        elif ty == "amount_count":
            self._either(n, self.S(r["grp"], t), r["X"] - MARGIN, self.N(r["grp"], t), r["k"] - 1)
        elif ty == "amount_share":
            num, den = self.S(r["num"], t), self.S(r["den"], t)
            self._either(n, num, r["X"] - MARGIN, num - r["p"] * den, -MARGIN)
        elif ty == "amount_growth":
            L = r["lookback"]
            base = pulp.lpSum(self.S(r["grp"], t - j) for j in range(1, L + 1)) * (1.0 / L)
            cur = self.S(r["grp"], t)
            self._either(n, cur, r["X"] - MARGIN, cur - (1 + r["g"]) * base, -MARGIN)
        elif ty == "flow_through":
            x_expr = self.S(r[r["x_on"]], t)
            self._either(n, x_expr, r["X"] - MARGIN, self.S(r["dst"], t) - r["p"] * self.S(r["src"], t), -MARGIN)
        else:
            raise ValueError(ty)

    # ---- solving ----
    def _run(self, solver="highs"):
        # Default tolerances on purpose: with tight (1e-9) tolerances plus presolve, HiGHS was seen
        # to report "Optimal" at a sub-optimal value on these big-M models.
        if solver == "cbc":
            s = pulp.PULP_CBC_CMD(msg=False, timeLimit=TIME_LIMIT, gapRel=GAP)
        else:
            s = pulp.HiGHS(msg=False, timeLimit=TIME_LIMIT, gapRel=GAP)
        status = self.prob.solve(s)
        return pulp.LpStatus[status]

    def solve(self, min_cover=True, solver="highs"):
        st = self._run(solver)
        if st != "Optimal":
            return dict(status=st)
        # pulp reports "Optimal" on a time-out too; sol_status tells them apart
        proven = self.prob.sol_status == pulp.LpSolutionOptimal
        B = pulp.value(self.B)
        if min_cover:
            self.prob += self.B >= B - 0.5, "hold_B"
            self.prob.sense = pulp.LpMinimize
            # least cover; a tiny count penalty keeps the witness free of pointless transactions
            self.prob.setObjective(pulp.lpSum(self.S("IN", t) for t in range(self.T))
                                   + 0.01 * pulp.lpSum(self.cnt[c][t] for c in CHANNELS for t in range(self.T)))
            st = self._run(solver)
            if st != "Optimal":
                return dict(status="cover pass: " + st)
        # pass 3: fix integers, re-solve LP
        for v in self.prob.variables():
            if v.cat == pulp.LpInteger:
                val = round(v.value())
                v.lowBound = v.upBound = val
        st = self._run(solver)
        if st != "Optimal":
            return dict(status="fixed pass: " + st)
        months = []
        for t in range(self.T):
            row = {c: round(self.amt[c][t].value(), 2) for c in CHANNELS}
            row.update({f"n{c}": int(round(self.cnt[c][t].value())) for c in CHANNELS})
            months.append(row)
        return dict(status="Optimal", proven=proven, B=sum(m["HR"] for m in months), months=months)


def max_undetected(rules, envelope, history, **kw):
    return Model(rules, envelope, history).solve(**kw)


def rules_only(rules, history):
    """No envelope: is B finite from the rules alone? Solve at two cover caps and compare."""
    out = []
    for cap in (RULES_ONLY_CAP, 2 * RULES_ONLY_CAP):
        env = dict(in_cap=cap, cash_cap=cap, count_cap=None, ctr_avoid=True, opening_balance=0)
        out.append(Model(rules, env, history).solve(min_cover=False))
    b1, b2 = out[0].get("B"), out[1].get("B")
    bounded = b1 is not None and b2 is not None and abs(b2 - b1) <= GAP * max(b1, b2) + 5
    proven = all(o.get("proven") for o in out)
    return dict(bounded=bounded, B=b1 if bounded else None, B_at_caps=(b1, b2), proven=proven, witness=out[0])
