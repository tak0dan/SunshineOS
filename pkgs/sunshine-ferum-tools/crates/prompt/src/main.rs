// SPDX-License-Identifier: GPL-3.0-or-later
//! sunshine-prompt tokyo|pastel: switch the terminal prompt style (Rust port of the shell tool).
//! Copies the style's starship config to $XDG_CONFIG_HOME|~/.config/starship.toml. Exit 0 done, 1 style missing or copy failed, 2 usage.
use std::fs;
use std::io::Write;
use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::process::exit;

fn env_or(k: &str, d: String) -> String {
    std::env::var(k).ok().filter(|v| !v.is_empty()).unwrap_or(d)
}

/// `cp src dst`: the new file gets the source's mode minus umask (the OS applies it), an existing target keeps its own mode
fn copy(src: &Path, dst: &Path) -> std::io::Result<()> {
    let data = fs::read(src)?;
    let mode = fs::metadata(src)?.permissions().mode() & 0o777;
    fs::OpenOptions::new().write(true).create(true).truncate(true).mode(mode).open(dst)?.write_all(&data)
}

fn main() {
    let style = std::env::args().nth(1).unwrap_or_default();
    if style != "tokyo" && style != "pastel" {
        println!("usage: sunshine-prompt tokyo|pastel");
        exit(2);
    }
    let dir = PathBuf::from(env_or("XDG_CONFIG_HOME", format!("{}/.config", std::env::var("HOME").unwrap_or_default())));
    let own = dir.join(format!("sunshine/prompts/{style}.toml"));
    let skel = PathBuf::from(format!("{}/etc/skel/.config/sunshine/prompts/{style}.toml", std::env::var("SUNSHINE_ROOT").unwrap_or_default()));
    // an account made before the styles existed has no copy of its own: fall back to the one new accounts get
    let Some(from) = [own, skel].into_iter().find(|p| p.is_file()) else {
        eprintln!("sunshine-prompt: the '{style}' style is not on this system");
        exit(1);
    };
    if fs::create_dir_all(&dir).and_then(|_| copy(&from, &dir.join("starship.toml"))).is_err() {
        exit(1);
    }
    println!("Prompt style: {style} (open a new terminal)");
}
