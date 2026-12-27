/- 要件の比較元に置く状態・遷移・命題。証明の手順はこのファイルに含めない。 -/
namespace Tsugite

-- 初回登録が完了した有効な名簿。識別子に人数の上限を設けない。
structure Change where
  actor : Nat
  target : Nat
  assign : Bool

def change (members : List Nat) (op : Change) : List Nat × Nat :=
  if op.actor ∈ members then
    if op.assign then
      if op.target ∈ members then (members, 200) else (op.target :: members, 200)
    else
      let rest := members.filter (· != op.target)
      if rest = [] then (members, 409) else (rest, 200)
  else (members, 403)

def roster (members : List Nat) (ops : List Change) : List Nat :=
  ops.foldl (fun state op => (change state op).1) members

def AdminSafety : Prop :=
  ∀ (first : Nat) (others : List Nat) (ops : List Change), roster (first :: others) ops ≠ []

-- 同じ承認版について合成した業務時刻を一操作ずつ進める。
-- 取消が確定した時刻以降の最終確認を拒否する。送信後の巻き戻しは含まない。
structure Scope where
  asset : Nat
  project : Nat
  environment : Nat
  deriving DecidableEq

inductive AccessOp where
  | approve
  | cancel
  | check (requested : Scope)

structure Grant where
  clock : Nat
  active : Bool
  revoked : Option Nat
  forwards : List (Scope × Nat)

def pending : Grant := ⟨0, false, none, []⟩

def allowed (g : Grant) (scope requested : Scope) : Bool :=
  g.active && decide (scope = requested) &&
    (match g.revoked with | none => true | some t => g.clock < t)

def access (scope : Scope) (g : Grant) (op : AccessOp) : Grant :=
  let next := {g with clock := g.clock + 1}
  match op with
  | .approve => {next with active := true}
  | .cancel => if g.active && g.revoked.isNone then {next with revoked := some g.clock} else next
  | .check requested =>
    if allowed g scope requested then
      {next with forwards := (requested, g.clock) :: g.forwards}
    else next

def sound (scope : Scope) (g : Grant) : Prop :=
  ∀ entry ∈ g.forwards, entry.1 = scope ∧ entry.2 < g.clock ∧
    ∀ t, g.revoked = some t → entry.2 < t

def ForwardSafety : Prop :=
  ∀ (scope : Scope) (ops : List AccessOp), sound scope (ops.foldl (access scope) pending)

-- 申請者が再申請すると新しい申請版になる。並列の再送は同じ識別子を使う。
inductive ReviewOp where
  | apply (version : Nat)
  | decide (version : Nat) (approve : Bool)

structure Ledger where
  submitted : List Nat
  history : List (Nat × Bool)

def review (ledger : Ledger) (op : ReviewOp) : Ledger :=
  match op with
  | .apply version =>
    if version ∈ ledger.submitted then ledger
    else {ledger with submitted := version :: ledger.submitted}
  | .decide version approve =>
    if version ∈ ledger.submitted ∧ version ∉ ledger.history.map Prod.fst then
      {ledger with history := (version, approve) :: ledger.history}
    else ledger

def emptyLedger : Ledger := ⟨[], []⟩

def ReviewSafety : Prop :=
  ∀ (ops : List ReviewOp), ((ops.foldl review emptyLedger).history.map Prod.fst).Nodup

end Tsugite
