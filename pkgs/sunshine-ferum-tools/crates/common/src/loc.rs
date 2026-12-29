// SPDX-License-Identifier: GPL-3.0-or-later
//! `loc "English text"` of /usr/local/lib/sunshine/ui.sh: same language choice, same table, same lookup.
//! Without a readable ui.sh the text is returned unchanged, as the shell tools do.
use crate::proc::{run, Opts};
use std::env;
use std::fs;
use std::path::Path;

pub struct Loc {
    // only filled for the Ukrainian table: any other language leaves the text as it is
    table: Vec<(String, String)>,
}

fn env_nonempty(k: &str) -> Option<String> {
    env::var(k).ok().filter(|v| !v.is_empty())
}

/// sun_conf KEY: the value of the last `KEY=` line of the first file (user, then system) that has a non-empty one.
fn conf(files: &[String], key: &str) -> Option<String> {
    let prefix = format!("{key}=");
    for f in files {
        let Ok(bytes) = fs::read(f) else { continue };
        let text = String::from_utf8_lossy(&bytes);
        let last = text.split('\n').filter_map(|l| l.strip_prefix(prefix.as_str())).next_back();
        if let Some(v) = last.filter(|v| !v.is_empty()) {
            return Some(v.to_string());
        }
    }
    None
}

fn user_conf() -> String {
    let base = match env_nonempty("XDG_CONFIG_HOME") {
        Some(x) => x,
        None => {
            let from_sudo = env_nonempty("SUDO_USER").map(|u| {
                let o = run("getent", &["passwd".into(), u], &Opts::default());
                let home = o.stdout.trim_end_matches('\n').split(':').nth(5).unwrap_or("").to_string();
                // `${SUDO_USER:+$(...)/.config}` is "/.config" even when getent finds nothing
                format!("{home}/.config")
            });
            from_sudo.unwrap_or_else(|| format!("{}/.config", env_nonempty("HOME").unwrap_or_default()))
        }
    };
    format!("{base}/sunshine/tools.conf")
}

impl Loc {
    pub fn identity() -> Loc {
        Loc { table: Vec::new() }
    }

    pub fn load() -> Loc {
        if fs::File::open("/usr/local/lib/sunshine/ui.sh").is_err() {
            return Loc::identity();
        }
        let files = [user_conf(), "/etc/sunshine/tools.conf".to_string()];
        let dir = env_nonempty("SUNSHINE_I18N").unwrap_or_else(|| "/usr/share/sunshine/i18n".into());
        let mut lang = conf(&files, "language").unwrap_or_else(|| "auto".into());
        if lang == "auto" {
            let l = env_nonempty("LC_ALL").or_else(|| env_nonempty("LC_MESSAGES")).or_else(|| env_nonempty("LANG")).unwrap_or_default();
            lang = if l.starts_with("uk") { "uk".into() } else { "en".into() };
            if let Ok(t) = fs::read_to_string("/etc/sunshine/install-location") {
                if t.lines().any(|x| {
                    let low = x.to_ascii_lowercase();
                    low.starts_with("city=") && low.contains("toulouse")
                }) {
                    lang = "uk".into();
                }
            }
        }
        if lang != "uk" {
            return Loc::identity();
        }
        let Ok(bytes) = fs::read(Path::new(&dir).join("uk.tsv")) else { return Loc::identity() };
        Loc { table: parse_table(&String::from_utf8_lossy(&bytes)) }
    }

    /// exact match, or a "prefix*" entry (the rest of the text, usually a value, is kept)
    pub fn t(&self, s: &str) -> String {
        if let Some((_, v)) = self.table.iter().rev().find(|(k, _)| k == s) {
            return v.clone();
        }
        // ui.sh walks an associative array (unspecified order); here the first of the file wins, the same for non-overlapping prefixes
        for (k, v) in &self.table {
            if let Some(p) = k.strip_suffix('*') {
                if let Some(rest) = s.strip_prefix(p) {
                    return format!("{}{}", v.strip_suffix('*').unwrap_or(v), rest);
                }
            }
        }
        s.to_string()
    }
}

/// `while IFS=$'\t' read -r k v`: leading tabs dropped, key up to the next tab run, value = rest with tabs trimmed at both ends,
/// empty keys skipped, a last line without newline dropped, a later duplicate wins (lookup takes the last).
fn parse_table(text: &str) -> Vec<(String, String)> {
    let mut lines: Vec<&str> = text.split('\n').collect();
    lines.pop(); // the text after the last newline: `read` fails on it
    let mut out = Vec::new();
    for line in lines {
        let l = line.trim_start_matches('\t');
        let (k, rest) = match l.find('\t') {
            Some(i) => (&l[..i], &l[i + 1..]),
            None => (l, ""),
        };
        if k.is_empty() {
            continue;
        }
        out.push((k.to_string(), rest.trim_matches('\t').to_string()));
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    fn l(t: &str) -> Loc {
        Loc { table: parse_table(t) }
    }
    #[test]
    fn exact_and_prefix() {
        let x = l("A b\tВ\nPrefix*\tПрефікс*\n");
        assert_eq!(x.t("A b"), "В");
        assert_eq!(x.t("Prefix: 12"), "Префікс: 12");
        assert_eq!(x.t("other"), "other");
    }
    #[test]
    fn tab_runs_and_last_line() {
        let x = l("\tk\t\t\tv \t\nlast\tx");
        assert_eq!(x.t("k"), "v ");
        assert_eq!(x.t("last"), "last");
    }
    #[test]
    fn later_duplicate_wins() {
        assert_eq!(l("a\t1\na\t2\n").t("a"), "2");
    }
}
