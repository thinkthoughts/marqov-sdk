/-
RLT-MARQOV-001B — Finite bitstring relationships behind measurement counts.
Core Lean 4 only (no Mathlib). Independent of the RLT kernel, which is unchanged.

Bitstrings are `List Bool`, most significant bit first, matching marqov's
"qubit 0 is the leftmost character" convention.
-/

namespace RLTMarqov001B

/-- All bitstrings of length `n`, in numeric (lexicographic) order. -/
def allBits : Nat → List (List Bool)
  | 0 => [[]]
  | n + 1 => (allBits n).map (false :: ·) ++ (allBits n).map (true :: ·)

/-- B1a: there are exactly `2^n` bitstrings of length `n`. -/
theorem allBits_length (n : Nat) : (allBits n).length = 2 ^ n := by
  induction n with
  | zero => rfl
  | succ n ih => simp [allBits, ih, Nat.pow_succ]; omega

/-- B1b: `allBits n` holds exactly the bitstrings of length `n`. -/
theorem mem_allBits {n : Nat} {l : List Bool} : l ∈ allBits n ↔ l.length = n := by
  induction n generalizing l with
  | zero => cases l <;> simp [allBits]
  | succ n ih =>
    cases l with
    | nil => simp [allBits]
    | cons b t => cases b <;> simp [allBits, ih]

/-- Prefixing a fixed bit preserves distinctness. -/
theorem nodup_map_cons (b : Bool) {l : List (List Bool)} (h : l.Nodup) :
    (l.map (b :: ·)).Nodup :=
  List.Pairwise.map _ (fun _ _ hxy heq => hxy (List.cons.inj heq).2) h

/-- B1c: `allBits n` lists each bitstring once. -/
theorem allBits_nodup (n : Nat) : (allBits n).Nodup := by
  induction n with
  | zero => simp [allBits]
  | succ n ih =>
    simp only [allBits]
    rw [List.nodup_append]
    refine ⟨nodup_map_cons false ih, nodup_map_cons true ih, ?_⟩
    intro a ha b hb hab
    simp only [List.mem_map] at ha hb
    obtain ⟨x, -, rfl⟩ := ha
    obtain ⟨y, -, rfl⟩ := hb
    simp at hab

/-- B2: the zero-length outcome space has exactly one element, the empty bitstring ε. -/
theorem allBits_zero : allBits 0 = [[]] := rfl

theorem zero_length_unique {l : List Bool} (h : l.length = 0) : l = [] :=
  List.eq_nil_of_length_eq_zero h

/-- F1 in these terms: a one-character key such as "0" lies outside the width-0 outcome space. -/
theorem one_char_key_not_width_zero : [false] ∉ allBits 0 := by simp [allBits]

/-- The `n`-bit, most-significant-first encoding of `k` (the specification for counts keys). -/
def toBits : Nat → Nat → List Bool
  | 0, _ => []
  | n + 1, k => k.testBit n :: toBits n k

/-- B3: every key has exactly `n` characters; in particular the width-0 key of outcome 0 is ε. -/
theorem toBits_length (n k : Nat) : (toBits n k).length = n := by
  induction n with
  | zero => rfl
  | succ n ih => simp [toBits, ih]

theorem toBits_zero_width (k : Nat) : toBits 0 k = [] := rfl

theorem toBits_mem (n k : Nat) : toBits n k ∈ allBits n := mem_allBits.mpr (toBits_length n k)

/-- B3 (faithfulness): distinct outcomes below `2^n` get distinct keys. -/
theorem toBits_injective {n a b : Nat} (ha : a < 2 ^ n) (hb : b < 2 ^ n)
    (h : toBits n a = toBits n b) : a = b := by
  apply Nat.eq_of_testBit_eq
  intro i
  by_cases hi : i < n
  · -- bit i appears in the key at depth n - 1 - i
    have key : ∀ m, i < m → toBits m a = toBits m b → a.testBit i = b.testBit i := by
      intro m
      induction m with
      | zero => intro h; omega
      | succ m ih =>
        intro hm heq
        simp only [toBits, List.cons.injEq] at heq
        by_cases him : i = m
        · subst him; exact heq.1
        · exact ih (by omega) heq.2
    exact key n hi h
  · have hn : n ≤ i := by omega
    have pa : a < 2 ^ i := Nat.lt_of_lt_of_le ha (Nat.pow_le_pow_right (by decide) hn)
    have pb : b < 2 ^ i := Nat.lt_of_lt_of_le hb (Nat.pow_le_pow_right (by decide) hn)
    rw [Nat.testBit_lt_two_pow pa, Nat.testBit_lt_two_pow pb]

/-- Counts as a function from keys to shot numbers; the total sums over the outcome space. -/
def total (n : Nat) (c : List Bool → Nat) : Nat := ((allBits n).map c).sum

/-- B4: at width 0 the total is the count of ε alone, so the unique shot-conserving
assignment gives every shot to ε (the `{"": shots}` alternative in F1). -/
theorem total_zero_width (c : List Bool → Nat) : total 0 c = c [] := by
  simp [total, allBits]

theorem conserving_zero_width_iff (c : List Bool → Nat) (shots : Nat) :
    total 0 c = shots ↔ c [] = shots := by
  rw [total_zero_width]

/-- B4 (F2 in these terms): the empty counts map conserves shots only when shots = 0. -/
theorem empty_counts_conserve_iff (n shots : Nat) :
    total n (fun _ => 0) = shots ↔ shots = 0 := by
  have : ∀ l : List (List Bool), (l.map fun _ => (0 : Nat)).sum = 0 := by
    intro l; induction l <;> simp_all
  simp only [total, this]; omega

end RLTMarqov001B
