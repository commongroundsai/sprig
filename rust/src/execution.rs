//! Execution: registers, calls, the eight instructions, and what each costs. After `execution.sprig`.
//!
//! Every instruction is paid for before it is done. First the price of its row, which the row alone settles. Then,
//! once its operands are read, whatever more it will copy or keep. If either cannot be paid the run ends there, and
//! the instruction has not happened.
use crate::bytecode::{new_code, Code, Row};
use crate::values::{apply, constant, extra, plain, Config, End, Frame, Machine, Prim, Value};
use std::rc::Rc;

/// Take them and go on, or end the run.
fn charge(m: &mut Machine, fuel: i128, space: i128) -> bool {
    if m.fuel < fuel {
        m.stop(End::OutOfFuel, "");
        m.why.clear();
        return false;
    }
    if m.space < space {
        m.stop(End::OutOfSpace, "");
        m.why.clear();
        return false;
    }
    m.fuel -= fuel;
    m.space -= space;
    true
}

fn get(m: &mut Machine, r: u64) -> Value {
    let found = m.frames.last().map(|f| f.registers[r as usize].clone()).unwrap_or(Value::Empty);
    match found {
        Value::Empty => m.stop(End::Error, "an empty register"),
        v => v,
    }
}

/// The values in the registers that a row names.
fn operands(m: &mut Machine, registers: &[u64]) -> Vec<Value> {
    let mut found = Vec::with_capacity(registers.len());
    for &r in registers {
        if !m.running() {
            break;
        }
        found.push(get(m, r));
    }
    found
}

/// Begin a call. Its registers are paid for, and given back when it returns.
fn enter(m: &mut Machine, code: Rc<Code>, mut values: Vec<Value>, into: usize) -> bool {
    let c = m.config;
    if values.len() as u64 != code.args {
        m.stop(End::Error, "wrong number of arguments");
        return false;
    }
    if !charge(m, c.register * code.registers as i128, c.frame + c.item * code.registers as i128) {
        return false;
    }
    values.resize(code.registers as usize, Value::Empty);
    m.frames.push(Frame { code, at: 0, registers: values, into });
    true
}

/// One plain value, out by an endpoint.
fn send(m: &mut Machine, way: usize, x: &[Value]) -> Value {
    if x.len() != 1 || !plain(&x[0]) {
        return m.stop(End::NotYet, "a message that is not one plain value");
    }
    let more = match &x[0] {
        Value::Text(t) => t.len() as i128 / m.config.text,
        _ => 0,
    };
    if charge(m, more, 0) {
        (m.out)(way, &x[0]);
    }
    Value::None
}

fn put(m: &mut Machine, r: u64, value: Value) {
    if let Some(frame) = m.frames.last_mut() {
        frame.registers[r as usize] = value;
    }
}

/// One instruction.
pub fn step(m: &mut Machine) {
    let c = m.config;
    let Some(frame) = m.frames.last_mut() else { return };
    let code = frame.code.clone();
    let row = &code.rows[frame.at];
    frame.at += 1;
    match row {
        Row::Do(to, p, rest) => {
            if !charge(m, c.register * (1 + rest.len() as i128), 0) {
                return;
            }
            let x = operands(m, rest);
            if !m.running() {
                return;
            }
            if p.arity().is_some_and(|want| want != x.len()) {
                m.stop(End::Error, "wrong number of arguments");
                return;
            }
            let more = extra(m, *p, &x);
            if !charge(m, more.0, more.1) {
                return;
            }
            let value = if *p == Prim::CodeNew { new_code(m, &x) } else { apply(m, *p, &x) };
            if m.running() {
                put(m, *to, value);
            }
        }
        Row::Call(to, f, rest) => {
            if !charge(m, c.register * (2 + rest.len() as i128), 0) {
                return;
            }
            let f = get(m, *f);
            let x = operands(m, rest);
            if !m.running() {
                return;
            }
            match f {
                Value::Endpoint(way) => {
                    let value = send(m, way, &x);
                    if m.running() {
                        put(m, *to, value);
                    }
                }
                Value::Code(called) => {
                    enter(m, called, x, *to as usize);
                }
                _ => {
                    m.stop(End::NotYet, "calling this");
                }
            }
        }
        _ => {
            if !charge(m, c.instruction, 0) {
                return;
            }
            match row {
                Row::Const(to, value) => put(m, *to, value.clone()),
                Row::Copy(to, from) => {
                    let value = get(m, *from);
                    if m.running() {
                        put(m, *to, value);
                    }
                }
                Row::SelfCode(to) => put(m, *to, Value::Code(code.clone())),
                Row::Jump(line) => {
                    if let Some(frame) = m.frames.last_mut() {
                        frame.at = *line;
                    }
                }
                Row::Branch(r, yes, no) => match get(m, *r) {
                    _ if !m.running() => {}
                    Value::Bool(test) => {
                        if let Some(frame) = m.frames.last_mut() {
                            frame.at = if test { *yes } else { *no };
                        }
                    }
                    _ => {
                        m.stop(End::NotYet, "a condition that is not True or False");
                    }
                },
                Row::Return(r) => {
                    let value = get(m, *r);
                    if !m.running() {
                        return;
                    }
                    let Some(done) = m.frames.pop() else { return };
                    m.space += c.frame + c.item * code.registers as i128;
                    if m.frames.is_empty() {
                        if constant(&value) {
                            m.ended = Some(End::Value);
                            m.value = value;
                        } else {
                            m.stop(End::NotYet, "a result that can change");
                        }
                    } else {
                        put(m, done.into as u64, value);
                    }
                }
                _ => {}
            }
        }
    }
}

/// Run a Code object on its arguments, until the run has ended.
pub fn run<'a>(code: Rc<Code>, arguments: Vec<Value>, config: Config, fuel: i128, space: i128, out: &'a mut dyn FnMut(usize, &Value)) -> Machine<'a> {
    let mut m = Machine::new(fuel, space, config, out);
    for argument in &arguments {
        if !constant(argument) && !matches!(argument, Value::Endpoint(_)) {
            m.stop(End::NotYet, "an argument that can change");
        }
    }
    if m.running() {
        enter(&mut m, code, arguments, 0);
    }
    while m.running() {
        step(&mut m);
    }
    m
}
