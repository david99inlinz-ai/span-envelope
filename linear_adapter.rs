// Copyright 2027 Span Envelope contributors. Apache-2.0.
// A narrow adapter for a separately supplied, hash-checked Rust routine.
// It implements the curve cover contract for piecewise linear graphs only.
#[derive(Debug, Clone, Copy)]
struct Ivl { lo: f64, hi: f64 }
impl From<f64> for Ivl {
    fn from(v: f64) -> Self { Self { lo: v, hi: v } }
}
impl Ivl {
    fn widened(lo: f64, hi: f64) -> Self {
        Self { lo: lo.next_down(), hi: hi.next_up() }
    }
    fn hull(self, b: Self) -> Self {
        Self { lo: self.lo.min(b.lo), hi: self.hi.max(b.hi) }
    }
    fn sqrt(self) -> Self {
        Self::widened(self.lo.max(0.0).sqrt(), self.hi.max(0.0).sqrt())
    }
}
impl std::ops::Add for Ivl {
    type Output = Self;
    fn add(self, rhs: Self) -> Self {
        Self::widened(self.lo + rhs.lo, self.hi + rhs.hi)
    }
}
impl std::ops::Sub for Ivl {
    type Output = Self;
    fn sub(self, rhs: Self) -> Self {
        Self::widened(self.lo - rhs.hi, self.hi - rhs.lo)
    }
}
impl std::ops::Mul for Ivl {
    type Output = Self;
    fn mul(self, rhs: Self) -> Self {
        let p = [self.lo*rhs.lo, self.lo*rhs.hi, self.hi*rhs.lo, self.hi*rhs.hi];
        Self::widened(p.iter().copied().fold(f64::INFINITY, f64::min),
                      p.iter().copied().fold(f64::NEG_INFINITY, f64::max))
    }
}

struct Curve(&'static [(f64, f64)]);
mod bounds {
    use super::{Curve, Ivl};
    pub(super) fn curve_cover(c: &Curve, a: f64, b: f64, parts: u32) -> Result<Vec<[Ivl;3]>, ()> {
        assert_eq!(parts, 1);
        let mut boxes = Vec::new();
        for pair in c.0.windows(2) {
            let ((x, y), (u, v)) = (pair[0], pair[1]);
            assert!(x < u);
            let (left, right) = (a.max(x), b.min(u));
            if right < left { continue }
            let eval = |t| if t == x { y } else if t == u { v }
                           else { y + (v - y) * ((t - x) / (u - x)) };
            let (p, q) = (eval(left), eval(right));
            boxes.push([Ivl::widened(left,right), Ivl::widened(p.min(q),p.max(q)), Ivl::from(0.0)]);
        }
        Ok(boxes)
    }
}

// INSERT_REVIEWED_ROUTINE

fn main() {
    let line = Curve(&[(0.0,0.0),(1.0,0.0)]);
    let split = Curve(&[(0.0,0.0),(0.5,0.0),(1.0,0.0)]);
    let spike = Curve(&[(0.0,0.0),(0.03,0.0),(0.05,1.0),(0.06,0.0),(1.0,0.0)]);
    let far = Curve(&[(0.0,1.0),(1.0,1.0)]);
    let check = |a, b, tol| certified_directed_hausdorff_within(a, b, 0.0, 1.0, tol);
    let correct = cfg!(changed);
    let equal = check(&line,&split,0.01);
    let bump = check(&spike,&line,0.1);
    println!("patched={correct} equal_line={equal} spike={bump}");
    assert_eq!(equal, correct);
    assert_eq!(bump, !correct);
    assert!(check(&line,&line,0.1));
    assert!(!check(&far,&line,0.1));
    assert!(!check(&line,&line,-1.0));
    assert!(!check(&Curve(&[]),&line,0.1));
}
