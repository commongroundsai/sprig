/-!
# Sprig 0.1, defined

`run` takes a source text and gives its result, or `none` if there is none (refused, or
stopped by an error). `Keeps` is the promise every later version must prove. The same
language in words is `../0.1.md`; `Check.lean` runs the published cases against this file.
-/

namespace Sprig01

inductive Val where
  | int (i : Int)
  | str (s : String)
  | bool (b : Bool)
  | none
deriving DecidableEq, Repr

def maxInt : Nat := 2 ^ 63 - 1
def maxString : Nat := 4096
def maxSource : Nat := 8192
def maxParens : Nat := 32

/-- The values that exist in Sprig 0.1. -/
def Fits : Val → Prop
  | .int i => i.natAbs ≤ maxInt
  | .str s => s.utf8ByteSize ≤ maxString
  | _ => True

instance : DecidablePred Fits := fun v => by cases v <;> simp only [Fits] <;> infer_instance

def fit (v : Val) : Option Val := if Fits v then some v else none

/-! ## Trees and what they mean -/

inductive Arith where | add | sub | mul | div | mod
deriving DecidableEq, Repr

inductive Cmp where | eq | ne | lt | le | gt | ge
deriving DecidableEq, Repr

mutual
inductive Expr where
  | val (v : Val)
  | choice (value test otherwise : Expr)
  | or (a b : Expr)
  | and (a b : Expr)
  | not (a : Expr)
  | sign (negative : Bool) (a : Expr)
  | arith (op : Arith) (a b : Expr)
  | compare (first : Expr) (rest : Chain)
inductive Chain where
  | nil
  | cons (op : Cmp) (next : Expr) (rest : Chain)
end

def truth : Val → Bool
  | .int i => i ≠ 0
  | .str s => !s.isEmpty
  | .bool b => b
  | .none => false

/-- `True == 1` and `False == 0`, as in Python. -/
def same : Val → Val → Bool
  | .bool a, .int i => (if a then 1 else 0) = i
  | .int i, .bool a => (if a then 1 else 0) = i
  | a, b => a = b

def compare (op : Cmp) (a b : Val) : Option Bool :=
  match op, a, b with
  | .eq, a, b => some (same a b)
  | .ne, a, b => some (!same a b)
  | .lt, .int a, .int b => some (a < b)
  | .le, .int a, .int b => some (a ≤ b)
  | .gt, .int a, .int b => some (b < a)
  | .ge, .int a, .int b => some (b ≤ a)
  | .lt, .str a, .str b => some (a < b)
  | .le, .str a, .str b => some (!(b < a))
  | .gt, .str a, .str b => some (b < a)
  | .ge, .str a, .str b => some (!(a < b))
  | _, _, _ => none

def rep (s : String) (times : Int) : Option Val :=
  if s.utf8ByteSize * times.toNat ≤ maxString then fit (.str (String.join (List.replicate times.toNat s)))
  else none

def arith (op : Arith) (a b : Val) : Option Val :=
  match op, a, b with
  | .add, .int a, .int b => fit (.int (a + b))
  | .sub, .int a, .int b => fit (.int (a - b))
  | .mul, .int a, .int b => fit (.int (a * b))
  | .div, .int a, .int b => if b = 0 then none else fit (.int (Int.fdiv a b))
  | .mod, .int a, .int b => if b = 0 then none else fit (.int (Int.fmod a b))
  | .add, .str a, .str b => fit (.str (a ++ b))
  | .mul, .str s, .int n => if s.isEmpty then fit (.str "") else rep s n
  | .mul, .int n, .str s => if s.isEmpty then fit (.str "") else rep s n
  | _, _, _ => none

mutual
def eval : Expr → Option Val
  | .val v => fit v
  | .choice value test otherwise => do if truth (← eval test) then eval value else eval otherwise
  | .or a b => do let x ← eval a; if truth x then some x else eval b
  | .and a b => do let x ← eval a; if truth x then eval b else some x
  | .not a => do some (.bool (!truth (← eval a)))
  | .sign negative a => do
      match ← eval a with
      | .int i => fit (.int (if negative then -i else i))
      | _ => none
  | .arith op a b => do arith op (← eval a) (← eval b)
  | .compare first rest => do evalChain (← eval first) rest
/-- `a < b < c` looks at `c` only if `a < b`. -/
def evalChain (left : Val) : Chain → Option Val
  | .nil => some (.bool true)
  | .cons op next rest => do
      let right ← eval next
      if ← compare op left right then evalChain right rest else some (.bool false)
end

/-! ## Reading: characters to tokens -/

inductive Tok where
  | val (v : Val)
  | word (w : String)
  | sym (s : String)
deriving DecidableEq, Repr

def hidden (c : Char) : Bool :=
  let n := c.toNat
  n < 0x20 || (0x7F ≤ n && n < 0xA0) || n == 0xAD || n == 0x61C || n == 0x200E || n == 0x200F || n == 0x2028 || n == 0x2029
    || (0x202A ≤ n && n ≤ 0x202E) || (0x2066 ≤ n && n ≤ 0x2069) || n == 0xFEFF

def plain (c : Char) : Bool := c == '\t' || !hidden c
def digit (c : Char) : Bool := '0' ≤ c && c ≤ '9'
def letter (c : Char) : Bool := ('a' ≤ c && c ≤ 'z') || ('A' ≤ c && c ≤ 'Z') || c == '_'

def number (ds : List Char) : Nat := ds.foldl (fun n d => 10 * n + (d.toNat - '0'.toNat)) 0

def hexDigit (c : Char) : Option Nat :=
  if digit c then some (c.toNat - '0'.toNat)
  else if 'a' ≤ c && c ≤ 'f' then some (c.toNat - 'a'.toNat + 10)
  else if 'A' ≤ c && c ≤ 'F' then some (c.toNat - 'A'.toNat + 10)
  else none

/-- `width` hexadecimal digits naming one character. -/
def hexChar (width : Nat) (cs : List Char) : Option (Char × List Char) := do
  let ds := cs.take width
  if ds.length ≠ width then none
  let n ← ds.foldlM (fun n d => do some (16 * n + (← hexDigit d))) 0
  if n.isValidChar then some (Char.ofNat n, cs.drop width) else none

/-- The rest of a string after its opening quote, with what follows it. -/
def string (quote : Char) : Nat → List Char → List Char → Option (String × List Char)
  | 0, _, _ => none
  | fuel + 1, cs, out =>
    match cs with
    | [] => none
    | '\\' :: 'n' :: cs => string quote fuel cs ('\n' :: out)
    | '\\' :: 'r' :: cs => string quote fuel cs ('\r' :: out)
    | '\\' :: 't' :: cs => string quote fuel cs ('\t' :: out)
    | '\\' :: '\\' :: cs => string quote fuel cs ('\\' :: out)
    | '\\' :: '\'' :: cs => string quote fuel cs ('\'' :: out)
    | '\\' :: '"' :: cs => string quote fuel cs ('"' :: out)
    | '\\' :: 'x' :: cs => do let (c, cs) ← hexChar 2 cs; string quote fuel cs (c :: out)
    | '\\' :: 'u' :: cs => do let (c, cs) ← hexChar 4 cs; string quote fuel cs (c :: out)
    | '\\' :: 'U' :: cs => do let (c, cs) ← hexChar 8 cs; string quote fuel cs (c :: out)
    | '\\' :: _ => none
    | c :: cs =>
      if c = quote then some (String.ofList out.reverse, cs)
      else if plain c then string quote fuel cs (c :: out) else none

def comment : List Char → Option (List Char)
  | [] => some []
  | '\n' :: cs => some ('\n' :: cs)
  | '\r' :: '\n' :: cs => some ('\n' :: cs)
  | c :: cs => if plain c then comment cs else none

def word (w : String) : Option Tok :=
  match w with
  | "True" => some (.val (.bool true))
  | "False" => some (.val (.bool false))
  | "None" => some (.val .none)
  | "and" | "or" | "not" | "if" | "else" => some (.word w)
  | _ => none

/-- `depth` counts open parentheses; `ended` says the line holding the expression is over. -/
def tokens : Nat → Nat → Bool → List Char → List Tok → Option (List Tok)
  | 0, _, _, _, _ => none
  | fuel + 1, depth, ended, cs, out =>
    let sym (s : String) (cs : List Char) := if ended then none else tokens fuel depth ended cs (.sym s :: out)
    match cs with
    | [] => some out.reverse
    | ' ' :: cs | '\t' :: cs => tokens fuel depth ended cs out
    | '\n' :: cs | '\r' :: '\n' :: cs => tokens fuel depth (ended || (depth = 0 && !out.isEmpty)) cs out
    | '#' :: '!' :: _ => none
    | '#' :: cs => do tokens fuel depth ended (← comment cs) out
    | '/' :: '/' :: cs => sym "//" cs
    | '=' :: '=' :: cs => sym "==" cs
    | '!' :: '=' :: cs => sym "!=" cs
    | '<' :: '=' :: cs => sym "<=" cs
    | '>' :: '=' :: cs => sym ">=" cs
    | '<' :: cs => sym "<" cs
    | '>' :: cs => sym ">" cs
    | '+' :: cs => sym "+" cs
    | '-' :: cs => sym "-" cs
    | '*' :: cs => sym "*" cs
    | '%' :: cs => sym "%" cs
    | '(' :: cs => if ended || depth = maxParens then none else tokens fuel (depth + 1) ended cs (.sym "(" :: out)
    | ')' :: cs => if ended || depth = 0 then none else tokens fuel (depth - 1) ended cs (.sym ")" :: out)
    | c :: cs =>
      if ended then none
      else if digit c then
        let ds := c :: cs.takeWhile digit
        let rest := cs.dropWhile digit
        if rest.head?.any (fun c => letter c || c == '.') then none
        else if ds.length > 1 && c == '0' then none
        else if number ds > maxInt then none
        else tokens fuel depth ended rest (.val (.int (number ds)) :: out)
      else if letter c then do
        let more (c : Char) := letter c || digit c
        tokens fuel depth ended (cs.dropWhile more) ((← word (String.ofList (c :: cs.takeWhile more))) :: out)
      else if c = '\'' || c = '"' then do
        let (s, rest) ← string c (cs.length + 1) cs []
        if s.utf8ByteSize > maxString || rest.head?.any (fun c => c == '\'' || c == '"') then none
        else tokens fuel depth ended rest (.val (.str s) :: out)
      else none

/-! ## Reading: tokens to a tree -/

def cmpOf : Tok → Option Cmp
  | .sym "==" => some .eq | .sym "!=" => some .ne | .sym "<" => some .lt
  | .sym "<=" => some .le | .sym ">" => some .gt | .sym ">=" => some .ge
  | _ => none
def sumOf : Tok → Option Arith
  | .sym "+" => some .add | .sym "-" => some .sub | _ => none
def productOf : Tok → Option Arith
  | .sym "*" => some .mul | .sym "//" => some .div | .sym "%" => some .mod | _ => none

mutual
def choice : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, ts => do
    let (value, ts) ← disj n ts
    match ts with
    | .word "if" :: ts => do
      let (test, ts) ← disj n ts
      match ts with
      | .word "else" :: ts => do let (otherwise, ts) ← choice n ts; some (.choice value test otherwise, ts)
      | _ => none
    | _ => some (value, ts)
def disj : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, ts => do
    let (a, ts) ← conj n ts
    match ts with
    | .word "or" :: ts => do let (b, ts) ← disj n ts; some (.or a b, ts)
    | _ => some (a, ts)
def conj : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, ts => do
    let (a, ts) ← negated n ts
    match ts with
    | .word "and" :: ts => do let (b, ts) ← conj n ts; some (.and a b, ts)
    | _ => some (a, ts)
def negated : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, .word "not" :: ts => do let (a, ts) ← negated n ts; some (.not a, ts)
  | n + 1, ts => do
    let (first, ts) ← sum n ts
    let (rest, ts) ← chain n ts
    match rest with
    | .nil => some (first, ts)
    | rest => some (.compare first rest, ts)
def chain : Nat → List Tok → Option (Chain × List Tok)
  | 0, _ => none
  | _ + 1, [] => some (.nil, [])
  | n + 1, t :: ts =>
    match cmpOf t with
    | none => some (.nil, t :: ts)
    | some op => do
      let (next, ts) ← sum n ts
      let (rest, ts) ← chain n ts
      some (.cons op next rest, ts)
def sum : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, ts => do let (a, ts) ← product n ts; sumMore n a ts
def sumMore : Nat → Expr → List Tok → Option (Expr × List Tok)
  | 0, _, _ => none
  | _ + 1, a, [] => some (a, [])
  | n + 1, a, t :: ts =>
    match sumOf t with
    | none => some (a, t :: ts)
    | some op => do let (b, ts) ← product n ts; sumMore n (.arith op a b) ts
def product : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, ts => do let (a, ts) ← signed n ts; productMore n a ts
def productMore : Nat → Expr → List Tok → Option (Expr × List Tok)
  | 0, _, _ => none
  | _ + 1, a, [] => some (a, [])
  | n + 1, a, t :: ts =>
    match productOf t with
    | none => some (a, t :: ts)
    | some op => do let (b, ts) ← signed n ts; productMore n (.arith op a b) ts
def signed : Nat → List Tok → Option (Expr × List Tok)
  | 0, _ => none
  | n + 1, .sym "-" :: ts => do let (a, ts) ← signed n ts; some (.sign true a, ts)
  | n + 1, .sym "+" :: ts => do let (a, ts) ← signed n ts; some (.sign false a, ts)
  | _ + 1, .val v :: ts => some (.val v, ts)
  | n + 1, .sym "(" :: ts => do
    match ← choice n ts with
    | (a, .sym ")" :: ts) => some (a, ts)
    | _ => none
  | _ + 1, _ => none
end

def header : List Char := "#!sprig.run/spec/sprig/0.1".toList

/-- The source without its first line, when that line is the header. -/
def body (cs : List Char) : Option (List Char) :=
  if !"#!".toList.isPrefixOf cs then some cs
  else if !header.isPrefixOf cs then none
  else match cs.drop header.length with
    | [] => some []
    | '\n' :: cs | '\r' :: '\n' :: cs => some cs
    | _ => none

def parse (source : String) : Option Expr := do
  if source.utf8ByteSize > maxSource then none
  let cs ← body source.toList
  let ts ← tokens (cs.length + 1) 0 false cs []
  match ← choice (12 * (ts.length + 1)) ts with
  | (e, []) => some e
  | _ => none

/-- What a Sprig 0.1 program does. -/
def run (source : String) : Option Val := do eval (← parse source)

/-! ## The promise -/

/-- **What ran still runs.** Wherever 0.1 gives a result, `later` gives the same one.
Of a program that 0.1 refuses, or stops with an error, nothing is said. -/
def Keeps (later : String → Option Val) : Prop :=
  ∀ source v, run source = some v → later source = some v

theorem run_keeps : Keeps run := fun _ _ h => h

/-! ## Every result is a Sprig 0.1 value -/

theorem fit_fits {v w : Val} (h : fit v = some w) : Fits w := by
  unfold fit at h; split at h
  · cases h; assumption
  · cases h

theorem arith_fits {op a b w} (h : arith op a b = some w) : Fits w := by
  unfold arith rep at h
  repeat' split at h
  all_goals first | exact fit_fits h | cases h

mutual
theorem eval_fits : ∀ (e : Expr) (v : Val), eval e = some v → Fits v
  | .val _, v, h => by rw [eval] at h; exact fit_fits h
  | .choice value test otherwise, v, h => by
      rw [eval] at h
      cases ht : eval test with
      | none => simp [ht] at h
      | some t =>
        simp only [ht, Option.bind_eq_bind, Option.bind_some] at h
        split at h
        · exact eval_fits value v h
        · exact eval_fits otherwise v h
  | .or a b, v, h => by
      rw [eval] at h
      cases ha : eval a with
      | none => simp [ha] at h
      | some x =>
        simp only [ha, Option.bind_eq_bind, Option.bind_some] at h
        split at h
        · cases h; exact eval_fits a _ ha
        · exact eval_fits b v h
  | .and a b, v, h => by
      rw [eval] at h
      cases ha : eval a with
      | none => simp [ha] at h
      | some x =>
        simp only [ha, Option.bind_eq_bind, Option.bind_some] at h
        split at h
        · exact eval_fits b v h
        · cases h; exact eval_fits a _ ha
  | .not a, v, h => by
      rw [eval] at h
      cases ha : eval a with
      | none => simp [ha] at h
      | some x => simp only [ha, Option.bind_eq_bind, Option.bind_some] at h; cases h; trivial
  | .sign _ a, v, h => by
      rw [eval] at h
      cases ha : eval a with
      | none => simp [ha] at h
      | some x =>
        simp only [ha, Option.bind_eq_bind, Option.bind_some] at h
        split at h
        · exact fit_fits h
        · cases h
  | .arith _ a b, v, h => by
      rw [eval] at h
      cases ha : eval a with
      | none => simp [ha] at h
      | some x =>
        cases hb : eval b with
        | none => simp [ha, hb] at h
        | some y => simp only [ha, hb, Option.bind_eq_bind, Option.bind_some] at h; exact arith_fits h
  | .compare first rest, v, h => by
      rw [eval] at h
      cases ha : eval first with
      | none => simp [ha] at h
      | some x => simp only [ha, Option.bind_eq_bind, Option.bind_some] at h; exact chain_fits rest x v h
theorem chain_fits : ∀ (c : Chain) (left v : Val), evalChain left c = some v → Fits v
  | .nil, _, v, h => by rw [evalChain] at h; cases h; trivial
  | .cons op next rest, left, v, h => by
      rw [evalChain] at h
      cases hn : eval next with
      | none => simp [hn] at h
      | some right =>
        simp only [hn, Option.bind_eq_bind, Option.bind_some] at h
        cases hc : compare op left right with
        | none => simp [hc] at h
        | some b =>
          simp only [hc, Option.bind_some] at h
          split at h
          · exact chain_fits rest right v h
          · cases h; trivial
end

/-- A result is never an oversized integer or string. -/
theorem run_fits {source v} (h : run source = some v) : Fits v := by
  unfold run at h
  cases hp : parse source with
  | none => simp [hp] at h
  | some e => simp only [hp, Option.bind_eq_bind, Option.bind_some] at h; exact eval_fits e v h

/-! ## Writing a result -/

def hex (width n : Nat) : List Char :=
  let ds := Nat.toDigits 16 n
  List.replicate (width - ds.length) '0' ++ ds

def showChar (quote c : Char) : List Char :=
  if c = '\\' || c = quote then ['\\', c]
  else if c = '\n' then ['\\', 'n'] else if c = '\r' then ['\\', 'r'] else if c = '\t' then ['\\', 't']
  else if hidden c then (if c.toNat < 0x100 then '\\' :: 'x' :: hex 2 c.toNat else '\\' :: 'u' :: hex 4 c.toNat)
  else [c]

def Val.show : Val → String
  | .int i => toString i
  | .bool b => if b then "True" else "False"
  | .none => "None"
  | .str s =>
    let quote := if s.contains '\'' && !s.contains '"' then '"' else '\''
    String.ofList (quote :: s.toList.flatMap (showChar quote) ++ [quote])

end Sprig01
