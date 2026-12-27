/- ビルド済みの宣言から命題と依存先を読み、空のカーネルから証明ごとに再構成する。 -/
import Main

open Lean

partial def closure (env : Environment) (pending : List Name) (seen : NameSet := {}) :
    IO NameSet := do
  match pending with
  | [] => return seen
  | name :: more =>
    if seen.contains name then return ← closure env more seen
    let some decl := env.find? name | throw <| IO.userError s!"missing dependency {name}"
    if decl.isUnsafe || decl.isPartial then throw <| IO.userError s!"unsafe dependency {name}"
    if decl.isAxiom && ![`propext, `Quot.sound, `Classical.choice].contains name then
      throw <| IO.userError s!"unexpected axiom {name}"
    closure env (decl.getUsedConstantsAsSet.toList ++ more) (seen.insert name)

unsafe def audit (proof goal : Name) : IO Unit := do
  Lean.withImportModules #[{ module := `Assurance }] {} (trustLevel := 0) fun env => do
    let some (.thmInfo thm) := env.find? proof | throw <| IO.userError s!"missing theorem {proof}"
    unless thm.type == mkConst goal do
      throw <| IO.userError s!"different proposition {proof}"
    let dependencies ← closure env [proof]
    let names := String.intercalate "," (dependencies.toList.map (·.toString))
    let ctx := {newConstants := env.constants.map₁, checkQuot := false : Context}
    let (count, _) ← replay ctx (.empty `Assurance) (some proof)
    unless count > 0 do throw <| IO.userError s!"no declarations replayed {proof}"
    IO.println s!"verified {proof} {goal} {count} {names}"
