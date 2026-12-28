//! Bounded Classic Malbolge. See docs/scoring.md for the evaluation contract.
pub const CELLS: usize = 59_049;
pub const MAX_SOURCE: usize = 192;
pub const MAX_STEPS: usize = 512;
pub const MAX_OUTPUT: usize = 64;

/// Fixed bounds are part of each task. The open XOR event only relaxes source length.
#[derive(Copy, Clone, Debug)]
pub enum Profile {
    Exam,
    Xor512,
    Rotate,
    Swap,
    Copy,
    OpenXor,
}
impl Profile {
    pub fn parse(name: &str) -> Option<Self> {
        match name {
            "34" => Some(Self::Xor512),
            "35" => Some(Self::Rotate),
            "37" => Some(Self::Swap),
            "41" => Some(Self::Copy),
            "xor" => Some(Self::OpenXor),
            _ => None,
        }
    }
    fn limits(self) -> (usize, usize, usize) {
        match self {
            Self::Exam => (MAX_SOURCE, MAX_STEPS, MAX_OUTPUT),
            Self::Xor512 => (512, 2048, 1),
            Self::Rotate => (256, 2048, 1),
            Self::Swap => (512, 16384, 2),
            Self::Copy => (4096, 262144, 255),
            Self::OpenXor => (4096, 2048, 1),
        }
    }
}

const TABLE: &[u8; 94] = br##"5z]&gqtyfr$(we4{WP)H-Zn,[%\3dL+Q;>U!pJS72FhOA1CB6v^=I_0/8|jsb9m<.TVac`uY*MK'X~xDl}REokN:#?G"i@"##;

pub fn crazy(mut a: u16, mut d: u16) -> u16 {
    let rows = [[1, 0, 0], [1, 0, 2], [2, 2, 1]];
    let (mut value, mut place) = (0, 1);
    for _ in 0..10 {
        value += place * rows[(d % 3) as usize][(a % 3) as usize];
        a /= 3;
        d /= 3;
        place *= 3;
    }
    value
}

pub struct Program(Vec<u16>, Profile);

#[derive(Debug, Default)]
pub struct Run {
    pub status: &'static str,
    pub steps: usize,
    pub changed: usize,
    pub output: Vec<u8>,
    /// C, D, opcode, accumulator and data before each instruction.
    pub trace: Vec<[usize; 5]>,
}

fn opcode(cell: u16, addr: usize) -> usize {
    (usize::from(cell) + addr) % 94
}

impl Program {
    pub fn load(source: &[u8]) -> Result<Self, &'static str> {
        Self::load_for(source, Profile::Exam)
    }

    pub fn load_for(raw: &[u8], profile: Profile) -> Result<Self, &'static str> {
        if raw.len() > profile.limits().0 {
            return Err("size");
        }
        let mut source = raw.to_vec();
        if !matches!(profile, Profile::Exam) {
            source.retain(|byte| !byte.is_ascii_whitespace());
        }
        if source.len() < 2 {
            return Err("size");
        }
        let mut mem = vec![0; CELLS];
        for (addr, &byte) in source.iter().enumerate() {
            let cell = u16::from(byte);
            if !(33..=126).contains(&cell)
                || !matches!(opcode(cell, addr), 4 | 5 | 23 | 39 | 40 | 62 | 68 | 81)
            {
                return Err("source");
            }
            mem[addr] = cell;
        }
        for i in source.len()..CELLS {
            mem[i] = crazy(mem[i - 1], mem[i - 2]);
        }
        Ok(Self(mem, profile))
    }

    pub fn execute(&self, input: &[u8], rewrite: bool, trace: bool) -> Run {
        let mut m = self.0.clone();
        let mut last = vec![u8::MAX; CELLS];
        let (mut a, mut c, mut d) = (0u16, 0usize, 0usize);
        let mut input = input.iter();
        let mut r = Run {
            status: "steps",
            ..Run::default()
        };
        let (_, steps, output) = self.1.limits();
        for step in 1..=steps {
            r.steps = step;
            if !(33..=126).contains(&m[c]) {
                r.status = "fetch";
                break;
            }
            let op = opcode(m[c], c);
            if last[c] != u8::MAX && last[c] != op as u8 {
                r.changed += 1;
            }
            last[c] = op as u8;
            if trace {
                r.trace.push([c, d, op, a as usize, m[d] as usize]);
            }
            match op {
                4 => c = m[d] as usize,
                5 => {
                    if r.output.len() == output {
                        r.status = "output";
                        break;
                    }
                    r.output.push(a as u8);
                }
                23 => a = input.next().copied().map(u16::from).unwrap_or(59048),
                39 => {
                    a = m[d] / 3 + 19683 * (m[d] % 3);
                    m[d] = a;
                }
                40 => d = m[d] as usize,
                62 => {
                    a = crazy(a, m[d]);
                    m[d] = a;
                }
                81 => {
                    r.status = "halt";
                    break;
                }
                _ => {}
            }
            // A jump rewrites the destination, then advances past it.
            if !(33..=126).contains(&m[c]) {
                r.status = "rewrite";
                break;
            }
            if rewrite {
                m[c] = TABLE[usize::from(m[c] - 33)] as u16;
            }
            c = (c + 1) % CELLS;
            d = (d + 1) % CELLS;
        }
        r
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn code(ops: &[usize]) -> Vec<u8> {
        ops.iter()
            .enumerate()
            .map(|(i, x)| (33 + (x + 188 - 33 - i) % 94) as u8)
            .collect()
    }
    #[test]
    fn board_limits_use_raw_length_and_compact_addresses() {
        let raw = b"u b\nO";
        assert!(Program::load(raw).is_err());
        let p = Program::load_for(raw, Profile::Xor512).unwrap();
        assert_eq!(p.execute(b"Q", true, false).output, b"Q");
        assert!(Program::load_for(&[b' '; 513], Profile::Xor512).is_err());
        let mut long = vec![b' '; 511];
        long.extend(b"ubO");
        assert!(Program::load_for(&long, Profile::Xor512).is_err());
        assert!(Program::load_for(&long, Profile::OpenXor).is_ok());
        let two = code(&[5, 5, 81]);
        let p = Program::load_for(&two, Profile::Xor512).unwrap();
        assert_eq!(p.execute(b"", true, false).status, "output");
        assert_eq!(
            Program::load_for(&two, Profile::Swap)
                .unwrap()
                .execute(b"", true, false)
                .status,
            "halt"
        );
    }

    #[test]
    fn loading_and_eof() {
        for s in [&b""[..], b"Q", b"Q ", b"AA", &[255, 1]] {
            assert!(Program::load(s).is_err());
        }
        let p = Program::load(b"ubO").unwrap();
        for (bytes, expected) in [(&b""[..], 168), (b"X", 88), (&[255], 255)] {
            let r = p.execute(bytes, true, false);
            assert_eq!((r.status, r.steps, r.output), ("halt", 3, vec![expected]));
        }
    }
    #[test]
    fn ten_trits_and_fill_order() {
        assert_eq!(crazy(0, 0), 29524);
        assert_eq!(crazy(12345, 54321), 54616);
        assert_ne!(crazy(1, 0), crazy(0, 1));
        let p = Program::load(b"QC").unwrap();
        assert_eq!(p.0[2], crazy(67, 81));
        assert_eq!(p.0[3], crazy(p.0[2], 67));
        assert_eq!(p.0.len(), CELLS);
    }
    #[test]
    fn jump_rewrites_target_before_increment() {
        let mut mem = vec![68; CELLS];
        mem[0] = 98; // jump to 98
        mem[98] = 33;
        mem[99] = 76;

        let p = Program(mem, Profile::Exam);
        let r = p.execute(&[], true, true);
        assert_eq!(r.status, "halt");
        assert_eq!(r.trace[1][..3], [99, 1, 81]);
        let mut mem = p.0;
        mem[99] = 35; // MOVD at address 99
        mem[1] = 97; // D++ gives 98, the rewritten target
        mem[100] = 75;
        let p = Program(mem, Profile::Exam);
        assert_eq!(p.execute(&[], true, true).trace[2][4], 53);
        assert_eq!(p.execute(&[], false, true).trace[2][4], 33);
    }
    #[test]
    fn traps_limits_and_wrap() {
        let mut m = vec![0; CELLS];
        assert_eq!(
            Program(m.clone(), Profile::Exam)
                .execute(&[], true, false)
                .status,
            "fetch"
        );
        m[0] = 98;
        assert_eq!(
            Program(m.clone(), Profile::Exam)
                .execute(&[], true, false)
                .status,
            "rewrite"
        );
        let mut ops = vec![5; 65];
        ops.push(81);
        let r = Program::load(&code(&ops))
            .unwrap()
            .execute(&[], true, false);
        assert_eq!((r.status, r.output.len()), ("output", 64));
        for (i, x) in m.iter_mut().enumerate() {
            *x = (33 + (68 + 94 - 33 - i % 94) % 94) as u16;
        }
        assert_eq!(
            Program(m, Profile::Exam).execute(&[], true, false).status,
            "steps"
        );
        let mut m = vec![68; CELLS];
        m[0] = 40;
        m[1] = 97;
        m[41] = 59048;
        let r = Program(m, Profile::Exam).execute(&[], true, true);
        assert_eq!(r.trace[2][0], 0);
        assert!(r.changed > 0);
    }
}
