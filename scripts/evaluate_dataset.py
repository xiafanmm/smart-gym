#!/usr/bin/env python3
"""Batch-evaluate local exercise videos listed in a manifest file."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "evaluation" / "manifest.json"
DEFAULT_OUTPUT = REPO_ROOT / "data" / "evaluation" / "results" / "latest_results.csv"
SUPPORTED_ACTION_TYPES = {"深蹲", "硬拉", "卧推", "引体向上", "二头弯举"}

sys.path.insert(0, str(BACKEND_DIR))


@dataclass
class EvalResult:
    sample_id: str
    action_type: str
    label: str
    status: str
    score: int | None
    detected_action: str
    issue_count: int
    issues: str
    metrics: str
    expected_min_score: int | None
    expected_max_score: int | None
    checks_passed: bool
    error: str


@contextmanager
def backend_working_directory():
    previous = Path.cwd()
    os.chdir(BACKEND_DIR)
    try:
        yield
    finally:
        os.chdir(previous)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate Smart Gym videos from a JSON manifest.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="Path to evaluation manifest JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="CSV output path.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate manifest shape without running video processing.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if manifest videos are missing.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Only evaluate the first N items. 0 means no limit.",
    )
    return parser.parse_args()


def load_manifest(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Manifest not found: {path}. Copy data/evaluation/manifest.example.json "
            "to data/evaluation/manifest.json and edit it for your local videos."
        )

    with path.open("r", encoding="utf-8") as f:
        payload = json.load(f)

    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("Manifest must contain an 'items' list.")

    return items


def validate_item(item: dict[str, Any], manifest_dir: Path) -> tuple[bool, list[str]]:
    errors = []
    for field in ("id", "video_path", "action_type", "label"):
        if not item.get(field):
            errors.append(f"missing required field '{field}'")

    action_type = item.get("action_type")
    if action_type and action_type not in SUPPORTED_ACTION_TYPES:
        supported = ", ".join(sorted(SUPPORTED_ACTION_TYPES))
        errors.append(f"unsupported action_type '{action_type}', expected one of: {supported}")

    video_path = resolve_video_path(item, manifest_dir)
    if not video_path.exists():
        errors.append(f"video not found: {video_path}")

    expected_min_score = item.get("expected_min_score")
    if expected_min_score is not None and not isinstance(expected_min_score, int):
        errors.append("expected_min_score must be an integer when provided")

    expected_max_score = item.get("expected_max_score")
    if expected_max_score is not None and not isinstance(expected_max_score, int):
        errors.append("expected_max_score must be an integer when provided")

    if (
        isinstance(expected_min_score, int)
        and isinstance(expected_max_score, int)
        and expected_min_score > expected_max_score
    ):
        errors.append("expected_min_score cannot be greater than expected_max_score")

    for field in ("expected_issue_keywords", "forbidden_issue_keywords"):
        value = item.get(field, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            errors.append(f"{field} must be a list of strings")

    return not errors, errors


def resolve_video_path(item: dict[str, Any], manifest_dir: Path) -> Path:
    video_path = Path(item.get("video_path", ""))
    if video_path.is_absolute():
        return video_path
    return (manifest_dir / video_path).resolve()


def run_dry_run(items: list[dict[str, Any]], manifest_path: Path, *, strict: bool) -> int:
    manifest_dir = manifest_path.parent
    failures = 0

    for item in items:
        ok, errors = validate_item(item, manifest_dir)
        sample_id = item.get("id", "<missing-id>")
        if ok:
            print(f"[ok] {sample_id}")
        else:
            print(f"[warn] {sample_id}: {'; '.join(errors)}")
            if strict or any(not error.startswith("video not found") for error in errors):
                failures += 1

    print(f"Checked {len(items)} manifest item(s).")
    if failures:
        print(f"{failures} item(s) failed validation.")
        return 1
    return 0


def load_backend_services():
    from services.evaluation_strategies import evaluate_action
    from services.pose_service import process_video_and_extract_poses

    return process_video_and_extract_poses, evaluate_action


def evaluate_item(
    item: dict[str, Any],
    manifest_dir: Path,
    *,
    process_video_and_extract_poses,
    evaluate_action,
) -> EvalResult:
    sample_id = item["id"]
    action_type = item["action_type"]
    label = item["label"]
    expected_min_score = item.get("expected_min_score")
    expected_max_score = item.get("expected_max_score")

    try:
        video_path = resolve_video_path(item, manifest_dir)
        poses = process_video_and_extract_poses(str(video_path))
        score, issues, metrics, detected_action = evaluate_action(
            poses,
            action_type=action_type,
        )
        checks_passed = check_expectations(item, score, issues)
        return EvalResult(
            sample_id=sample_id,
            action_type=action_type,
            label=label,
            status="ok",
            score=score,
            detected_action=detected_action,
            issue_count=len(issues),
            issues=json.dumps(issues, ensure_ascii=False),
            metrics=json.dumps(metrics, ensure_ascii=False),
            expected_min_score=expected_min_score,
            expected_max_score=expected_max_score,
            checks_passed=checks_passed,
            error="",
        )
    except Exception as exc:
        return EvalResult(
            sample_id=sample_id,
            action_type=action_type,
            label=label,
            status="error",
            score=None,
            detected_action="",
            issue_count=0,
            issues="[]",
            metrics="[]",
            expected_min_score=expected_min_score,
            expected_max_score=expected_max_score,
            checks_passed=False,
            error=str(exc),
        )


def check_expectations(item: dict[str, Any], score: int, issues: list[dict[str, Any]]) -> bool:
    issue_text = "\n".join(issue.get("issue", "") for issue in issues)
    expected_min_score = item.get("expected_min_score")
    if expected_min_score is not None and score < expected_min_score:
        return False

    expected_max_score = item.get("expected_max_score")
    if expected_max_score is not None and score > expected_max_score:
        return False

    for keyword in item.get("expected_issue_keywords", []):
        if keyword not in issue_text:
            return False

    for keyword in item.get("forbidden_issue_keywords", []):
        if keyword in issue_text:
            return False

    return True


def write_csv(results: list[EvalResult], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sample_id",
                "action_type",
                "label",
                "status",
                "score",
                "detected_action",
                "issue_count",
                "issues",
                "metrics",
                "expected_min_score",
                "expected_max_score",
                "checks_passed",
                "error",
            ],
        )
        writer.writeheader()
        for result in results:
            writer.writerow(result.__dict__)


def print_summary(results: list[EvalResult]) -> None:
    grouped: dict[tuple[str, str], list[EvalResult]] = defaultdict(list)
    for result in results:
        grouped[(result.action_type, result.label)].append(result)

    print()
    print("| Action | Label | Samples | Avg Score | Passed | Errors | Avg Issues |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for (action_type, label), rows in sorted(grouped.items()):
        scored = [row.score for row in rows if row.score is not None]
        avg_score = f"{mean(scored):.1f}" if scored else "-"
        passed = sum(1 for row in rows if row.checks_passed)
        errors = sum(1 for row in rows if row.status == "error")
        avg_issues = mean(row.issue_count for row in rows) if rows else 0
        print(
            f"| {action_type} | {label} | {len(rows)} | {avg_score} | "
            f"{passed} | {errors} | {avg_issues:.1f} |"
        )


def main() -> int:
    args = parse_args()
    manifest_path = args.manifest.resolve()
    items = load_manifest(manifest_path)

    if args.limit > 0:
        items = items[: args.limit]

    if args.dry_run:
        return run_dry_run(items, manifest_path, strict=args.strict)

    manifest_dir = manifest_path.parent
    missing = [
        item.get("id", "<missing-id>")
        for item in items
        if not resolve_video_path(item, manifest_dir).exists()
    ]
    if missing:
        print(f"Missing videos for sample(s): {', '.join(missing)}")
        print("Run with --dry-run to validate manifest shape without processing videos.")
        return 1

    with backend_working_directory():
        process_video_and_extract_poses, evaluate_action = load_backend_services()
        results = [
            evaluate_item(
                item,
                manifest_dir,
                process_video_and_extract_poses=process_video_and_extract_poses,
                evaluate_action=evaluate_action,
            )
            for item in items
        ]

    write_csv(results, args.output.resolve())
    print_summary(results)
    print()
    print(f"Wrote CSV: {args.output.resolve()}")

    return 1 if any(not result.checks_passed for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
