/-!
# The seed of Sprig: what a Code does

`run fuel code args` is the whole meaning of a Code. `Keeps` is the promise every later
runtime must prove. Rule numbers are those of `../seed.md`. The text form of a Code and
its address [12 to 16] are not defined here yet.
-/

namespace Seed

/-- The primitives [17]. -/
inductive Prim where
  | add | sub | mul | truediv | floordiv | mod | neg | eq | lt | le
  | len | get | slice | ord | chr | new | append | set | code | fail
deriving DecidableEq, Repr

mutual
/-- Values [5]. A list is a place in the run's memory; everything else is immutable [8]. -/
inductive Val where
  | none
  | bool (b : Bool)
  | int (i : Int)
  /-- A float is its 64 bits, by IEEE 754. There is one NaN. -/
  | float (bits : UInt64)
  | text (s : Array Char)
  | code (c : Code)
  | list (at_ : Nat)
  | endpoint (n : Nat)
/-- A Code [9]. -/
inductive Code where
  | mk (args registers : Nat) (rows : Array Row)
/-- Instructions [10]. Registers and places in the code are numbers. -/
inductive Row where
  | const (r : Nat) (v : Val)
  | copy (r s : Nat)
  | self (r : Nat)
  | prim (r : Nat) (p : Prim) (xs : List Nat)
  | call (r f : Nat) (xs : List Nat)
  | jump (to : Nat)
  | branch (r yes no : Nat)
  | ret (r : Nat)
end

instance : Inhabited Val := ⟨.none⟩

def Code.args : Code → Nat | .mk a _ _ => a
def Code.registers : Code → Nat | .mk _ r _ => r
def Code.rows : Code → Array Row | .mk _ _ rs => rs

/-- The ways to stop without a value [2]. Out of fuel is separate. -/
inductive Stop where | error | notYet
deriving DecidableEq, Repr

abbrev Memory := Array (Array Val)
abbrev Do := Except Stop

def error {α} : Do α := .error .error
def notYet {α} : Do α := .error .notYet

def limit : Nat := 2 ^ 63 - 1
def fit (i : Int) : Do Val := if i.natAbs ≤ limit then .ok (.int i) else notYet

/-- What may be a constant, an argument or a result [8]. -/
def Val.immutable : Val → Bool | .list _ | .endpoint _ => false | _ => true

/-- What a program may be given: also a way out [23]. -/
def Val.givable : Val → Bool | .endpoint _ => true | .int i => i.natAbs ≤ limit | v => v.immutable

/-- What may be sent [23]. -/
def Val.sendable : Val → Bool | .code _ => false | v => v.immutable

/-! ## Making a Code [11] -/

def Prim.ofName : String → Option Prim
  | "add" => some .add | "sub" => some .sub | "mul" => some .mul
  | "floordiv" => some .floordiv | "mod" => some .mod | "lt" => some .lt | "truediv" => some .truediv
  | "neg" => some .neg | "le" => some .le | "eq" => some .eq | "len" => some .len | "getitem" => some .get
  | "slice" => some .slice | "ord" => some .ord | "chr" => some .chr | "list.new" => some .new
  | "append" => some .append | "setitem" => some .set | "code.new" => some .code
  | "fail" => some .fail | _ => none

/-- An operand that must be a number below `n`: a register, or a place in the code. -/
def below (n : Nat) : Val → Do Nat
  | .int i => if 0 ≤ i ∧ i < n then .ok i.toNat else error
  | _ => error

def constant : Val → Do Val
  | .int i => fit i
  | .endpoint _ => notYet
  | .float _ => notYet                              -- a float cannot be written in the text of a Code yet
  | v => if v.immutable then .ok v else error

def named : Val → Do Prim
  | .text s => match Prim.ofName (String.ofList s.toList) with | some p => .ok p | none => notYet
  | _ => notYet

/-- One instruction from a list of values. Operands are looked at from left to right. -/
def makeRow (registers places : Nat) (row : List Val) : Do Row :=
  let r := below registers
  let t := below places
  match row with
  | .text s :: xs =>
    match String.ofList s.toList, xs with
    | "const", [a, v] => do .ok (.const (← r a) (← constant v))
    | "copy", [a, b] => do .ok (.copy (← r a) (← r b))
    | "self", [a] => do .ok (.self (← r a))
    | "do", a :: p :: xs => do .ok (.prim (← r a) (← named p) (← xs.mapM r))
    | "call", a :: f :: xs => do .ok (.call (← r a) (← r f) (← xs.mapM r))
    | "jump", [a] => do .ok (.jump (← t a))
    | "branch", [a, b, c] => do .ok (.branch (← r a) (← t b) (← t c))
    | "return", [a] => do .ok (.ret (← r a))
    | "const", _ | "copy", _ | "self", _ | "do", _ | "call", _ | "jump", _ | "branch", _ | "return", _ => error
    | _, _ => notYet
  | _ => notYet

def Row.ends : Row → Bool | .jump _ | .branch .. | .ret _ => true | _ => false

def make (args registers : Val) (rows : List (List Val)) : Do Code :=
  match args, registers with
  | .int a, .int n =>
    if 0 ≤ a ∧ a ≤ n then do
      let out ← rows.mapM (makeRow n.toNat rows.length)
      if out.getLast?.any Row.ends then .ok (.mk a.toNat n.toNat out.toArray) else error
    else error
  | _, _ => error

/-! ## Primitives [17] -/

def ints (f : Int → Int → Do Val) : Val → Val → Do Val
  | .int a, .int b => f a b
  | _, _ => notYet

/-- The value of a float. Its arithmetic is the machine's, which follows IEEE 754; nothing is proved about it here. -/
def flo (f : Float) : Val := .float (if f.isNaN then 0x7ff8000000000000 else f.toBits)

/-- Up to here, every integer is exactly a float. An integer past it does not meet a float yet. -/
def exact : Nat := 9007199254740992

def asFloat : Val → Do Float
  | .float b => .ok (Float.ofBits b)
  | .int i => if i.natAbs ≤ exact then .ok (Float.ofInt i) else notYet
  | _ => notYet

def floats (f : Float → Float → Do Val) (a b : Val) : Do Val := do
  let x ← asFloat a
  let y ← asFloat b
  f x y

/-- Two integers, or two numbers of which one is a float. -/
def nums (whole : Int → Int → Do Val) (float : Float → Float → Do Val) : Val → Val → Do Val
  | .int a, .int b => whole a b
  | .float a, b => floats float (.float a) b
  | a, .float b => floats float a (.float b)
  | _, _ => notYet

def equal : Val → Val → Do Val
  | .int _, .bool _ | .bool _, .int _ | .float _, .bool _ | .bool _, .float _ => notYet
  | .float a, .float b => .ok (.bool (Float.ofBits a == Float.ofBits b))
  | .float a, .int b => floats (fun x y => .ok (.bool (x == y))) (.float a) (.int b)
  | .int a, .float b => floats (fun x y => .ok (.bool (x == y))) (.int a) (.float b)
  | .list _, _ | _, .list _ | .code _, _ | _, .code _ | .endpoint _, _ | _, .endpoint _ => notYet
  | .none, .none => .ok (.bool true)
  | .bool a, .bool b => .ok (.bool (a == b))
  | .int a, .int b => .ok (.bool (a == b))
  | .text a, .text b => .ok (.bool (a == b))
  | _, _ => .ok (.bool false)

def items (m : Memory) : Val → Do (Array Val)
  | .list l => match m[l]? with | some xs => .ok xs | none => error
  | _ => notYet

/-- A place in something of length `n`. -/
def place (n : Nat) : Val → Do Nat
  | .int i => if i < 0 then notYet else if i < n then .ok i.toNat else error
  | _ => notYet

def apply (p : Prim) (xs : List Val) (m : Memory) : Do (Val × Memory) :=
  let pure (v : Do Val) : Do (Val × Memory) := v.map (·, m)
  match p, xs with
  | .add, [.text a, .text b] => .ok (.text (a ++ b), m)     -- two texts are joined
  | .add, [a, b] => pure (nums (fun a b => fit (a + b)) (fun x y => .ok (flo (x + y))) a b)
  | .sub, [a, b] => pure (nums (fun a b => fit (a - b)) (fun x y => .ok (flo (x - y))) a b)
  | .mul, [a, b] => pure (nums (fun a b => fit (a * b)) (fun x y => .ok (flo (x * y))) a b)
  | .truediv, [a, b] => pure (floats (fun x y => if y == 0 then error else .ok (flo (x / y))) a b)
  | .floordiv, [a, b] => pure (ints (fun a b => if b = 0 then error else fit (a.fdiv b)) a b)
  | .mod, [a, b] => pure (ints (fun a b => if b = 0 then error else fit (a.fmod b)) a b)
  | .lt, [a, b] => pure (nums (fun a b => .ok (.bool (a < b))) (fun x y => .ok (.bool (x < y))) a b)
  | .le, [a, b] => pure (nums (fun a b => .ok (.bool (a ≤ b))) (fun x y => .ok (.bool (x ≤ y))) a b)
  | .neg, [.float a] => .ok (flo (-(Float.ofBits a)), m)
  | .neg, [.int a] => pure (fit (-a))
  | .neg, [_] => notYet
  | .eq, [a, b] => pure (equal a b)
  | .len, [.text s] => pure (.ok (.int s.size))
  | .len, [a] => do .ok (.int (← items m a).size, m)
  | .get, [.text s, i] => do
      let i ← place s.size i
      .ok (.text #[s[i]?.getD ' '], m)
  | .get, [a, i] => do
      let xs ← items m a
      .ok (xs[← place xs.size i]?.getD .none, m)
  | .slice, [.text s, .int i, .int j] => if 0 ≤ i ∧ i ≤ j ∧ j ≤ s.size then .ok (.text (s.extract i.toNat j.toNat), m) else notYet
  | .slice, [_, _, _] => notYet
  | .ord, [.text s] => if s.size = 1 then .ok (.int (s[0]?.getD ' ').toNat, m) else notYet
  | .ord, [_] => notYet
  | .chr, [.int n] =>                                       -- half of a surrogate pair is not a character
      if n < 0 ∨ 0x10FFFF < n then error else if 0xD800 ≤ n ∧ n ≤ 0xDFFF then notYet else .ok (.text #[Char.ofNat n.toNat], m)
  | .chr, [_] => notYet
  | .new, xs => .ok (.list m.size, m.push xs.toArray)
  | .append, [.list l, v] => if l < m.size then .ok (.none, m.modify l (·.push v)) else error
  | .append, [_, _] => notYet
  | .set, [.list l, i, v] => do
      let i ← place (m[l]?.getD #[]).size i
      .ok (.none, m.modify l (·.modify i fun _ => v))
  | .set, [_, _, _] => notYet
  | .code, [args, registers, rows] => do
      let rows ← (← items m rows).toList.mapM (items m)
      .ok (.code (← make args registers (rows.map Array.toList)), m)
  | .fail, xs => if xs.all Val.immutable then error else notYet
  | _, _ => error                                   -- the wrong number of arguments

/-! ## Running -/

/-- One call. `into` is the caller's register for its result. -/
structure Frame where
  code : Code
  at_ : Nat
  registers : Array (Option Val)
  into : Nat

structure State where
  frames : List Frame
  memory : Memory
  /-- What has been sent, and to which endpoint, in order. -/
  sent : List (Nat × Val)

def read (rs : Array (Option Val)) (r : Nat) : Do Val :=
  match rs[r]? with | some (some v) => .ok v | _ => error       -- an empty register [9]

def enter (c : Code) (xs : List Val) (into : Nat) : Do Frame :=
  if xs.length = c.args then
    .ok ⟨c, 0, (xs.map some).toArray ++ Array.replicate (c.registers - c.args) none, into⟩
  else error

def put (rs : Array (Option Val)) (r : Nat) (v : Val) : Array (Option Val) := rs.modify r fun _ => some v

/-- One instruction: the next state, or the final value. -/
def step (s : State) : Do (State ⊕ Val) :=
  match s with
  | ⟨[], _, _⟩ => error
  | ⟨⟨c, i, rs, into⟩ :: rest, m, out⟩ =>
    let go (i : Nat) (rs : Array (Option Val)) (m : Memory) : Do (State ⊕ Val) := .ok (.inl ⟨⟨c, i, rs, into⟩ :: rest, m, out⟩)
    match c.rows[i]? with
    | none => error
    | some (.const r v) => go (i + 1) (put rs r v) m
    | some (.copy r a) => do let v ← read rs a; go (i + 1) (put rs r v) m
    | some (.self r) => go (i + 1) (put rs r (.code c)) m
    | some (.prim r p xs) => do
        let (v, m) ← apply p (← xs.mapM (read rs)) m
        go (i + 1) (put rs r v) m
    | some (.call r f xs) => do
        let f ← read rs f
        let xs ← xs.mapM (read rs)
        match f with
        | .code f => .ok (.inl ⟨(← enter f xs r) :: ⟨c, i + 1, rs, into⟩ :: rest, m, out⟩)
        | .endpoint n =>
          match xs with
          | [v] => if v.sendable then .ok (.inl ⟨⟨c, i + 1, put rs r .none, into⟩ :: rest, m, out ++ [(n, v)]⟩) else notYet
          | _ => notYet
        | _ => notYet
    | some (.jump t) => go t rs m
    | some (.branch r yes no) => do
        match ← read rs r with
        | .bool b => go (if b then yes else no) rs m
        | _ => notYet
    | some (.ret r) => do
        let v ← read rs r
        match rest with
        | [] => if v.immutable then .ok (.inr v) else notYet
        | f :: rest => .ok (.inl ⟨⟨f.code, f.at_, put f.registers into v, f.into⟩ :: rest, m, out⟩)

/-- How a run ends [2]. -/
inductive End where
  | value (v : Val)
  | stop (s : Stop)
  | outOfFuel

/-- How the run ends from here, and everything sent by then. -/
def steps : Nat → State → End × List (Nat × Val)
  | 0, s => (.outOfFuel, s.sent)
  | fuel + 1, s =>
    match step s with
    | .ok (.inl s) => steps fuel s
    | .ok (.inr v) => (.value v, s.sent)
    | .error e => (.stop e, s.sent)

/-- What a Code does, given this much fuel: how it ends, and what it has sent.
One instruction costs one here; what it costs is not promised [22]. -/
def run (fuel : Nat) (c : Code) (args : List Val) : End × List (Nat × Val) :=
  if !args.all Val.givable then (.stop .notYet, [])
  else match enter c args 0 with
    | .ok f => steps fuel ⟨[f], #[], []⟩
    | .error e => (.stop e, [])

/-! ## The promise [1] -/

abbrev Runtime := Nat → Code → List Val → End × List (Nat × Val)

/-- With enough fuel, a Code gives this value and has then sent these messages, in this order. -/
def Gives (runtime : Runtime) (c : Code) (args : List Val) (v : Val) (sent : List (Nat × Val)) : Prop :=
  ∃ fuel, runtime fuel c args = (.value v, sent)

/-- **What ran still runs.** -/
def Keeps (later : Runtime) : Prop :=
  ∀ c args v sent, Gives run c args v sent → Gives later c args v sent

theorem run_keeps : Keeps run := fun _ _ _ _ h => h

/-! ## Enough fuel is enough -/

theorem steps_more {n s e} (h : steps n s = e) (he : e.1 ≠ .outOfFuel) (k : Nat) : steps (n + k) s = e := by
  induction n generalizing s with
  | zero => subst h; exact absurd rfl he
  | succ n ih =>
    rw [Nat.succ_add]
    unfold steps at h ⊢
    split at h
    · exact ih h
    · exact h
    · exact h

/-- A run that has ended ends the same way, having sent the same, with any more fuel. -/
theorem run_more {n c args e} (h : run n c args = e) (he : e.1 ≠ .outOfFuel) (k : Nat) : run (n + k) c args = e := by
  unfold run at h ⊢
  by_cases ha : (!args.all Val.givable) = true
  · simpa only [ha, ite_true] using h
  · simp only [ha] at h ⊢
    cases hf : enter c args 0 with
    | error x => simpa only [hf] using h
    | ok f => simp only [hf] at h ⊢; exact steps_more h he k

/-- So a Code gives at most one value, and sends one list of messages on the way. -/
theorem gives_one {c args v w a b} (hv : Gives run c args v a) (hw : Gives run c args w b) : v = w ∧ a = b := by
  obtain ⟨n, hn⟩ := hv
  obtain ⟨m, hm⟩ := hw
  have x := run_more hn (by simp) m
  have y := run_more hm (by simp) n
  rw [Nat.add_comm, x] at y
  simpa using y

theorem step_sent {s t} (h : step s = .ok (.inl t)) : s.sent <+: t.sent := by
  unfold step at h
  repeat' split at h
  all_goals simp only [bind, Except.bind, error, notYet] at h
  all_goals repeat' split at h
  all_goals first
    | (cases h; done)
    | (cases h; simp)

theorem steps_sent (n : Nat) (s : State) : s.sent <+: (steps n s).2 := by
  induction n generalizing s with
  | zero => simp [steps]
  | succ n ih =>
    unfold steps
    split
    · rename_i t ht; exact (step_sent ht).trans (ih t)
    · simp
    · simp

/-- What has been sent stays sent: with more fuel a run only adds to it. This holds also for a run that never ends. -/
theorem steps_prefix (n k : Nat) (s : State) : (steps n s).2 <+: (steps (n + k) s).2 := by
  induction n generalizing s with
  | zero => exact steps_sent _ s
  | succ n ih =>
    rw [Nat.succ_add]
    unfold steps
    split
    · exact ih _
    · simp
    · simp

theorem step_immutable {s v} (h : step s = .ok (.inr v)) : v.immutable = true := by
  unfold step at h
  repeat' split at h
  all_goals simp only [bind, Except.bind, error, notYet] at h
  all_goals repeat' split at h
  all_goals simp_all

/-- A value that comes out is never a list or an endpoint [8]. -/
theorem run_immutable {n c args v} (h : (run n c args).1 = .value v) : v.immutable = true := by
  have key : ∀ n s, (steps n s).1 = .value v → v.immutable = true := by
    intro n
    induction n with
    | zero => intro s h; simp [steps] at h
    | succ n ih =>
      intro s h
      unfold steps at h
      split at h
      · exact ih _ h
      · rename_i w hw; cases h; exact step_immutable hw
      · cases h
  unfold run at h
  split at h
  · cases h
  · split at h
    · exact key _ _ h
    · cases h

end Seed
