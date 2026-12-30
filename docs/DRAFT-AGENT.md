# Draft agent: bulk draft code from a free model

`tools/draft-agent SPEC.md [PUBLIC_FILE...]` hands a well-specified, small coding job to `opencode` with a free DeepSeek model
(`opencode/deepseek-v4.1-flash-free`, override with `DRAFT_MODEL`; no login or key needed, `opencode models` lists the others). The spec and the
listed files are copied into `/home/tak/shrimp-work/draft/runs/<stamp>/w`; the model runs there inside bubblewrap (empty `$HOME`, read-only `/usr`,
nothing else of the host visible, cleared environment, only the scratch dir writable). Whatever it writes under `out/` is copied to
`runs/<stamp>/out` (or `$OUT`). It refuses to start when the load average is above 10 or 3 runs are already going.

Rules. Prompts leave the machine: send ONLY public SunshineOS source and generic specs, never secrets, owner personal data, credentials, or
anything from a private repo. The output is an UNTRUSTED draft: review it line by line, rewrite it to SunshineOS conventions (headers, comments,
the shared `ferum-common` helpers), check it against existing code (reuse beats a new file), and test it (for a tool port `test/portdiff.py`,
shell original as oracle) before any PR. Kill only runs you started. A good spec names the oracle (the shell script), the exact behaviour,
the language limits (std only) and the output file; a vague spec gives a plausible, wrong draft.

Worth it for: tables, fixtures, boilerplate, repetitive ports of 100+ lines where the shell original is the oracle. Not worth it for a 20-line
tool: writing the spec and reviewing costs about what writing the code does (see the gpu-order port: draft in 40 s of wall time, review found one
small difference, a single trailing newline trimmed where the shell strips all of them).
