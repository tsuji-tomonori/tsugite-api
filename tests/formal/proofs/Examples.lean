/- 合法な初期状態からの成功・拒否と、比較元の各ガードを壊したときの反例。 -/
namespace Tsugite

def handover : List Change := [⟨0, 1, true⟩, ⟨1, 0, false⟩]
def sandbox : Scope := ⟨1, 2, 3⟩
def dispatch (ops : List AccessOp) := (ops.foldl (access sandbox) pending).forwards
def reviewed (ops : List ReviewOp) := (ops.foldl review emptyLedger).history

example : change [0] ⟨0, 0, false⟩ = ([0], 409) := by decide
example : change [0] ⟨1, 1, true⟩ = ([0], 403) := by decide
example : roster [0] handover = [1] := by decide
example : dispatch [.check sandbox] = [] := by decide
example : dispatch [.approve, .check ⟨1, 2, 4⟩] = [] := by decide
example : dispatch [.approve, .check sandbox, .cancel] = [(sandbox, 1)] := by decide
example : dispatch [.approve, .cancel, .check sandbox] = [] := by decide
example : reviewed [.decide 1 true] = [] := by decide
example : reviewed [.apply 1, .decide 1 true, .decide 1 true] = [(1, true)] := by decide
example : reviewed [.apply 1, .decide 1 false, .apply 2, .decide 2 true] =
  [(2, true), (1, false)] := by decide

def ExamplesHold : Prop := roster [0] handover = [1] ∧
    dispatch [.approve, .check sandbox] = [(sandbox, 1)] ∧
    reviewed [.apply 1, .decide 1 true] = [(1, true)]

theorem witnesses : ExamplesHold := by unfold ExamplesHold; decide

end Tsugite
