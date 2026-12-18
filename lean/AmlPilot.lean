/-
Lean pilot: provable bounds on undetected cash under a toy AML rule library.

The setting is the brief's phase 1. A customer deposits cash over a horizon of days.
Amounts are whole cents. Three rules can detect the customer:

  * CTR      : the cash deposited in one day reaches $10,000 (a currency transaction report
               aggregates a business day's cash);
  * Structuring : 4 or more deposits from $7,000 up to (not including) $10,000 in one day;
  * Weekly   : the cash deposited over any rolling 7 days exceeds X.

Results, all checked by Lean's kernel. They use only Lean's three standard axioms
(propext, Classical.choice, Quot.sound): no `sorry`, no `native_decide`.

  1. `ctr_boundary`, `ctr_aggregates`: where the CTR rule's edge lies.
  2. `structuring_implies_ctr`: with daily aggregation, the structuring rule is redundant:
     it can never fire unless CTR also fires.
  3. `toy_unbounded`: CTR and structuring alone put no limit on undetected cash. For every
     amount, a pattern of $6,999 deposits moves at least that much with no alert.
  4. `weekly_sound`: with the weekly rule, over a horizon of 7k days, every pattern that
     triggers no rule totals at most k * X. This holds for ALL patterns, not just the ones a
     solver tried.
  5. `weekly_tight`: for X = $25,000 over 28 days, a concrete pattern totals exactly 4 * X with
     no alert, so the bound in 4 cannot be improved.
-/

namespace AmlPilot

/-- Cash deposits over a horizon: `s[d]` lists the amounts, in cents, deposited on day `d`.
The horizon is `s.length` days. -/
abbrev Schedule := List (List Nat)

def ctrLimit : Nat := 1000000   -- $10,000.00
def bandLow  : Nat := 700000    -- $7,000.00

/-- Cash deposited on day `d` (zero outside the horizon). -/
def daySum (s : Schedule) (d : Nat) : Nat := (s.getD d []).sum

/-- All cash deposited over the horizon. -/
def total (s : Schedule) : Nat := (s.map List.sum).sum

/-- `rangeSum f a n` = f a + f (a+1) + … + f (a+n-1). -/
def rangeSum (f : Nat → Nat) (a : Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => rangeSum f a n + f (a + n)

/-- Cash over the `W` days ending on day `d` (fewer near the start of the horizon). -/
def windowSum (s : Schedule) (W d : Nat) : Nat :=
  rangeSum (daySum s) (d + 1 - W) (d + 1 - (d + 1 - W))

/-- Does `p` hold on some day of the horizon? Rules are evaluated on every day. -/
def anyDay (s : Schedule) (p : Nat → Bool) : Bool := (List.range s.length).any p

def inBand (a : Nat) : Bool := decide (bandLow ≤ a) && decide (a < ctrLimit)

def ctrFires (s : Schedule) : Bool := anyDay s fun d => decide (ctrLimit ≤ daySum s d)

def structuringFires (s : Schedule) : Bool :=
  anyDay s fun d => decide (4 ≤ ((s.getD d []).filter inBand).length)

def weeklyFires (X : Nat) (s : Schedule) : Bool :=
  anyDay s fun d => decide (X < windowSum s 7 d)

/-- The toy library of the brief: CTR and structuring. -/
def toyAlert (s : Schedule) : Bool := ctrFires s || structuringFires s

/-- The toy library plus the weekly aggregate rule. -/
def libraryAlert (X : Nat) (s : Schedule) : Bool := toyAlert s || weeklyFires X s

/-! ## 1. The CTR boundary -/

theorem ctr_boundary : ctrFires [[999999]] = false ∧ ctrFires [[1000000]] = true := by decide

/-- Two deposits of $5,000 on one day are reported together. -/
theorem ctr_aggregates : ctrFires [[500000, 500000]] = true := by decide

/-! ## Facts about sums -/

theorem rangeSum_add (f : Nat → Nat) (a m n : Nat) :
    rangeSum f a (m + n) = rangeSum f a m + rangeSum f (a + m) n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    show rangeSum f a (m + n) + f (a + (m + n)) = rangeSum f a m + (rangeSum f (a + m) n + f (a + m + n))
    rw [ih, Nat.add_assoc a m n]
    omega

theorem rangeSum_shift (x : List Nat) (t : Schedule) (a n : Nat) :
    rangeSum (daySum (x :: t)) (a + 1) n = rangeSum (daySum t) a n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    show rangeSum (daySum (x :: t)) (a + 1) n + daySum (x :: t) (a + 1 + n)
        = rangeSum (daySum t) a n + daySum t (a + n)
    rw [ih, show a + 1 + n = (a + n) + 1 by omega]
    rfl

/-- The total over the horizon is the sum of the day totals. -/
theorem total_eq_rangeSum (s : Schedule) : total s = rangeSum (daySum s) 0 s.length := by
  induction s with
  | nil => rfl
  | cons x t ih =>
    have h1 : rangeSum (daySum (x :: t)) 0 (1 + t.length)
        = rangeSum (daySum (x :: t)) 0 1 + rangeSum (daySum (x :: t)) (0 + 1) t.length :=
      rangeSum_add _ 0 1 t.length
    rw [rangeSum_shift, ← ih] at h1
    simp only [List.length_cons, Nat.add_comm t.length 1, h1]
    simp [total, rangeSum, daySum]

/-! ## 2. With daily aggregation, structuring is redundant -/

theorem band_count_le_sum (l : List Nat) : (l.filter inBand).length * bandLow ≤ l.sum := by
  induction l with
  | nil => simp
  | cons a t ih =>
    by_cases h : inBand a = true
    · have ha : bandLow ≤ a := by simp [inBand] at h; exact h.1
      simp [h]
      rw [Nat.add_mul]
      omega
    · simp [h]
      omega

/-- Four deposits of at least $7,000 on one day already total $28,000, so the CTR rule has
fired: under daily aggregation the structuring rule can never be the one that detects. -/
theorem structuring_implies_ctr (s : Schedule) (h : structuringFires s = true) :
    ctrFires s = true := by
  simp only [structuringFires, ctrFires, anyDay, List.any_eq_true, decide_eq_true_eq] at *
  obtain ⟨d, hd, h4⟩ := h
  refine ⟨d, hd, ?_⟩
  have := band_count_le_sum (s.getD d [])
  simp only [daySum, ctrLimit, bandLow] at *
  have : 4 * 700000 ≤ (List.filter inBand (s.getD d [])).length * 700000 := Nat.mul_le_mul_right _ h4
  omega

/-! ## 3. CTR and structuring alone: unbounded -/

theorem getD_replicate (n d : Nat) (x : List Nat) (h : d < n) :
    (List.replicate n x).getD d [] = x := by
  induction n generalizing d with
  | zero => omega
  | succ n ih =>
    cases d with
    | zero => rfl
    | succ d => simpa [List.replicate_succ] using ih d (by omega)

/-- One deposit of $6,999 a day: for any amount n (in cents), enough days move at least n
with no alert. -/
theorem toy_unbounded (n : Nat) : ∃ s : Schedule, toyAlert s = false ∧ n ≤ total s := by
  refine ⟨List.replicate n [699900], ?_, ?_⟩
  · have hday : ∀ d, d < n → (List.replicate n [699900]).getD d [] = [699900] :=
      fun d hd => getD_replicate n d _ hd
    simp only [toyAlert, ctrFires, structuringFires, anyDay, Bool.or_eq_false_iff,
      List.any_eq_false, List.mem_range, List.length_replicate]
    constructor
    · intro d hd
      rw [daySum, hday d hd]
      decide
    · intro d hd
      rw [hday d hd]
      decide
  · have : total (List.replicate n [699900]) = n * 699900 := by
      induction n with
      | zero => rfl
      | succ n ih =>
        simp only [total, List.replicate_succ, List.map_cons, List.sum_cons] at ih ⊢
        rw [ih, Nat.succ_mul]
        simp only [List.sum_nil]
        omega
    omega

/-! ## 4. With the weekly rule: a bound for every pattern -/

theorem window_week (s : Schedule) (j : Nat) :
    windowSum s 7 (7 * j + 6) = rangeSum (daySum s) (7 * j) 7 := by
  simp only [windowSum, show 7 * j + 6 + 1 - 7 = 7 * j by omega,
    show 7 * j + 6 + 1 - 7 * j = 7 by omega]

/-- Soundness. Over a horizon of 7k days, every pattern that triggers no rule of the library
deposits at most k * X in total. -/
theorem weekly_sound (X k : Nat) (s : Schedule) (hlen : s.length = 7 * k)
    (h : libraryAlert X s = false) : total s ≤ k * X := by
  have hw : weeklyFires X s = false := by
    simp only [libraryAlert, Bool.or_eq_false_iff] at h; exact h.2
  simp only [weeklyFires, anyDay, List.any_eq_false, List.mem_range, decide_eq_true_eq,
    Nat.not_lt] at hw
  have week : ∀ j, j < k → rangeSum (daySum s) (7 * j) 7 ≤ X := by
    intro j hj
    rw [← window_week]
    exact hw _ (by omega)
  have upto : ∀ m, m ≤ k → rangeSum (daySum s) 0 (7 * m) ≤ m * X := by
    intro m
    induction m with
    | zero => intro _; simp [rangeSum]
    | succ m ih =>
      intro hm
      rw [show 7 * (m + 1) = 7 * m + 7 by omega, rangeSum_add, Nat.zero_add]
      have h1 := ih (by omega)
      have h2 := week m (by omega)
      have h3 : (m + 1) * X = m * X + X := Nat.succ_mul m X
      omega
  rw [total_eq_rangeSum, hlen]
  exact upto k (Nat.le_refl k)

/-! ## 5. The bound is tight -/

/-- One week: $9,999.99, $9,999.99 and $5,000.02 on its first three days: $25,000.00 in all. -/
def week : Schedule := [[999999], [999999], [500002], [], [], [], []]

def witness : Schedule := week ++ week ++ week ++ week

theorem weekly_tight :
    witness.length = 28 ∧ libraryAlert 2500000 witness = false ∧ total witness = 4 * 2500000 := by
  decide

/-- For X = $25,000 over 28 days, $100,000 is exactly the most cash that can be deposited
without detection: no pattern does better, and one pattern achieves it. -/
theorem exact_bound :
    (∀ s : Schedule, s.length = 28 → libraryAlert 2500000 s = false → total s ≤ 10000000) ∧
    (∃ s : Schedule, s.length = 28 ∧ libraryAlert 2500000 s = false ∧ total s = 10000000) := by
  refine ⟨fun s hs h => ?_, ⟨witness, weekly_tight⟩⟩
  have := weekly_sound 2500000 4 s (by omega) h
  omega

end AmlPilot
