/- 発行SQLとは独立に定める業務上の行、対象集合と操作結果。文字列の内容は不透明とする。 -/
namespace Tsugite

structure RightRow where
  id : String
  asset_id : String
  project : String
  environment : String
  applicant : Option String
  subject : Option String
  decision_note : Option String
  submission : Option String
  stage : Option String
  reason : String
  status : String
  revision : Int
  approval_basis : Option String
  approval_request_id : Option String
  approval_revision : Option Int

structure RuleRow where
  asset_id : String
  environment : String
  project : String
  subject : String
  ops : String
  revision : Int

structure DirectoryRow where
  id : String
  units : String
  revision : Int

-- SQLの行から、業務上比較する列だけを取り出す。重複する結果を消さない。
def holders (rights : List RightRow) (asset env approved : String) :=
  (rights.filter fun a => decide (a.asset_id = asset ∧ a.environment = env ∧
    a.status = approved)).map (fun a => (a.project, a.subject))

def visibleRules (rules : List RuleRow) (rights : List RightRow) (asset user project approved : String) :=
  rules.flatMap fun s =>
    (rights.filter fun a => decide (
      a.asset_id = s.asset_id ∧ a.project = s.project ∧ a.environment = s.environment ∧
      s.asset_id = asset ∧ s.subject = user ∧ s.project = project ∧
      a.status = approved ∧ a.subject = none)).map (fun _ => s)

structure Result (α : Type) where
  keys : List String
  count : Nat
  rows : List α

def revoked (rights : List RightRow) (key revokedStatus : String) (version : Int) : Result RightRow :=
  let target := fun a : RightRow => decide (a.id = key ∧ a.revision = version)
  let keys := (rights.filter target).map RightRow.id
  ⟨keys, keys.length, rights.map (fun a =>
    if target a then {a with status := revokedStatus, revision := version + 1} else a)⟩

def replaced (tree : List DirectoryRow) (units adminKey : String) (version : Int) : Result DirectoryRow :=
  let target := fun d : DirectoryRow => decide (d.id = adminKey ∧ d.revision = version)
  let keys := (tree.filter target).map DirectoryRow.id
  ⟨keys, keys.length, tree.map (fun d =>
    if target d then {d with units := units, revision := version + 1} else d)⟩

-- SQLで一致する行がなければ行も件数も変化しない。拒否と版競合の両方に使う。
def updateRows {α : Type} (rows : List α) (key : α → String)
    (predicate : α → Bool) (assign : α → α) : Result α :=
  let matched := rows.filter predicate
  ⟨matched.map key, matched.length, rows.map (fun r => if predicate r then assign r else r)⟩

theorem unchanged {α : Type} (rows : List α) (key : α → String)
    (predicate : α → Bool) (assign : α → α) (miss : ∀ r ∈ rows, predicate r = false) :
    updateRows rows key predicate assign = ⟨[], 0, rows⟩ := by
  have empty : rows.filter predicate = [] := by
    apply List.eq_nil_iff_forall_not_mem.mpr
    intro a mem
    obtain ⟨ha, yes⟩ := List.mem_filter.mp mem
    simp [miss a ha] at yes
  unfold updateRows
  simp only [empty, List.map_nil, List.length_nil, Result.mk.injEq, true_and]
  exact List.map_congr_left (g := id) (fun r hr => by simp [miss r hr]) |>.trans (List.map_id _)

end Tsugite


namespace Tsugite

-- REQ-027/AC-01/grants.handoffTest SQL 8d44d2c5920f7fbf55a5
def SqlLookup : Prop :=
  ∀ (rights : List RightRow) (key : String),
    (rights.filter (fun a => decide (a.id = key))).map (fun a => (⟨a.id, a.asset_id, a.project, a.environment, a.applicant, a.subject, a.decision_note, a.submission, a.stage, a.reason, a.status, a.revision, a.approval_basis, a.approval_request_id, a.approval_revision⟩ : RightRow)) = rights.filter (fun a => decide (a.id = key))

theorem sqlLookup : SqlLookup := by
  intro rights key
  exact List.map_id _

-- REQ-028/AC-06/test_active_entitlements_follow_effective_lifecycle SQL b1f0acdf2964d65a1f15
def SqlHolders : Prop :=
  ∀ (rights : List RightRow) (asset env approved : String),
    (rights.filter (fun a => decide (a.asset_id = asset ∧ a.environment = env ∧ a.status = approved))).map (fun a => (a.project, a.subject)) = holders rights asset env approved

theorem sqlHolders : SqlHolders := by
  intro rights
  intros
  rfl

-- REQ-027/AC-01/grants.handoffTest SQL f10850a58322f11205a7
def SqlRules : Prop :=
  ∀ (rights : List RightRow) (rules : List RuleRow) (asset user project approved : String),
    rules.flatMap (fun s => (rights.filter (fun a => decide (a.asset_id = s.asset_id ∧ a.project = s.project ∧ a.environment = s.environment ∧ s.asset_id = asset ∧ s.subject = user ∧ s.project = project ∧ a.status = approved ∧ a.subject = none))).map (fun _ => (⟨s.asset_id, s.environment, s.project, s.subject, s.ops, s.revision⟩ : RuleRow))) = visibleRules rules rights asset user project approved

theorem sqlRules : SqlRules := by
  intro rights
  intros
  rfl

-- REQ-047/AC-02/grants.reapplyTest SQL b03a002d0076403b82bb
def SqlRevoke : Prop :=
  ∀ (rights : List RightRow) (key revokedStatus : String) (version : Int),
    updateRows rights RightRow.id (fun a => decide (a.id = key ∧ a.revision = version)) (fun a => {a with status := revokedStatus, revision := version + 1}) = revoked rights key revokedStatus version ∧
    ((∀ r ∈ rights, (fun a => decide (a.id = key ∧ a.revision = version)) r = false) → updateRows rights RightRow.id (fun a => decide (a.id = key ∧ a.revision = version)) (fun a => {a with status := revokedStatus, revision := version + 1}) = ⟨[], 0, rights⟩)

theorem sqlRevoke : SqlRevoke := by
  intro rights key revokedStatus version
  constructor
  · simp only [updateRows, revoked, List.length_map]
  · exact unchanged rights RightRow.id (fun a => decide (a.id = key ∧ a.revision = version)) _

-- REQ-066/AC-01/administrators.handoverTest SQL f405006171e571e30e0c
def SqlAdmins : Prop :=
  ∀ (tree : List DirectoryRow) (units adminKey : String) (version : Int),
    updateRows tree DirectoryRow.id (fun d => decide (d.id = adminKey ∧ d.revision = version)) (fun d => {d with units := units, revision := version + 1}) = replaced tree units adminKey version ∧
    ((∀ r ∈ tree, (fun d => decide (d.id = adminKey ∧ d.revision = version)) r = false) → updateRows tree DirectoryRow.id (fun d => decide (d.id = adminKey ∧ d.revision = version)) (fun d => {d with units := units, revision := version + 1}) = ⟨[], 0, tree⟩)

theorem sqlAdmins : SqlAdmins := by
  intro tree units adminKey version
  constructor
  · simp only [updateRows, replaced, List.length_map]
  · exact unchanged tree DirectoryRow.id (fun d => decide (d.id = adminKey ∧ d.revision = version)) _

end Tsugite
