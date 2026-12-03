#!/usr/bin/env python3
"""Sunshine Evolution Engine orchestrator and CLI.

Pipeline: Discover → Resolve → Plan → Preflight → Execute → Validate → Commit.

The CLI mirrors the intended production interface:

    sunshine-evolve --check          # discover + report only
    sunshine-evolve --plan           # produce a reviewable plan (JSON)
    sunshine-evolve --apply          # execute the plan (with journaling)
    sunshine-evolve --verify         # validate current capabilities
    sunshine-evolve --repair         # replan + resume from journal
    sunshine-evolve --history        # show journal
    sunshine-evolve --rescue         # read-only Arch rescue assessment
    sunshine-evolve --fixture clean-arch --plan
                                     # offline, host-independent demo mode

The same executable enters transformation mode on a pure Arch machine and
normal reconciliation mode on an existing Sunshine OS — there is one engine.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters import AdapterRegistry  # noqa: E402
from src.core import ObservedState, Plan  # noqa: E402
from src.components import load_contracts, validate_contract_set  # noqa: E402
from src.discovery import discover  # noqa: E402
from src.fixtures import (  # noqa: E402
    FIXTURES_ROOT,
    applied_fixture,
    fixture_executor,
    fixture_root,
    write_apply_marker,
)
from src.target import (  # noqa: E402
    load_target,
    resolve_target,
    preflight_source,
)
from src.planner import plan as build_plan  # noqa: E402
from src.executor import execute_plan, ExecutionResult  # noqa: E402
from src import records  # noqa: E402
from src.trust import (  # noqa: E402
    StageAReport,
    TrustPolicy,
    gpg_verifier,
    verify_receipt,
    verify_stage_a,
)
from src.validation import validate_system, ValidationReport  # noqa: E402

DEFAULT_ROOT = "/"
STATE_ROOT = Path("/var/lib/sunshine")
RESCUE_FIXTURE_EVIDENCE = FIXTURES_ROOT / "rescue" / "captured-clean.json"
RESCUE_OBSERVATIONS = ("boot-artifacts", "lock_state", "snapshot_available", "pending_reboot")


def _json(obj) -> str:
    if hasattr(obj, "to_dict"):
        obj = obj.to_dict()
    elif hasattr(obj, "__dataclass_fields__"):
        obj = asdict(obj)
    return json.dumps(obj, indent=2, ensure_ascii=False, default=str)


def _discover(root: str, execute=None) -> ObservedState:
    """Discover *root*, using an injected executor when supplied.

    Passing ``execute`` is essential for fixture mode: without it, a fake
    filesystem would still be combined with real host commands, producing a
    plan that reflects the developer's machine rather than the fixture.
    """
    return discover(root=root, execute=execute)


def _resolve(root: str, observed: ObservedState, answers: Optional[dict[str, str]] = None):
    target = load_target()
    return resolve_target(
        observed, target,
        profiles_dir=Path(__file__).resolve().parent / "target" / "profiles",
        answers=answers,
    )


def _contract_validation(published_target) -> list[str]:
    """Validate bundled component contracts against the published target."""
    directory = Path(__file__).resolve().parent / "target" / "contracts"
    return validate_contract_set(load_contracts(directory), published_target.components)


def _load_policy(path: str | None) -> TrustPolicy | None:
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return TrustPolicy.from_dict(data)


def _stage_a(args, execute=None):
    """Verify Stage A from signed index or a receipt written by Rust bootstrap."""
    index = getattr(args, "trust_index", None)
    report_path = getattr(args, "trust_report", None)
    receipt_path = getattr(args, "trust_receipt", None)
    if index and report_path:
        raise ValueError("--trust-index and --trust-report are mutually exclusive")
    if not index and not report_path:
        return None
    if report_path and not receipt_path:
        raise ValueError("--trust-report requires --trust-receipt")
    if not getattr(args, "trust_policy", None) or not getattr(args, "trust_keyring", None):
        raise ValueError("Stage A requires --trust-policy and --trust-keyring")
    policy = _load_policy(args.trust_policy)
    verifier = gpg_verifier(args.trust_keyring)
    if index:
        return verify_stage_a(
            index, policy, verifier,
            artifact_root=Path(index).resolve().parent,
        )
    report = StageAReport.from_dict(json.loads(Path(report_path).read_text(encoding="utf-8")))
    ok, _payload, errors = verify_receipt(receipt_path, policy, verifier, report)
    if not ok:
        return StageAReport(False, errors)
    return report


def _adapter_registry(args, trust):
    """Build the only registry from which a plan may name a Rust adapter."""
    if not getattr(args, "adapter_dir", None):
        return None
    if trust is None or not trust.passed:
        raise ValueError("--adapter-dir requires successful Stage A verification")
    if not getattr(args, "trust_keyring", None):
        raise ValueError("--adapter-dir requires --trust-keyring")
    index = getattr(args, "trust_index", None) or getattr(args, "trust_report", None)
    if not index:
        raise ValueError("--adapter-dir requires --trust-index or --trust-report")
    artifact_root = getattr(args, "adapter_artifact_root", None) or str(Path(index).resolve().parent)
    return AdapterRegistry.load(
        args.adapter_dir,
        verifier=gpg_verifier(args.trust_keyring),
        trusted_keys=trust.trusted_keys,
        artifact_root=artifact_root,
        stage_artifacts=trust.artifacts_verified,
        contract_component_ids=set(load_target().components),
    )


def cmd_check(root: str, execute=None, trust=None) -> int:
    observed = _discover(root, execute)
    published = load_target()
    contract_errors = _contract_validation(published)
    target, decisions = _resolve(root, observed)
    compatibility = preflight_source(observed)
    print("Sunshine Evolution Engine — discovery report")
    print(_json({
        "observed": observed.to_dict(),
        "source_compatibility": compatibility.to_dict(),
        "stage_a": trust.to_dict() if trust is not None else None,
        "component_contract_errors": contract_errors,
        "target_release": target.release,
        "repository_generation": target.repository_generation,
        "required_components": {k: c.schema for k, c in target.components.items() if c.required},
        "decisions_required": decisions,
    }))
    return 0


def _parse_decision_answers(answers: Optional[list[str]]) -> dict[str, str]:
    """Parse ``--decide id=value`` strings into a decision-id map.

    The same map is handed to the resolver (which applies the answer to the
    declarative target) and to the decision annotator, so ``--plan`` and
    ``--apply`` cannot disagree about what an operator selected.
    """
    parsed: dict[str, str] = {}
    for answer in answers or []:
        if "=" not in answer:
            raise ValueError(f"invalid decision '{answer}'; expected id=value")
        key, value = answer.split("=", 1)
        key, value = key.strip(), value.strip()
        if not key or not value:
            raise ValueError(f"invalid decision '{answer}'; expected id=value")
        parsed[key] = value
    return parsed


def cmd_plan(root: str, execute=None, trust=None, decide: Optional[list[str]] = None) -> int:
    observed = _discover(root, execute)
    target, decisions = _resolve(root, observed, _parse_decision_answers(decide))
    decisions = _apply_decisions(decisions, decide or [])
    plan = build_plan(observed, target, decisions=decisions)
    print(_json(plan))
    return 0


def _apply_decisions(decisions: list[dict], answers: list[str]) -> list[dict]:
    """Annotate decisions that the resolver settled from operator answers.

    Resolution itself consumes the answers (see ``resolve_target``); this only
    normalises the record for callers that inspect ``plan.decisions``.
    """
    parsed = _parse_decision_answers(answers)
    for decision in decisions:
        answer = parsed.get(str(decision.get("id", "")))
        if answer is None:
            continue
        options = [str(o) for o in decision.get("options", [])]
        if options and answer not in options:
            raise ValueError(f"invalid value '{answer}' for {decision['id']}; "
                             f"expected one of {options}")
        decision["auto"] = True
        decision["requires_user_input"] = False
        decision["selected"] = answer
        decision["reason"] = f"operator selected '{answer}'"
    return decisions


def cmd_apply(root: str, state_root: str, resume: bool, dry_run: bool,
              decide: Optional[list[str]] = None, execute=None, trust=None,
              adapters=None, fixture_name: str | None = None) -> int:
    if trust is not None and not trust.passed:
        print("Stage A trust verification failed:\n" + _json(trust.to_dict()), file=sys.stderr)
        return 3
    observed = _discover(root, execute)
    contract_errors = _contract_validation(load_target())
    if contract_errors:
        print("Invalid component contracts:\n" + _json(contract_errors), file=sys.stderr)
        return 3
    # Preflight refuses unsupported source profiles before any transformation.
    # The machine, not a stored migration version, decides compatibility.
    compatibility = preflight_source(observed)
    if not compatibility.supported:
        print("Unsupported source state:\n" + _json(compatibility.to_dict()),
              file=sys.stderr)
        return 3
    target, decisions = _resolve(root, observed, _parse_decision_answers(decide))
    decisions = _apply_decisions(decisions, decide or [])
    plan = build_plan(observed, target, decisions=decisions)
    unresolved = [d for d in plan.decisions if d.get("requires_user_input")]
    if unresolved and not resume:
        print("Unresolved decisions:\n" + _json(unresolved), file=sys.stderr)
        return 2
    if fixture_name is not None and not dry_run:
        # Materialize the source tree so a later --verify probes the migrated
        # sandbox, not the pristine fixture. Dry runs remain side-effect free.
        write_apply_marker(fixture_name, state_root)
    # An injected executor (fixture) stages effects inside state_root; a live
    # apply mutates and verifies the real filesystem. Keeping these roots
    # separate lets one implementation serve both without path mismatches.
    system_root = Path(state_root) if execute is not None else Path(root)
    result = execute_plan(plan, state_root=state_root, execute=execute,
                          resume=resume, dry_run=dry_run, observed=observed,
                          adapters=adapters, system_root=system_root)
    if result.status in ("success", "no-op") and not dry_run:
        # the machine is the source of truth: record what is provably true now, not what the plan intended
        after = _discover(root, execute)
        reports = validate_system(after, target, root=str(system_root), execute=execute, state_root=state_root)
        records.write(system_root, target, reports, desktop=_selected_desktop(plan))
    print(_json(result))
    return 0 if result.status in ("success", "no-op", "dry_run") else 1


def _selected_desktop(plan) -> str:
    for d in plan.decisions:
        if d.get("id") == "desktop-profile" and d.get("selected"):
            return str(d["selected"])
    return ""


def cmd_verify(root: str, execute=None, trust=None, state_root=None) -> int:
    if trust is not None and not trust.passed:
        print("Stage A trust verification failed:\n" + _json(trust.to_dict()), file=sys.stderr)
        return 3
    observed = _discover(root, execute)
    target, _ = _resolve(root, observed)
    reports = validate_system(observed, target, root=root, execute=execute, state_root=state_root)
    serialized = [r.to_dict() for r in reports]
    print(_json({"passed": all(r.passed for r in reports), "reports": serialized}))
    return 0 if all(r.passed for r in reports) else 1


def cmd_repair(root: str, state_root: str, decide: Optional[list[str]] = None,
               execute=None, trust=None, adapters=None,
               fixture_name: str | None = None) -> int:
    # Re-discover first: the machine, not the journal, is the source of truth.
    return cmd_apply(root, state_root, resume=True, dry_run=False,
                     decide=decide, execute=execute, trust=trust, adapters=adapters,
                     fixture_name=fixture_name)


def cmd_history(state_root: str) -> int:
    from src.executor.journal import Journal
    j = Journal(state_root)
    print(_json(j.load()))
    return 0


def cmd_health(execute_argv=None) -> int:
    """Run read-only package integrity checks; never auto-repair or remove packages."""
    from src.evolution.tools.package_health import assess_package_health

    def run(argv):
        if execute_argv is not None:
            return execute_argv(argv)
        try:
            result = subprocess.run(
                list(argv), check=False, capture_output=True, text=True,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=120,
            )
            return result.returncode, result.stdout, result.stderr
        except (OSError, subprocess.TimeoutExpired) as exc:
            return (127 if isinstance(exc, OSError) else 124), "", str(exc)

    report = assess_package_health(run)
    print(_json(report.to_dict()))
    return 0 if report.healthy else 1


def _rescue_evidence_path(evidence_path: str | None, fixture_name: str | None):
    """Resolve captured rescue evidence to a file, without touching the host."""
    if evidence_path:
        return Path(evidence_path), f"file:{evidence_path}"
    if fixture_name:
        specific = FIXTURES_ROOT / "rescue" / f"{fixture_name}.json"
        path = specific if specific.is_file() else RESCUE_FIXTURE_EVIDENCE
        return path, f"fixture:{fixture_name}"
    return None, "none"


def _rescue_lock_path(value: Any, base: Path) -> Path:
    """Resolve a captured lock path; relative paths stay inside the evidence set."""
    if not isinstance(value, str) or not value:
        raise ValueError("lock_path and proc_root must be non-empty strings")
    path = Path(value)
    return path if path.is_absolute() else base / path


def _load_rescue_evidence(evidence_path: str | None, fixture_name: str | None):
    """Load captured probes and observations; never synthesize a clean result."""
    from src.evolution.tools.arch_rescue import ArchRescueProbe

    path, source = _rescue_evidence_path(evidence_path, fixture_name)
    payload: dict[str, Any] = {}
    errors: list[str] = []
    if path is None:
        errors.append("no captured rescue evidence supplied")
    else:
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("top level must be a JSON object")
            payload = loaded
        except (OSError, ValueError, TypeError) as exc:
            errors.append(f"cannot read captured rescue evidence: {exc}")

    probes = {}
    raw_probes = payload.get("probes", {})
    if isinstance(raw_probes, dict):
        for key, item in raw_probes.items():
            name = str(key)
            if not isinstance(item, dict):
                errors.append(f"invalid captured probe '{name}': expected an object")
                continue
            code = item.get("return_code")
            command = item.get("command", ())
            if code is not None and (isinstance(code, bool) or not isinstance(code, int)):
                errors.append(f"invalid captured probe '{name}': return_code must be an integer")
                continue
            if not isinstance(command, (list, tuple)):
                errors.append(f"invalid captured probe '{name}': command must be a list")
                continue
            probes[name] = ArchRescueProbe(
                name=str(item.get("name", name)),
                command=tuple(str(part) for part in command),
                return_code=code,
                output=str(item.get("output", "")),
                timed_out=bool(item.get("timed_out", False)),
            )
    elif raw_probes:
        errors.append("'probes' must be a JSON object")

    observed: dict[str, Any] = {}
    raw_observed = payload.get("observations", payload.get("observed", {}))
    if isinstance(raw_observed, dict):
        observed.update({str(key): value for key, value in raw_observed.items()})
    elif raw_observed:
        errors.append("'observations' must be a JSON object")
    for key in RESCUE_OBSERVATIONS:
        if key in payload and key not in observed:
            observed[key] = payload[key]
    return path, source, payload, probes, observed, errors


def cmd_rescue(evidence_path: str | None = None, *, fixture_name: str | None = None,
               root: str | None = None) -> int:
    """Assess captured Arch rescue evidence read-only; never run a command."""
    from src.evolution.tools.arch_rescue import (
        assess_arch_rescue,
        assess_pacman_lock,
        observe_arch_rescue_root,
    )

    path, source, payload, probes, observed, errors = _load_rescue_evidence(
        evidence_path, fixture_name,
    )
    loaded = bool(payload)
    if fixture_name and root is None:
        root = str(fixture_root(fixture_name))
    root_observation = None
    if loaded and (fixture_name or root):
        # Fixture trees and explicit roots are captures, so observation is deterministic.
        root_observation = observe_arch_rescue_root(root or DEFAULT_ROOT)
        observed.setdefault("boot-artifacts", root_observation)

    lock_detail = None
    if loaded:
        captured_lock = payload.get("lock")
        base = path.parent if path is not None else FIXTURES_ROOT / "rescue"
        if isinstance(captured_lock, dict) and (
            "lock_path" in captured_lock or "proc_root" in captured_lock
        ):
            try:
                lock_path = _rescue_lock_path(captured_lock.get("lock_path"), base)
                proc_root = _rescue_lock_path(captured_lock.get("proc_root"), base)
            except ValueError as exc:
                errors.append(f"invalid captured lock paths: {exc}")
            else:
                try:
                    lock_detail = assess_pacman_lock(lock_path, proc_root)
                except OSError as exc:
                    errors.append(f"cannot assess captured lock: {exc}")
        elif isinstance(captured_lock, dict) and "state" in captured_lock:
            observed.setdefault("lock_state", captured_lock["state"])
        elif fixture_name:
            fixture_path = Path(root or DEFAULT_ROOT)
            try:
                lock_detail = assess_pacman_lock(
                    fixture_path / "var/lib/pacman/db.lck", fixture_path / "proc",
                )
            except OSError as exc:
                errors.append(f"cannot assess fixture lock: {exc}")
        if lock_detail is not None:
            observed.setdefault("lock_state", lock_detail.state)

    report = assess_arch_rescue(probes, observed=observed)
    result = {
        "mode": "rescue",
        "source": source,
        "evidence_loaded": loaded,
        "errors": errors,
        "observed": observed,
        "root_observation": root_observation,
        "lock": lock_detail.to_dict() if lock_detail is not None else None,
        "policy": "read-only; captured evidence never authorizes lock deletion or repair",
    }
    result.update(report.to_dict())
    print(_json(result))
    return 0 if report.healthy else 1


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="sunshine-evolve", description="Sunshine Evolution Engine")
    ap.add_argument("--root", default=None, help="filesystem root for discovery (testing)")
    ap.add_argument("--fixture", metavar="NAME",
                    help="use an offline fixture root and injected command executor")
    ap.add_argument("--state-root", default=str(STATE_ROOT), help="Sunshine state directory")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--plan", action="store_true")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--verify", action="store_true")
    g.add_argument("--repair", action="store_true")
    g.add_argument("--history", action="store_true")
    g.add_argument("--health", action="store_true",
                   help="read-only pacman database and installed-file health assessment")
    g.add_argument("--rescue", action="store_true",
                   help="read-only Arch rescue assessment from captured evidence")
    ap.add_argument("--rescue-evidence", "--evidence", dest="rescue_evidence", metavar="PATH",
                    help="JSON file of captured Arch rescue probes and observations")
    ap.add_argument("--unverified", action="store_true",
                    help="with --check/--plan/--verify/--history: look only, without Stage A trust data (cannot be applied)")
    ap.add_argument("--resume", action="store_true", help="with --apply: resume from journal after re-discovery")
    ap.add_argument("--dry-run", action="store_true", help="with --apply: simulate without changes")
    ap.add_argument("--decide", action="append", default=[], metavar="ID=VALUE",
                    help="answer a decision, e.g. --decide desktop-profile=hyprland")
    ap.add_argument("--trust-index", metavar="PATH",
                    help="signed Stage A repository index (production bootstrap input)")
    ap.add_argument("--trust-policy", metavar="PATH",
                    help="JSON trust policy containing pinned_roots and protocol limits")
    ap.add_argument("--trust-keyring", metavar="PATH",
                    help="dedicated GPG keyring used to verify Stage A signatures")
    ap.add_argument("--trust-report", metavar="PATH",
                    help="Stage A report written by the Rust bootstrap (with --trust-receipt)")
    ap.add_argument("--trust-receipt", metavar="PATH",
                    help="signed handoff receipt verified by Core before transformation")
    ap.add_argument("--adapter-dir", metavar="PATH",
                    help="directory of signed Rust adapter manifests to allow for this run")
    ap.add_argument("--adapter-artifact-root", metavar="PATH",
                    help="directory containing adapter binaries (default: Stage A index/report directory)")
    a = ap.parse_args(argv)
    root = a.root or DEFAULT_ROOT
    execute = None
    if a.fixture:
        if a.root is not None:
            print("--fixture and --root are mutually exclusive", file=sys.stderr)
            return 2
        if a.state_root == str(STATE_ROOT) and a.apply:
            print("refusing to run a fixture apply against the live state root; "
                  "pass an explicit --state-root sandbox", file=sys.stderr)
            return 2
        try:
            root = str(fixture_root(a.fixture))
            sandbox = None
            if a.apply and not a.dry_run:
                sandbox = a.state_root
            elif a.verify and applied_fixture(a.state_root, a.fixture):
                # After a fixture apply, verification must probe the migrated
                # state root. The pristine source tree would hide regressions.
                root = a.state_root
                sandbox = a.state_root
            elif a.repair and applied_fixture(a.state_root, a.fixture):
                sandbox = a.state_root
            # Dry-run and read-only commands must not create sandbox side effects.
            execute = fixture_executor(a.fixture, sandbox)
        except (ValueError, FileNotFoundError) as exc:
            print(str(exc), file=sys.stderr)
            return 2

    read_only = a.health or a.rescue
    # Looking is not transforming. With the explicit --unverified flag, --check, --plan, --verify and --history run without Stage A
    # data (and say so). The default stays fail-closed, and --apply and --repair always require verified trust.
    inspect = a.unverified and (a.check or a.plan or a.verify or a.history)
    trust_given = bool(a.trust_index or a.trust_report or a.trust_receipt)
    try:
        trust = None if read_only or (inspect and not trust_given) else _stage_a(a, execute)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Stage A configuration error: {exc}", file=sys.stderr)
        return 3
    if inspect and trust is None and not a.fixture:
        print("note: the target is not verified (no Stage A data): this is for review only and cannot be applied", file=sys.stderr)
    if trust is None and not a.fixture and not read_only and not inspect:
        print(
            "Stage A trust verification is mandatory outside offline fixture mode; "
            "provide --trust-index or a verified --trust-report/--trust-receipt pair",
            file=sys.stderr,
        )
        return 3
    if trust is not None and not trust.passed:
        print("Stage A trust verification failed:\n" + _json(trust.to_dict()), file=sys.stderr)
        return 3

    try:
        adapters = None if read_only or inspect else _adapter_registry(a, trust)
    except (OSError, ValueError) as exc:
        print(f"Adapter configuration error: {exc}", file=sys.stderr)
        return 3

    if a.history:
        return cmd_history(a.state_root)
    if a.health:
        health_executor = (lambda argv: execute(shlex.join(argv))) if execute else None
        return cmd_health(health_executor)
    if a.rescue:
        return cmd_rescue(a.rescue_evidence, fixture_name=a.fixture, root=a.root)
    if a.check:
        return cmd_check(root, execute, trust)
    if a.plan:
        return cmd_plan(root, execute, trust, a.decide)
    if a.verify:
        return cmd_verify(root, execute, trust, a.state_root)
    if a.apply:
        return cmd_apply(root, a.state_root, a.resume, a.dry_run, a.decide, execute,
                         trust, adapters, a.fixture)
    if a.repair:
        return cmd_repair(root, a.state_root, a.decide, execute, trust, adapters, a.fixture)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
