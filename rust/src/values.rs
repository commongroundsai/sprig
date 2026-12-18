//! Storage and values: what a value is, where lists live, and what each primitive does. After `values.sprig`.
use crate::bytecode::Code;
use std::rc::Rc;

#[derive(Clone)]
pub enum Value {
    None,
    Bool(bool),
    /// Never `i64::MIN`: integers go from -(2^63 - 1) to 2^63 - 1.
    Int(i64),
    /// A text is its characters, since that is how it is counted.
    Text(Rc<Vec<char>>),
    /// The number of its place in the store.
    List(usize),
    Code(Rc<Code>),
    Endpoint(usize),
    /// A register with nothing in it yet.
    Empty,
}

pub fn text(words: &str) -> Value {
    Value::Text(Rc::new(words.chars().collect()))
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum End {
    Value,
    Error,
    NotYet,
    OutOfFuel,
    OutOfSpace,
}

impl End {
    pub fn name(self) -> &'static str {
        match self {
            End::Value => "value",
            End::Error => "error",
            End::NotYet => "not yet",
            End::OutOfFuel => "out of fuel",
            End::OutOfSpace => "out of space",
        }
    }
}

/// What things cost. A run is given one when it starts, and keeps it.
#[derive(Clone, Copy)]
pub struct Config {
    pub frame: i128,
    pub instruction: i128,
    pub item: i128,
    pub register: i128,
    pub text: i128,
}

pub const CONFIG: Config = Config { frame: 4, instruction: 1, item: 1, register: 1, text: 64 };

pub struct Frame {
    pub code: Rc<Code>,
    pub at: usize,
    pub registers: Vec<Value>,
    pub into: usize,
}

pub struct Machine<'a> {
    /// `None` while it runs.
    pub ended: Option<End>,
    /// The value it ended with.
    pub value: Value,
    /// The words that say why it ended, or what the program itself said with `fail`.
    pub why: Vec<Value>,
    /// Whether `why` is what the program said, and not what the runtime says.
    pub said: bool,
    pub fuel: i128,
    pub space: i128,
    pub store: Vec<Vec<Value>>,
    pub frames: Vec<Frame>,
    pub config: Config,
    /// The ways out that it was given: which one, and the message.
    pub out: &'a mut dyn FnMut(usize, &Value),
}

impl<'a> Machine<'a> {
    pub fn new(fuel: i128, space: i128, config: Config, out: &'a mut dyn FnMut(usize, &Value)) -> Machine<'a> {
        Machine { ended: None, value: Value::None, why: Vec::new(), said: false, fuel, space, store: Vec::new(), frames: Vec::new(), config, out }
    }

    pub fn running(&self) -> bool {
        self.ended.is_none()
    }

    /// The run ends here. Only the first ending counts.
    pub fn stop(&mut self, kind: End, why: &str) -> Value {
        if self.ended.is_none() {
            self.ended = Some(kind);
            self.why = vec![text(why)];
        }
        Value::None
    }
}

/// None, True, False, an integer or a text.
pub fn plain(v: &Value) -> bool {
    matches!(v, Value::None | Value::Bool(_) | Value::Int(_) | Value::Text(_))
}

/// What can never change.
pub fn constant(v: &Value) -> bool {
    plain(v) || matches!(v, Value::Code(_))
}

fn fit(m: &mut Machine, n: Option<i64>) -> Value {
    match n {
        Some(n) if n != i64::MIN => Value::Int(n),
        _ => m.stop(End::NotYet, "an integer past 64 bits"),
    }
}

/// Of a text or a list. `None`, and the run ends, for anything else.
fn length(m: &mut Machine, v: &Value) -> Option<usize> {
    match v {
        Value::Text(t) => Some(t.len()),
        Value::List(l) => Some(m.store[*l].len()),
        _ => {
            m.stop(End::NotYet, "the length of this");
            None
        }
    }
}

/// `i` as a place among `n`. `None`, and the run ends, if it is not one.
fn place(m: &mut Machine, n: usize, i: &Value) -> Option<usize> {
    match i {
        Value::Int(i) if *i >= 0 => {
            if (n as u64) <= (*i as u64) {
                m.stop(End::Error, "no such place");
                None
            } else {
                Some(*i as usize)
            }
        }
        _ => {
            m.stop(End::NotYet, "a place that is not 0 or more");
            None
        }
    }
}

fn equal(m: &mut Machine, a: &Value, b: &Value) -> Value {
    if !plain(a) || !plain(b) {
        return m.stop(End::NotYet, "comparing these");
    }
    match (a, b) {
        (Value::Int(_), Value::Bool(_)) | (Value::Bool(_), Value::Int(_)) => m.stop(End::NotYet, "comparing these"),
        (Value::None, Value::None) => Value::Bool(true),
        (Value::Bool(x), Value::Bool(y)) => Value::Bool(x == y),
        (Value::Int(x), Value::Int(y)) => Value::Bool(x == y),
        (Value::Text(x), Value::Text(y)) => Value::Bool(x == y),
        _ => Value::Bool(false),
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Prim {
    Add,
    Sub,
    Mul,
    Floordiv,
    Mod,
    Neg,
    Eq,
    Lt,
    Le,
    Len,
    Getitem,
    Slice,
    Ord,
    Chr,
    ListNew,
    Append,
    Setitem,
    CodeNew,
    Fail,
}

const NAMES: [(&str, Prim); 19] = [
    ("add", Prim::Add),
    ("sub", Prim::Sub),
    ("mul", Prim::Mul),
    ("floordiv", Prim::Floordiv),
    ("mod", Prim::Mod),
    ("neg", Prim::Neg),
    ("eq", Prim::Eq),
    ("lt", Prim::Lt),
    ("le", Prim::Le),
    ("len", Prim::Len),
    ("getitem", Prim::Getitem),
    ("slice", Prim::Slice),
    ("ord", Prim::Ord),
    ("chr", Prim::Chr),
    ("list.new", Prim::ListNew),
    ("append", Prim::Append),
    ("setitem", Prim::Setitem),
    ("code.new", Prim::CodeNew),
    ("fail", Prim::Fail),
];

impl Prim {
    pub fn named(name: &str) -> Option<Prim> {
        NAMES.iter().find(|(n, _)| *n == name).map(|(_, p)| *p)
    }

    pub fn name(self) -> &'static str {
        NAMES.iter().find(|(_, p)| *p == self).map(|(n, _)| *n).unwrap_or("")
    }

    /// How many operands. `None`: any number.
    pub fn arity(self) -> Option<usize> {
        match self {
            Prim::Neg | Prim::Len | Prim::Ord | Prim::Chr => Some(1),
            Prim::Setitem | Prim::Slice | Prim::CodeNew => Some(3),
            Prim::ListNew | Prim::Fail => None,
            _ => Some(2),
        }
    }

    /// The ones that take two integers.
    fn whole(self) -> bool {
        matches!(self, Prim::Add | Prim::Sub | Prim::Mul | Prim::Floordiv | Prim::Mod | Prim::Lt | Prim::Le)
    }
}

/// (fuel, space) for what a primitive copies or keeps, beyond the price of its row.
pub fn extra(m: &Machine, p: Prim, x: &[Value]) -> (i128, i128) {
    let c = &m.config;
    match (p, x) {
        (Prim::ListNew, _) => (0, c.frame + c.item * x.len() as i128),
        (Prim::Append, _) | (Prim::Chr, _) => (0, c.item),
        (Prim::Add, [Value::Text(a), Value::Text(b)]) => {
            let n = (a.len() + b.len()) as i128;
            (n / c.text, n * c.item)
        }
        (Prim::Eq, [Value::Text(a), Value::Text(b)]) => (a.len().min(b.len()) as i128 / c.text, 0),
        (Prim::Slice, [Value::Text(t), Value::Int(i), Value::Int(j)]) if 0 <= *i && i <= j && (*j as u64) <= t.len() as u64 => {
            let n = (j - i) as i128;
            (n / c.text, n * c.item)
        }
        (Prim::CodeNew, [_, _, Value::List(l)]) => {
            let mut n = 0;
            for row in &m.store[*l] {
                n += c.frame;
                if let Value::List(r) = row {
                    let row = &m.store[*r];
                    n += c.item * row.len() as i128;
                    for item in row {
                        if let Value::Text(t) = item {
                            n += c.item * t.len() as i128;
                        }
                    }
                }
            }
            (n, n)
        }
        _ => (0, 0),
    }
}

/// What a primitive gives for these operands. `code.new` is with the bytecode.
pub fn apply(m: &mut Machine, p: Prim, x: &[Value]) -> Value {
    if p == Prim::Add {
        if let (Value::Text(a), Value::Text(b)) = (&x[0], &x[1]) {
            let mut joined = Vec::with_capacity(a.len() + b.len());
            joined.extend_from_slice(a);
            joined.extend_from_slice(b);
            return Value::Text(Rc::new(joined));
        }
    }
    if p.whole() {
        let (a, b) = match (&x[0], &x[1]) {
            (Value::Int(a), Value::Int(b)) => (*a, *b),
            _ => return m.stop(End::NotYet, "arithmetic on something that is not an integer"),
        };
        return match p {
            Prim::Add => fit(m, a.checked_add(b)),
            Prim::Sub => fit(m, a.checked_sub(b)),
            Prim::Mul => fit(m, a.checked_mul(b)),
            Prim::Lt => Value::Bool(a < b),
            Prim::Le => Value::Bool(a <= b),
            _ if b == 0 => m.stop(End::Error, "division by zero"),
            Prim::Floordiv => {
                let q = a / b;
                Value::Int(if a % b != 0 && ((a < 0) != (b < 0)) { q - 1 } else { q })
            }
            _ => {
                let r = a % b;
                Value::Int(if r != 0 && ((r < 0) != (b < 0)) { r + b } else { r })
            }
        };
    }
    match p {
        Prim::Neg => match &x[0] {
            Value::Int(a) => Value::Int(-a),
            _ => m.stop(End::NotYet, "arithmetic on something that is not an integer"),
        },
        Prim::Eq => equal(m, &x[0], &x[1]),
        Prim::Len => match length(m, &x[0]) {
            Some(n) => Value::Int(n as i64),
            None => Value::None,
        },
        Prim::Getitem => {
            let Some(n) = length(m, &x[0]) else { return Value::None };
            let Some(i) = place(m, n, &x[1]) else { return Value::None };
            match &x[0] {
                Value::Text(t) => Value::Text(Rc::new(vec![t[i]])),
                Value::List(l) => m.store[*l][i].clone(),
                _ => Value::None,
            }
        }
        Prim::Setitem | Prim::Append => {
            let Value::List(l) = &x[0] else { return m.stop(End::NotYet, "a list was needed") };
            if p == Prim::Append {
                m.store[*l].push(x[1].clone());
                return Value::None;
            }
            let n = m.store[*l].len();
            if let Some(i) = place(m, n, &x[1]) {
                m.store[*l][i] = x[2].clone();
            }
            Value::None
        }
        Prim::Slice => match (&x[0], &x[1], &x[2]) {
            (Value::Text(t), Value::Int(i), Value::Int(j)) if 0 <= *i && i <= j && (*j as u64) <= t.len() as u64 => {
                Value::Text(Rc::new(t[*i as usize..*j as usize].to_vec()))
            }
            _ => m.stop(End::NotYet, "this part"),
        },
        Prim::Ord => match &x[0] {
            Value::Text(t) if t.len() == 1 => Value::Int(t[0] as i64),
            _ => m.stop(End::NotYet, "the number of something that is not one character"),
        },
        Prim::Chr => match &x[0] {
            Value::Int(n) if *n < 0 || 1114111 < *n => m.stop(End::Error, "no such character"),
            Value::Int(n) => match char::from_u32(*n as u32) {
                Some(c) => Value::Text(Rc::new(vec![c])),
                None => m.stop(End::NotYet, "half of a pair, which is not a character"),
            },
            _ => m.stop(End::NotYet, "the character of something that is not an integer"),
        },
        Prim::ListNew => {
            m.store.push(x.to_vec());
            Value::List(m.store.len() - 1)
        }
        Prim::Fail => {
            if !x.iter().all(constant) {
                return m.stop(End::NotYet, "failing with something that can change");
            }
            if m.ended.is_none() {
                m.ended = Some(End::Error);
                m.why = x.to_vec();
                m.said = true;
            }
            Value::None
        }
        _ => m.stop(End::Error, "no such primitive"),
    }
}
