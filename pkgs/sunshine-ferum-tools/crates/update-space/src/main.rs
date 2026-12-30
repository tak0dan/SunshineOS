// SPDX-License-Identifier: GPL-3.0-or-later
//! sunshine-update-space [pacman -Su options]: is the system disk large enough for the pending update? (Rust port of the shell tool)
//! Needed = download + growth of the installed size (new minus replaced), plus a margin of max(1 GiB, 10 %), and never less than
//! 1.5 GB. It only reports. Exit 0: enough (or it cannot be told); 2: probably not enough.
use ferum_common::awk;
use ferum_common::loc::Loc;
use ferum_common::proc::{run, trim_nl, Opts};
use std::process::exit;

const MIB: i64 = 1_048_576;
const FLOOR: i64 = 1500 * MIB;
const GIB: i64 = 1024 * MIB;
// GNU xargs puts at most this many bytes of arguments on one command line
const XARGS_BUF: usize = 131_072;

fn o() -> Opts {
    Opts::default()
}

fn pacman(args: &[&str], rest: &[String]) -> ferum_common::proc::Out {
    let a: Vec<String> = args.iter().map(|s| s.to_string()).chain(rest.iter().cloned()).collect();
    run("pacman", &a, &Opts { c_locale: true, ..o() })
}

fn free_bytes() -> Option<i64> {
    let mut v = String::new();
    if trim_nl(&run("findmnt", &["-no".into(), "FSTYPE".into(), "/".into()], &o()).stdout) == "btrfs" {
        let u = run("btrfs", &["filesystem".into(), "usage".into(), "-b".into(), "/".into()], &Opts { c_locale: true, ..o() });
        // awk '/Free \(estimated\):/ { print $3; exit }'
        if let Some(l) = u.stdout.lines().find(|l| l.contains("Free (estimated):")) {
            v = l.split_whitespace().nth(2).unwrap_or("").to_string();
        }
    }
    let digits = |s: &str| !s.is_empty() && s.bytes().all(|c| c.is_ascii_digit());
    if !digits(&v) {
        let d = run("df", &["--output=avail".into(), "-B1".into(), "/".into()], &o()).stdout;
        let d = d.strip_suffix('\n').unwrap_or(&d); // tail -1, tr -d ' '
        v = d.rsplit('\n').next().unwrap_or("").replace(' ', "");
    }
    if digits(&v) {
        v.parse().ok()
    } else {
        None
    }
}

/// the sum of "Installed Size" of a `pacman -Si/-Qi` listing; None when fewer than `want` packages had one
fn installed_size(text: &str, want: usize) -> Option<f64> {
    let (mut sum, mut seen) = (0.0, 0);
    for l in text.lines() {
        let rest = match l.strip_prefix("Installed Size") {
            Some(r) => r.trim_start_matches(' '),
            None => continue,
        };
        if !rest.starts_with(':') {
            continue;
        }
        let f: Vec<&str> = l.split_whitespace().collect();
        let unit = match f.last() {
            Some(&"B") => 1.0,
            Some(&"KiB") => 1024.0,
            Some(&"MiB") => 1024.0 * 1024.0,
            Some(&"GiB") => 1024.0 * 1024.0 * 1024.0,
            _ => continue,
        };
        if f.len() < 2 {
            continue;
        }
        sum += awk::num(f[f.len() - 2]) * unit;
        seen += 1;
    }
    (seen >= want).then_some(sum)
}

/// `^[^ /]+/[^ ]+ [0-9]+$` -> download size
fn plan_line(l: &str) -> Option<f64> {
    let (name, size) = l.split_once(' ')?;
    let (repo, pkg) = name.split_once('/')?;
    (!repo.is_empty() && !pkg.is_empty() && !size.is_empty() && !size.contains(' ') && size.bytes().all(|c| c.is_ascii_digit()))
        .then(|| size.parse().unwrap_or(f64::MAX))
}

/// `pacman <cmd> names...` in xargs-sized batches; None when any batch fails (the shell has pipefail)
fn batched(cmd: &str, names: &[String]) -> Option<String> {
    let mut all = String::new();
    let mut i = 0;
    while i < names.len() {
        let (mut j, mut used) = (i, 0);
        while j < names.len() && (j == i || used + names[j].len() < XARGS_BUF) {
            used += names[j].len() + 1;
            j += 1;
        }
        let r = pacman(&[cmd], &names[i..j]);
        if !r.ok() {
            return None;
        }
        all.push_str(&r.stdout);
        i = j;
    }
    Some(all)
}

enum Tx {
    Bytes(i64),
    Unknown,
    NothingToDo,
}

fn transaction_bytes(extra: &[String]) -> Tx {
    let r = pacman(&["-Sup", "--print-format", "%r/%n %s"], extra);
    if !r.ok() {
        return Tx::Unknown;
    }
    let out = trim_nl(&r.stdout);
    let plan: Vec<(&str, f64)> = out.split('\n').filter_map(|l| plan_line(l).map(|s| (l.split(' ').next().unwrap(), s))).collect();
    if plan.is_empty() {
        // anything but "::..." lines, " there is nothing to do" and blanks means pacman said something we cannot read
        let odd = out.split('\n').any(|l| !(l.is_empty() || l.starts_with("::") || l == " there is nothing to do"));
        return if odd { Tx::Unknown } else { Tx::NothingToDo };
    }
    let names: Vec<String> = plan.iter().map(|p| p.0.to_string()).collect();
    let Some(new) = batched("-Si", &names).and_then(|t| installed_size(&t, plan.len())) else { return Tx::Unknown };
    let short: Vec<String> = names.iter().map(|n| n.rsplit('/').next().unwrap().to_string()).collect();
    // a package that is new is not listed by -Qi: its failure is not an error (no pipefail check in the shell here)
    let old = {
        let mut t = String::new();
        let mut i = 0;
        while i < short.len() {
            let (mut j, mut used) = (i, 0);
            while j < short.len() && (j == i || used + short[j].len() < XARGS_BUF) {
                used += short[j].len() + 1;
                j += 1;
            }
            t.push_str(&pacman(&["-Qi"], &short[i..j]).stdout);
            i = j;
        }
        installed_size(&t, 0).unwrap_or(0.0)
    };
    let sum: f64 = plan.iter().map(|p| p.1).sum();
    let total = sum + if new > old { new - old } else { 0.0 };
    Tx::Bytes(format!("{total:.0}").parse().unwrap_or(i64::MAX))
}

fn gib(b: i64) -> String {
    format!("{:.1} GiB", b as f64 / GIB as f64)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if matches!(args.first().map(String::as_str), Some("-h" | "--help")) {
        println!("sunshine-update-space [pacman -Su options]: is there enough disk space for the pending update? Exit 0 enough, 2 probably not.");
        return;
    }
    let loc = Loc::load();
    let Some(free) = free_bytes() else { exit(0) };
    let mut required = FLOOR;
    match transaction_bytes(&args) {
        Tx::Bytes(needed) => {
            let margin = (needed / 10).max(GIB);
            required = required.max(needed.saturating_add(margin));
        }
        Tx::NothingToDo => exit(0),
        Tx::Unknown => {}
    }
    if free >= required {
        exit(0);
    }
    println!("{}", loc.t("The system disk may not have enough free space for this update. You can free some space first (sunshine-cleanup)."));
    println!("  {} {}\n  {} {}", loc.t("Free:"), gib(free), loc.t("Needed:"), gib(required));
    exit(2);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sizes() {
        let t = "Installed Size  : 2048.00 MiB\nInstalled Size : 1.00 GiB\nInstalled Size  : 100 TiB\nName : x\n";
        assert_eq!(installed_size(t, 2), Some(2048.0 * 1048576.0 + 1073741824.0));
        assert_eq!(installed_size(t, 3), None);
        assert_eq!(installed_size("", 0), Some(0.0));
        assert_eq!(installed_size("Installed Size  : 512.50 KiB", 1), Some(524800.0));
    }
    #[test]
    fn plan() {
        assert_eq!(plan_line("core/a 123"), Some(123.0));
        assert_eq!(plan_line("extra/lib/x 5"), Some(5.0));
        assert_eq!(plan_line("core/a"), None);
        assert_eq!(plan_line("core/a 1x"), None);
        assert_eq!(plan_line("/a 1"), None);
        assert_eq!(plan_line("a b 1"), None);
        assert_eq!(plan_line(":: Starting full system upgrade..."), None);
    }
    #[test]
    fn gib_rounds_like_awk() {
        assert_eq!(gib(3 * GIB + GIB / 2), "3.5 GiB");
        assert_eq!(gib(1500 * MIB), "1.5 GiB");
    }
}
