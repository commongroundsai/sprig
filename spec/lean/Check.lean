import Lean.Data.Json
import Sprig01

/-! Runs published cases against the definition: `lake exe check ../0.1-cases.json`.
Each case is `[source, result]`, the result as Sprig shows it, or null where 0.1 gives none. -/

open Lean

def main (args : List String) : IO UInt32 := do
  let mut bad := 0
  let mut count := 0
  for path in args do
    let json ← IO.ofExcept (Json.parse (← IO.FS.readFile path))
    for part in ["promised", "none_today"] do
      for case in ← IO.ofExcept (json.getObjVal? part >>= Json.getArr?) do
        let source ← IO.ofExcept (case.getArrVal? 0 >>= Json.getStr?)
        let want := (case.getArrVal? 1 >>= Json.getStr?).toOption
        let got := (Sprig01.run source).map Sprig01.Val.show
        count := count + 1
        if got != want then
          bad := bad + 1
          if bad ≤ 10 then IO.println s!"{repr source}\n  expected {repr want}\n  got      {repr got}"
  IO.println s!"{count} cases, {bad} different"
  return if bad == 0 && count > 0 then 0 else 1
