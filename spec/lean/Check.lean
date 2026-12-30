import Lean.Data.Json
import Seed

/-! Runs cases made by `python/tests/make_cases.py` and compares each end with the Python runtime's.
Codes are numbered, the used before the user; a value is null, true, a number, {"t": text}, {"f": the 64 bits of a float, as a number}, {"c": number} or {"e": number},
the last an endpoint. A case is [Code, arguments, what was sent, how it ended, the value]. -/

open Lean Seed

def item (α : Type) [FromJson α] (j : Json) (i : Nat) : Except String α := j.getArrVal? i >>= fromJson?

def value (codes : Array Code) (j : Json) : Except String Val :=
  match j with
  | .null => .ok .none
  | .bool b => .ok (.bool b)
  | .num n => .ok (.int n.mantissa)
  | _ => match j.getObjVal? "t" with
    | .ok t => do .ok (.text (← t.getStr?).toList.toArray)
    | .error _ => if let .ok e := j.getObjVal? "e" then do .ok (.endpoint (← e.getNat?)) else if let .ok f := j.getObjVal? "f" then do
      .ok (.float (← f.getNat?).toUInt64) else do
      match codes[← (← j.getObjVal? "c").getNat?]? with
      | some c => .ok (.code c)
      | none => .error "no such Code"

def code (codes : Array Code) (j : Json) : Except String Code := do
  let rows ← (← item (Array (Array Json)) j 2).mapM fun row => row.toList.mapM (value codes)
  match make (← value codes (← j.getArrVal? 0)) (← value codes (← j.getArrVal? 1)) rows.toList with
  | .ok c => .ok c
  | .error _ => .error "the definition refuses a Code that Python made"

mutual
partial def same : Val → Val → Bool
  | .none, .none => true
  | .bool a, .bool b => a == b
  | .int a, .int b => a == b
  | .float a, .float b => a == b
  | .text a, .text b => a == b
  | .code a, .code b => sameCode a b
  | _, _ => false
partial def sameCode (a b : Code) : Bool :=
  a.args == b.args && a.registers == b.registers && a.rows.size == b.rows.size && (a.rows.zip b.rows).all fun
    | (.const r v, .const s w) => r == s && same v w
    | (.copy a b, .copy c d) => a == c && b == d
    | (.self a, .self b) => a == b
    | (.prim r p xs, .prim s q ys) => r == s && p == q && xs == ys
    | (.call r f xs, .call s g ys) => r == s && f == g && xs == ys
    | (.jump a, .jump b) => a == b
    | (.branch a b c, .branch d e f) => a == d && b == e && c == f
    | (.ret a, .ret b) => a == b
    | _ => false
end

def main (args : List String) : IO UInt32 := do
  let json ← IO.ofExcept (Json.parse (← IO.FS.readFile args[0]!))
  let mut codes := #[]
  for c in ← IO.ofExcept (json.getObjValAs? (Array Json) "codes") do
    codes := codes.push (← IO.ofExcept (code codes c))
  let mut bad := 0
  let mut messages := 0
  let mut seen := #[0, 0, 0]
  let cases ← IO.ofExcept (json.getObjValAs? (Array Json) "cases")
  for case in cases do
    let c ← IO.ofExcept do codes[← item Nat case 0]?.getDM (.error "no such Code")
    let xs ← IO.ofExcept do (← item (Array Json) case 1).toList.mapM (value codes)
    let kind ← IO.ofExcept (item String case 3)
    let want ← IO.ofExcept do (← item (Array (Array Json)) case 2).toList.mapM fun m => do
      .ok (← (m[0]?.getD Json.null).getNat?, ← value codes (m[1]?.getD Json.null))
    let (ended, sent) := run 20000000 c xs
    messages := messages + sent.length
    let ok ← match ended with
      | .value v => do
        seen := seen.modify 0 (· + 1)
        pure (kind == "value" && same v (← IO.ofExcept ((case.getArrVal? 4).toOption.getD Json.null |> value codes)))
      | .stop .error => seen := seen.modify 1 (· + 1); pure (kind == "error")
      | .stop .notYet => seen := seen.modify 2 (· + 1); pure (kind == "not yet")
      | .outOfFuel => pure false
    if !ok || sent.length != want.length || !(sent.zip want).all (fun (a, b) => a.1 == b.1 && same a.2 b.2) then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"different: {case.compress.take 300}"
  IO.println s!"{codes.size} Codes, {cases.size} runs: {seen[0]!} values, {seen[1]!} errors, {seen[2]!} not yet; {messages} messages; {bad} different"
  return if bad == 0 && cases.size > 0 then 0 else 1
