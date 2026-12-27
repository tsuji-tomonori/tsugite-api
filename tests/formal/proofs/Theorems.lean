/- 初期状態の成立と一操作による保存から、任意長の有限列について導出する。 -/
namespace Tsugite

private theorem maintained {α β : Type} (step : α → β → α) (valid : α → Prop)
    (preserves : ∀ a op, valid a → valid (step a op)) (ops : List β)
    (initial : α) (start : valid initial) : valid (ops.foldl step initial) := by
  induction ops generalizing initial with
  | nil => exact start
  | cons op more ih => exact ih _ (preserves initial op start)

private theorem keepAdmin (members : List Nat) (op : Change) (present : members ≠ []) :
    (change members op).1 ≠ [] := by
  unfold change
  split
  · split
    · split
      · exact present
      · exact List.cons_ne_nil _ _
    · dsimp only
      split
      · exact present
      · assumption
  · exact present

theorem lastAdmin : AdminSafety := by
  intro first others ops
  exact maintained (fun state op => (change state op).1) (· ≠ []) keepAdmin ops
    (first :: others) (List.cons_ne_nil _ _)

private theorem tick (scope : Scope) (g : Grant) (ok : sound scope g) :
    sound scope {g with clock := g.clock + 1} := by
  intro entry mem
  obtain ⟨same, prior, safe⟩ := ok entry mem
  exact ⟨same, Nat.lt_succ_of_lt prior, safe⟩

private theorem keepScope (scope : Scope) (g : Grant) (op : AccessOp) (ok : sound scope g) :
    sound scope (access scope g op) := by
  cases op with
  | approve => exact tick scope g ok
  | cancel =>
    simp only [access]
    split
    · intro entry mem
      obtain ⟨same, prior, _⟩ := ok entry mem
      refine ⟨same, Nat.lt_succ_of_lt prior, ?_⟩
      intro t stop
      have time : g.clock = t := Option.some.inj stop
      exact time ▸ prior
    · exact tick scope g ok
  | check requested =>
    simp only [access]
    split
    · rename_i permit
      intro entry mem
      rcases List.mem_cons.mp mem with head | earlier
      · subst entry
        simp [allowed] at permit
        refine ⟨permit.1.2.symm, Nat.lt_succ_self _, ?_⟩
        intro t stop
        change g.revoked = some t at stop
        simp [stop] at permit
        exact permit.2
      · exact tick scope g ok entry earlier
    · exact tick scope g ok

theorem noForward : ForwardSafety := by
  intro scope ops
  apply maintained (access scope) (sound scope) (keepScope scope) ops pending
  simp [sound, pending]

private def uniqueVersions (ledger : Ledger) : Prop := (ledger.history.map Prod.fst).Nodup

private theorem keepHistory (ledger : Ledger) (op : ReviewOp) (ok : uniqueVersions ledger) :
    uniqueVersions (review ledger op) := by
  cases op with
  | apply version =>
    simp only [review]
    split <;> exact ok
  | decide version approve =>
    simp only [review]
    split
    · rename_i permission
      exact List.nodup_cons.mpr ⟨permission.2, ok⟩
    · exact ok

theorem onlyOnce : ReviewSafety := by
  intro ops
  exact maintained review uniqueVersions keepHistory ops emptyLedger List.nodup_nil

end Tsugite
