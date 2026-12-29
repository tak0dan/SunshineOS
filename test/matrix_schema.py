"""Validate offline install-matrix input before it reaches VM or shell code."""

import json
import pathlib
import re

from generate_install_matrix import OPTIONS, validate as classify_case


def load_cases(path: pathlib.Path) -> list[dict]:
    required = set(OPTIONS) | {"id", "moons", "expected"}
    allowed = required | {"reason", "tier"}
    cases, seen_ids = [], set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"line {line_number}: invalid JSON: {error.msg}") from error
        if not isinstance(case, dict):
            raise ValueError(f"line {line_number}: each case must be a JSON object")
        missing, extra = required - case.keys(), case.keys() - allowed
        if missing or extra:
            raise ValueError(
                f"line {line_number}: missing fields {sorted(missing)}; unexpected fields {sorted(extra)}"
            )
        case_id = case["id"]
        if not isinstance(case_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}", case_id):
            raise ValueError(f"line {line_number}: invalid case id {case_id!r}")
        if case_id in seen_ids:
            raise ValueError(f"line {line_number}: duplicate case id {case_id!r}")
        seen_ids.add(case_id)
        inputs = {name: case[name] for name in (*OPTIONS, "moons")}
        try:
            expected = classify_case(inputs)
        except (KeyError, ValueError) as error:
            raise ValueError(f"line {line_number}: {error}") from error
        if case["expected"] != expected["expected"] or case.get("reason") != expected.get("reason"):
            raise ValueError(f"line {line_number}: expected outcome/reason does not match the case inputs")
        cases.append(case)
    if not cases:
        raise ValueError("matrix contains no cases")
    return cases
