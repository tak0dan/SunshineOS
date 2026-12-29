// SPDX-License-Identifier: GPL-3.0-or-later
//! sunshine-clock [check|ensure] [--wait SECONDS]: is the clock usable for signatures and TLS? (Rust port of the shell tool)
//!   check   read only. 0: synchronised or plausible; 1: nothing to compare with; 2: wrong (behind the installed packages)
//!   ensure  switch time synchronisation on, wait at most --wait seconds (default 30), then answer like check
//! Usage errors exit 64. Never exits 126/127 (the sunshine-rust-switch shim reads those as "could not start").
use ferum_common::loc::Loc;
use ferum_common::proc::{run, trim_nl, Opts};
use std::fs;
use std::process::exit;
use std::time::{Duration, Instant};

/// A package's `%BUILDDATE%` and whether its signature was verified (`%VALIDATION%` is `pgp`).
#[derive(Debug, PartialEq)]
struct Built {
    date: f64,
    signed: bool,
}

fn is_key(l: &str) -> bool {
    l.len() >= 3 && l.starts_with('%') && l.ends_with('%') && l[1..l.len() - 1].bytes().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
}

/// The awk program of the original, over one `desc` file.
fn parse_desc(text: &str) -> Option<Built> {
    let (mut key, mut built, mut signed) = ("", 0.0, false);
    for line in text.split('\n') {
        if is_key(line) {
            key = line;
        } else if key == "%BUILDDATE%" && !line.is_empty() {
            built = ferum_common::awk::num(line);
        } else if key == "%VALIDATION%" && line == "pgp" {
            signed = true;
        }
    }
    (built != 0.0).then_some(Built { date: built, signed })
}

fn build_dates(root: &str) -> Vec<Built> {
    let Ok(rd) = fs::read_dir(format!("{root}/var/lib/pacman/local")) else { return vec![] };
    rd.flatten()
        .filter(|e| !e.file_name().to_string_lossy().starts_with('.')) // the shell glob `*` skips dot names
        .filter_map(|e| fs::read(e.path().join("desc")).ok())
        .filter_map(|b| parse_desc(&String::from_utf8_lossy(&b)))
        .collect()
}

/// third newest build date of the signed packages (all of them when none is signed): `sort -rn | head -3 | tail -1`
fn lower_bound(all: &[Built]) -> Option<f64> {
    let any_signed = all.iter().any(|b| b.signed);
    let mut d: Vec<f64> = all.iter().filter(|b| b.signed || !any_signed).map(|b| b.date).collect();
    d.sort_by(|a, b| b.partial_cmp(a).unwrap());
    d.get(d.len().min(3).checked_sub(1)?).copied()
}

/// 0 yes, 1 not yet, 2 cannot tell
fn synced() -> u8 {
    let o = run(
        "timedatectl",
        &["show".into(), "-p".into(), "NTPSynchronized".into(), "--value".into()],
        &Opts { timeout: Some(Duration::from_secs(5)), ..Default::default() },
    );
    if !o.ok() {
        2
    } else if trim_nl(&o.stdout) == "yes" {
        0
    } else {
        1
    }
}

fn date(args: &[&str]) -> String {
    let a: Vec<String> = args.iter().map(|s| s.to_string()).collect();
    trim_nl(&run("date", &a, &Opts::default()).stdout).to_string()
}

fn verdict(loc: &Loc) -> i32 {
    if synced() == 0 {
        return 0;
    }
    let root = std::env::var("SUNSHINE_ROOT").unwrap_or_default();
    let Some(bound) = lower_bound(&build_dates(&root)) else {
        eprintln!("{}", loc.t("The clock could not be checked (no time synchronisation, nothing to compare with)."));
        return 1;
    };
    // shortcut: the time and its local formatting come from date(1) like the original (no timezone code in std); not a number: plausible
    let now = date(&["+%s"]);
    let Ok(n) = now.trim().parse::<i64>() else { return 0 };
    if (n as f64) >= bound - 86400.0 {
        return 0;
    }
    eprintln!(
        "{}\n  {} {}\n  {}\n  sudo timedatectl set-ntp false && sudo timedatectl set-time 'YYYY-MM-DD HH:MM:SS'",
        loc.t("The clock of this computer is wrong: installed software is newer than today's date."),
        loc.t("The clock shows:"),
        date(&["-d", &format!("@{now}"), "+%F %T"]),
        loc.t("Connect to the internet, or set the time yourself:")
    );
    2
}

fn ensure(wait: u64, loc: &Loc) -> i32 {
    let start = Instant::now();
    if synced() == 1 {
        let _ = run(
            "timedatectl",
            &["set-ntp".into(), "true".into()],
            &Opts { quiet: true, timeout: Some(Duration::from_secs(5)), ..Default::default() },
        );
        while start.elapsed().as_secs() < wait {
            if synced() != 1 {
                break;
            }
            std::thread::sleep(Duration::from_secs(1));
        }
    }
    verdict(loc)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (mut mode, mut wait, mut i) = ("check", 30u64, 0);
    while i < args.len() {
        match args[i].as_str() {
            "check" | "ensure" => mode = if args[i] == "check" { "check" } else { "ensure" },
            "--wait" => {
                // [[ $2 =~ ^[0-9]+$ ]]
                match args.get(i + 1).filter(|v| !v.is_empty() && v.bytes().all(|c| c.is_ascii_digit())) {
                    // shortcut: values beyond u64 saturate (bash would wrap), harmless for a wait in seconds
                    Some(v) => wait = v.parse().unwrap_or(u64::MAX / 2),
                    None => {
                        eprintln!("sunshine-clock: --wait needs seconds");
                        exit(64);
                    }
                }
                i += 1;
            }
            _ => {
                eprintln!("usage: sunshine-clock [check|ensure] [--wait SECONDS]");
                exit(64);
            }
        }
        i += 1;
    }
    let loc = Loc::load();
    exit(if mode == "ensure" { ensure(wait, &loc) } else { verdict(&loc) });
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn desc_parsing() {
        let d = "%NAME%\np\n\n%BUILDDATE%\n123\n\n%VALIDATION%\nsha256\npgp\n";
        assert_eq!(parse_desc(d), Some(Built { date: 123.0, signed: true }));
        assert_eq!(parse_desc("%BUILDDATE%\n12abc\n"), Some(Built { date: 12.0, signed: false }));
        assert_eq!(parse_desc("%BUILDDATE%\n\n\n99\n"), Some(Built { date: 99.0, signed: false }));
        assert_eq!(parse_desc("%NAME%\nx\n"), None);
        assert_eq!(parse_desc("%BUILDDATE%\n0\n"), None);
    }
    fn b(d: f64, s: bool) -> Built {
        Built { date: d, signed: s }
    }
    #[test]
    fn bound_is_third_newest_signed() {
        let v = [b(1.0, true), b(5.0, true), b(3.0, true), b(2.0, true), b(99.0, false)];
        assert_eq!(lower_bound(&v), Some(2.0));
        assert_eq!(lower_bound(&[b(7.0, true), b(9.0, true)]), Some(7.0)); // fewer than three: the oldest
        assert_eq!(lower_bound(&[b(7.0, false), b(9.0, false)]), Some(7.0)); // none signed: all count
        assert_eq!(lower_bound(&[]), None);
    }
}
