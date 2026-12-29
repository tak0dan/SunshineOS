// SPDX-License-Identifier: GPL-3.0-or-later
//! Run a program, capture stdout, optionally fold stderr into it (`2>&1`) or give up after a timeout (`timeout N`).
use std::io::Read;
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

#[derive(Default, Clone)]
pub struct Opts {
    /// LC_ALL=C for the child
    pub c_locale: bool,
    /// stderr goes into the captured output (2>&1); otherwise it is dropped (2>/dev/null)
    pub merge_stderr: bool,
    /// stdout and stderr both dropped (>/dev/null 2>&1)
    pub quiet: bool,
    pub timeout: Option<Duration>,
}

pub struct Out {
    /// false when the program could not be started (shell: status 127)
    pub started: bool,
    /// exit status; 127 when not started, 124 on timeout, 128+n when killed by a signal
    pub code: i32,
    pub stdout: String,
}

impl Out {
    pub fn ok(&self) -> bool {
        self.started && self.code == 0
    }
}

fn failed(code: i32) -> Out {
    Out { started: false, code, stdout: String::new() }
}

pub fn run(prog: &str, args: &[String], o: &Opts) -> Out {
    let mut cmd = Command::new(prog);
    cmd.args(args).stdin(Stdio::null());
    if o.c_locale {
        cmd.env("LC_ALL", "C");
    }
    let mut reader: Option<Box<dyn Read + Send>> = None;
    if o.quiet {
        cmd.stdout(Stdio::null()).stderr(Stdio::null());
    } else if o.merge_stderr {
        let Ok((r, w)) = std::io::pipe() else { return failed(127) };
        let Ok(w2) = w.try_clone() else { return failed(127) };
        cmd.stdout(w2).stderr(w);
        reader = Some(Box::new(r));
    } else {
        cmd.stdout(Stdio::piped()).stderr(Stdio::null());
    }
    let Ok(mut child) = cmd.spawn() else { return failed(127) };
    drop(cmd); // closes our copy of the write end, so the reader sees EOF
    if reader.is_none() {
        if let Some(s) = child.stdout.take() {
            reader = Some(Box::new(s));
        }
    }
    let handle = reader.map(|mut r| {
        thread::spawn(move || {
            let mut v = Vec::new();
            let _ = r.read_to_end(&mut v);
            v
        })
    });
    let status = match o.timeout {
        None => child.wait().ok(),
        Some(t) => {
            let end = Instant::now() + t;
            loop {
                match child.try_wait() {
                    Ok(Some(s)) => break Some(s),
                    Ok(None) if Instant::now() >= end => {
                        let _ = child.kill();
                        let _ = child.wait();
                        // a grandchild may still hold the pipe: do not wait for it (the shell's `timeout` would)
                        return Out { started: true, code: 124, stdout: String::new() };
                    }
                    Ok(None) => thread::sleep(Duration::from_millis(1)),
                    Err(_) => break None,
                }
            }
        }
    };
    let bytes = handle.map(|h| h.join().unwrap_or_default()).unwrap_or_default();
    let code = match status {
        Some(s) => {
            use std::os::unix::process::ExitStatusExt;
            s.code().unwrap_or_else(|| 128 + s.signal().unwrap_or(0))
        }
        None => 127,
    };
    Out { started: true, code, stdout: String::from_utf8_lossy(&bytes).into_owned() }
}

/// `$(...)`: trailing newlines removed.
pub fn trim_nl(s: &str) -> &str {
    s.trim_end_matches('\n')
}

#[cfg(test)]
mod tests {
    use super::*;
    fn sh(script: &str, o: Opts) -> Out {
        run("sh", &["-c".into(), script.into()], &o)
    }
    #[test]
    fn captures_and_status() {
        let r = sh("echo hi; exit 3", Opts::default());
        assert_eq!((r.code, r.stdout.as_str()), (3, "hi\n"));
    }
    #[test]
    fn merges_stderr_in_order() {
        let r = sh("echo a; echo b >&2; echo c", Opts { merge_stderr: true, ..Default::default() });
        assert_eq!(r.stdout, "a\nb\nc\n");
    }
    #[test]
    fn drops_stderr() {
        assert_eq!(sh("echo a; echo b >&2", Opts::default()).stdout, "a\n");
    }
    #[test]
    fn missing_program() {
        let r = run("/nonexistent/x", &[], &Opts::default());
        assert!(!r.started);
        assert_eq!(r.code, 127);
    }
    #[test]
    fn timeout_kills() {
        let t = Instant::now();
        let r = sh("sleep 5", Opts { timeout: Some(Duration::from_millis(100)), ..Default::default() });
        assert_eq!(r.code, 124);
        assert!(t.elapsed() < Duration::from_secs(3));
    }
    #[test]
    fn c_locale() {
        assert_eq!(sh("echo $LC_ALL", Opts { c_locale: true, ..Default::default() }).stdout, "C\n");
    }
    #[test]
    fn large_output_does_not_block() {
        let r = sh("head -c 500000 /dev/zero | tr '\\0' x", Opts::default());
        assert_eq!(r.stdout.len(), 500000);
    }
}
