#!/usr/bin/env python3
"""Static validation for the Swift Apple Platform Skills repository."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REFERENCE_RE = re.compile(r"`references/([^`]+\.md)`")


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def parse_frontmatter(path: Path, errors: list[str]) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        fail(errors, f"{path.relative_to(ROOT)}: missing YAML frontmatter")
        return {}
    try:
        _, raw, _ = text.split("---", 2)
    except ValueError:
        fail(errors, f"{path.relative_to(ROOT)}: malformed YAML frontmatter")
        return {}

    data: dict[str, str] = {}
    for line in raw.strip().splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            fail(errors, f"{path.relative_to(ROOT)}: malformed frontmatter line: {line}")
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip()
    return data


def validate_skill(skill_dir: Path, errors: list[str]) -> None:
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.is_file():
        fail(errors, f"{skill_dir.relative_to(ROOT)}: missing SKILL.md")
        return

    metadata = parse_frontmatter(skill_file, errors)
    if set(metadata) != {"name", "description"}:
        fail(errors, f"{skill_file.relative_to(ROOT)}: frontmatter must contain only name and description")
    if metadata.get("name") != skill_dir.name:
        fail(errors, f"{skill_file.relative_to(ROOT)}: name must match folder")
    if not NAME_RE.fullmatch(metadata.get("name", "")):
        fail(errors, f"{skill_file.relative_to(ROOT)}: invalid skill name")
    if len(metadata.get("description", "")) < 80:
        fail(errors, f"{skill_file.relative_to(ROOT)}: description is too short for reliable triggering")

    text = skill_file.read_text(encoding="utf-8")
    if "TODO" in text:
        fail(errors, f"{skill_file.relative_to(ROOT)}: contains TODO placeholder")

    for reference in REFERENCE_RE.findall(text):
        path = skill_dir / "references" / reference
        if not path.is_file():
            fail(errors, f"{skill_file.relative_to(ROOT)}: missing referenced file references/{reference}")

    openai_yaml = skill_dir / "agents" / "openai.yaml"
    if not openai_yaml.is_file():
        fail(errors, f"{skill_dir.relative_to(ROOT)}: missing agents/openai.yaml")
    else:
        yaml_text = openai_yaml.read_text(encoding="utf-8")
        if f"${skill_dir.name}" not in yaml_text:
            fail(errors, f"{openai_yaml.relative_to(ROOT)}: default prompt must mention ${skill_dir.name}")

    references = list((skill_dir / "references").glob("*.md"))
    if not references:
        fail(errors, f"{skill_dir.relative_to(ROOT)}: expected at least one reference")
    for reference in references:
        if reference.stat().st_size < 40:
            fail(errors, f"{reference.relative_to(ROOT)}: reference is unexpectedly empty")


def validate_fences(errors: list[str]) -> None:
    for path in ROOT.rglob("*.md"):
        opened = 0
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            text = line.strip()
            if not text.startswith("```"):
                continue
            if opened and text != "```":
                fail(errors, f"{path.relative_to(ROOT)}:{number}: code block opened inside the one from line {opened}")
            opened = 0 if opened else number
        if opened:
            fail(errors, f"{path.relative_to(ROOT)}:{opened}: code block is never closed")


def validate_json(path: Path, errors: list[str]) -> object | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(errors, f"{path.relative_to(ROOT)}: invalid JSON: {exc}")
        return None


def main() -> int:
    errors: list[str] = []
    skill_dirs = sorted(path for path in SKILLS.iterdir() if path.is_dir())
    if len(skill_dirs) != 10:
        fail(errors, f"Expected 10 skills, found {len(skill_dirs)}")

    for skill_dir in skill_dirs:
        validate_skill(skill_dir, errors)

    validate_fences(errors)

    for manifest in (
        ROOT / ".codex-plugin" / "plugin.json",
        ROOT / ".claude-plugin" / "plugin.json",
        ROOT / ".claude-plugin" / "marketplace.json",
    ):
        validate_json(manifest, errors)

    cases = validate_json(ROOT / "evals" / "routing-cases.json", errors)
    known = {path.name for path in skill_dirs}
    covered: set[str] = set()
    if isinstance(cases, list):
        for index, case in enumerate(cases):
            if not isinstance(case, dict) or not case.get("prompt") or not case.get("expected"):
                fail(errors, f"evals/routing-cases.json: invalid case at index {index}")
                continue
            expected = set(case["expected"])
            unknown = expected - known
            if unknown:
                fail(errors, f"evals/routing-cases.json: unknown skills {sorted(unknown)}")
            covered.update(expected)
    if known - covered:
        fail(errors, f"Routing evals do not cover {sorted(known - covered)}")

    all_text = "\n".join(path.read_text(encoding="utf-8") for path in ROOT.rglob("*.md"))
    forbidden = {
        "Any capability requires an .entitlements file. No exceptions.": "overbroad entitlement claim",
        "Never use ObservableObject for new code.": "overbroad Observation claim",
        "[TODO:": "template placeholder",
    }
    for needle, label in forbidden.items():
        if needle in all_text:
            fail(errors, f"Content regression detected: {label}")

    concurrency_text = (
        SKILLS / "swift-data-concurrency" / "references" / "concurrency-reference.md"
    ).read_text(encoding="utf-8")
    if concurrency_text.startswith("# Core Location"):
        fail(errors, "Content regression detected: misplaced concurrency content")

    if errors:
        print(f"Validation failed with {len(errors)} error(s):")
        for error in errors:
            print(f"- {error}")
        return 1

    reference_count = len(list(SKILLS.glob("*/references/*.md")))
    print(f"Validated {len(skill_dirs)} skills, {reference_count} references, and {len(cases or [])} routing cases.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
