// SPDX-License-Identifier: GPL-3.0-or-later
//! awk's string-to-number: the longest numeric prefix, 0 when there is none (`"12abc" + 0` is 12).

/// `$0 + 0` in awk (leading blanks skipped; sign, digits, fraction, exponent; no hex, no inf/nan).
pub fn num(s: &str) -> f64 {
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() && (b[i] == b' ' || b[i] == b'\t') {
        i += 1;
    }
    let start = i;
    if i < b.len() && (b[i] == b'+' || b[i] == b'-') {
        i += 1;
    }
    let d0 = i;
    while i < b.len() && b[i].is_ascii_digit() {
        i += 1;
    }
    let mut digits = i - d0;
    if i < b.len() && b[i] == b'.' {
        let f0 = i + 1;
        let mut j = f0;
        while j < b.len() && b[j].is_ascii_digit() {
            j += 1;
        }
        digits += j - f0;
        if digits > 0 {
            i = j;
        }
    }
    if digits == 0 {
        return 0.0;
    }
    if i < b.len() && (b[i] == b'e' || b[i] == b'E') {
        let mut j = i + 1;
        if j < b.len() && (b[j] == b'+' || b[j] == b'-') {
            j += 1;
        }
        let e0 = j;
        while j < b.len() && b[j].is_ascii_digit() {
            j += 1;
        }
        if j > e0 {
            i = j;
        }
    }
    s[start..i].parse().unwrap_or(0.0)
}

#[cfg(test)]
mod tests {
    use super::num;
    #[test]
    fn prefixes() {
        assert_eq!(num("12abc"), 12.0);
        assert_eq!(num("  7"), 7.0);
        assert_eq!(num("abc"), 0.0);
        assert_eq!(num(""), 0.0);
        assert_eq!(num("2048.00"), 2048.0);
        assert_eq!(num(".5x"), 0.5);
        assert_eq!(num("-3"), -3.0);
        assert_eq!(num("1e3"), 1000.0);
        assert_eq!(num("1e"), 1.0);
        assert_eq!(num("."), 0.0);
        assert_eq!(num("+"), 0.0);
    }
}
