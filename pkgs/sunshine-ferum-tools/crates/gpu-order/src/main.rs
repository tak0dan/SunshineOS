// SPDX-License-Identifier: GPL-3.0-or-later
//! sunshine-gpu-order: prints the AQ_DRM_DEVICES value (integrated cards first, NVIDIA after) or nothing when there is one kind of card
//! (Rust port of the shell tool; SUNSHINE_SYS and SUNSHINE_DRI override the paths). Always exits 0.
use std::{env, fs, path::Path};

fn var(name: &str, default: &str) -> String {
    env::var(name).ok().filter(|v| !v.is_empty()).unwrap_or_else(|| default.into())
}

fn main() {
    let (sys, dri) = (var("SUNSHINE_SYS", "/sys"), var("SUNSHINE_DRI", "/dev/dri/by-path"));
    let drm = Path::new(&sys).join("class/drm");
    // glob card[0-9]*, sorted; connectors (card0-eDP-1) have a '-'
    let mut names: Vec<String> = fs::read_dir(&drm).into_iter().flatten().flatten().filter_map(|e| e.file_name().into_string().ok())
        .filter(|n| n.strip_prefix("card").is_some_and(|r| r.starts_with(|c: char| c.is_ascii_digit())) && !n.contains('-')).collect();
    names.sort();
    let (mut first, mut later) = (vec![], vec![]);
    for n in names {
        let dev = drm.join(&n).join("device");
        let Ok(vendor) = fs::read(dev.join("vendor")) else { continue };
        let slot = fs::canonicalize(&dev).ok().and_then(|p| p.file_name().map(|s| s.to_string_lossy().into_owned())).unwrap_or_default();
        let path = format!("{dri}/pci-{slot}-card");
        // $(cat ...) strips every trailing newline
        if String::from_utf8_lossy(&vendor).trim_end_matches('\n') == "0x10de" { later.push(path) } else { first.push(path) }
    }
    if !first.is_empty() && !later.is_empty() {
        println!("{}:{}", first.join(":"), later.join(":"));
    }
}
