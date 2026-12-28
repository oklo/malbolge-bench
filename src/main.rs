use malbolge_bench::{Profile, Program};
use std::fmt::Write;

fn parse(s: &str) -> Option<Vec<u8>> {
    if s == "-" {
        return Some(Vec::new());
    }
    if !s.is_ascii() || s.len() % 2 != 0 {
        return None;
    }
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).ok())
        .collect()
}
fn main() {
    let mut args = std::env::args().skip(1).peekable();
    let trace = args.peek().is_some_and(|s| s == "--trace");
    if trace {
        args.next();
    }
    let rewrite = !args.peek().is_some_and(|s| s == "--no-rewrite");
    if !rewrite {
        args.next();
    }
    let profile = if args.peek().is_some_and(|s| s == "--board") {
        args.next();
        let Some(value) = args.next().and_then(|x| Profile::parse(&x)) else {
            eprintln!("unknown board profile");
            std::process::exit(2)
        };
        if trace || !rewrite {
            eprintln!("board profiles require normal execution");
            std::process::exit(2)
        }
        value
    } else {
        Profile::Exam
    };
    let Some(source) = args.next().and_then(|s| parse(&s)) else {
        eprintln!("usage: malbolge-bench [--trace] [--no-rewrite] [--board 34|35|37|41|xor] SOURCE_HEX [INPUT_HEX ...] (- for empty)");
        std::process::exit(2);
    };
    let p = Program::load_for(&source, profile);
    let mut inputs: Vec<_> = args.collect();
    if inputs.is_empty() {
        inputs.push("-".into());
    }
    for input in inputs {
        let Some(data) = parse(&input) else {
            eprintln!("invalid input hex");
            std::process::exit(2);
        };
        let r = match &p {
            Ok(program) => program.execute(&data, rewrite, trace),
            Err(status) => malbolge_bench::Run {
                status,
                ..Default::default()
            },
        };
        let mut out = String::new();
        for b in r.output {
            write!(out, "{b:02x}").unwrap();
        }
        println!(
            r#"{{"status":"{}","steps":{},"changed":{},"output":"{}","trace":{:?}}}"#,
            r.status, r.steps, r.changed, out, r.trace
        );
    }
}
