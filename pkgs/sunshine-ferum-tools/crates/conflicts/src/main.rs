// SPDX-License-Identifier: GPL-3.0-or-later
//! sunshine-conflicts [pacman -Su options]: looks ahead at the coming `pacman -Su` for package conflicts and compares them with the
//! table of known replacements (Rust port of the shell tool).
//! exit 0: no conflict (or the look-ahead failed for another reason); 10: all known, stdout "--ask 4"; 11: unknown pairs on stdout.
use ferum_common::proc::{run, Opts};
use std::fs;
use std::process::exit;

/// `:: A and B are in conflict...` -> (A, B) (sed -E 's/^:: ([^ ]+) and ([^ ]+) are in conflict.*/\1 \2/p')
fn conflict_pair(line: &str) -> Option<(&str, &str)> {
    let t: Vec<&str> = line.split(' ').collect();
    (t.len() >= 7 && t[0] == "::" && !t[1].is_empty() && t[2] == "and" && !t[3].is_empty() && t[4] == "are" && t[5] == "in" && t[6].starts_with("conflict"))
        .then(|| (t[1], t[3]))
}

/// `while IFS=$'\t' read -r old new _`: first two tab-separated fields (tab runs count once, leading tabs skipped); comments and blanks skipped
fn table_rows(text: &str) -> Vec<(&str, &str)> {
    text.split('\n')
        .filter_map(|l| {
            let mut f = l.split('\t').filter(|x| !x.is_empty());
            let old = f.next()?;
            (!old.starts_with('#')).then(|| (old, f.next().unwrap_or("")))
        })
        .collect()
}

fn installed(name: &str) -> bool {
    run("pacman", &["-Q".into(), name.into()], &Opts { quiet: true, ..Default::default() }).ok()
}

/// the table says one is the old package of the other, and the old one is installed
fn known(rows: &[(&str, &str)], a: &str, b: &str) -> bool {
    rows.iter().any(|&(old, new)| {
        let pair = format!("{old} {new}");
        (pair == format!("{a} {b}") || pair == format!("{b} {a}")) && installed(old)
    })
}

fn main() {
    let table = std::env::var("SUNSHINE_REPLACES_TABLE").ok().filter(|v| !v.is_empty()).unwrap_or_else(|| "/usr/share/sunshine/pacman-replaces.tsv".into());
    let mut args: Vec<String> = vec!["-Su".into(), "--print".into(), "--noconfirm".into()];
    args.extend(std::env::args().skip(1));
    let out = run("pacman", &args, &Opts { c_locale: true, merge_stderr: true, ..Default::default() });
    let text = out.stdout.trim_end_matches('\n');
    let pairs: Vec<(&str, &str)> = text.split('\n').filter_map(conflict_pair).collect();
    if pairs.is_empty() {
        exit(0);
    }
    // an unreadable table: nothing is known (the shell prints bash's "No such file" too; the port stays silent)
    let table_text = fs::read(&table).map(|b| String::from_utf8_lossy(&b).into_owned()).unwrap_or_default();
    let rows = table_rows(&table_text);
    let unknown: String = pairs.iter().filter(|(a, b)| !known(&rows, a, b)).map(|(a, b)| format!("{a} and {b}\n")).collect();
    if !unknown.is_empty() {
        print!("{unknown}");
        exit(11);
    }
    println!("--ask 4");
    exit(10);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn pairs() {
        assert_eq!(conflict_pair(":: a and b are in conflict"), Some(("a", "b")));
        assert_eq!(conflict_pair(":: a and b are in conflict (x). Remove b?"), Some(("a", "b")));
        assert_eq!(conflict_pair(":: a and b and c are in conflict"), None);
        assert_eq!(conflict_pair("x :: a and b are in conflict"), None);
        assert_eq!(conflict_pair(":: a and b are in conflict"), conflict_pair(":: a and b are in conflicts"));
        assert_eq!(conflict_pair(":: a and b are in"), None);
        assert_eq!(conflict_pair(":: a  and b are in conflict"), None);
    }
    #[test]
    fn rows() {
        let t = "# c\told\tnew\tsince\n\told\t\tnew\n\n#x\ta\tb\nlast\tone";
        assert_eq!(table_rows(t), vec![("old", "new"), ("last", "one")]);
        // `# c` is a comment only when it is the whole first field: "# c" starts with '#'
    }
}
