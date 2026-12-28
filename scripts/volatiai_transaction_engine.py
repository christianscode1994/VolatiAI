#!/usr/bin/env python3

import hashlib
import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path


FILES = [
    Path("workers/sector-slow/src/index.js"),
    Path("workers/sector-dense/src/index.js"),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class TransactionError(RuntimeError):
    pass


def apply_transaction(
    root,
    candidate,
    precheck,
    postcheck,
    report_path,
    fault=None,
):
    root = Path(root).resolve()
    candidate = Path(candidate).resolve()
    report_path = Path(report_path).resolve()

    report = {
        "schema": "volatiai.transaction.v8",
        "timestamp": utc_now(),
        "status": "started",
        "files": {},
        "fault": fault,
    }

    backup_dir = Path(
        tempfile.mkdtemp(prefix="volatiai-tx-backup-")
    )

    rollback_required = False

    def inject(stage):
        if fault == stage:
            raise TransactionError(f"INJECTED_{stage}")

    try:
        for relative in FILES:
            original = root / relative
            proposed = candidate / relative

            if not original.is_file():
                raise TransactionError(f"Missing original: {relative}")

            if not proposed.is_file():
                raise TransactionError(f"Missing candidate: {relative}")

            backup = backup_dir / relative
            backup.parent.mkdir(parents=True, exist_ok=True)

            shutil.copy2(original, backup)

            report["files"][str(relative)] = {
                "original_sha256": digest(original),
                "candidate_sha256": digest(proposed),
            }

        precheck(root, candidate)

        inject("before_first_replace")

        rollback_required = True

        first, second = FILES

        shutil.copy2(candidate / first, root / first)
        inject("after_slow_replace")

        shutil.copy2(candidate / second, root / second)
        inject("after_dense_replace")

        for relative in FILES:
            expected = report["files"][str(relative)]["candidate_sha256"]

            if digest(root / relative) != expected:
                raise TransactionError(
                    f"Candidate hash mismatch: {relative}"
                )

        inject("after_hash_verification")

        postcheck(root, candidate)

        inject("during_post_validation")

        report["status"] = "applied_verified"
        rollback_required = False

    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)

        if rollback_required:
            for relative in FILES:
                shutil.copy2(
                    backup_dir / relative,
                    root / relative,
                )

            if fault == "during_rollback_verification":
                report["status"] = "rollback_verification_failed"
                report["error"] = "INJECTED_ROLLBACK_VERIFICATION_FAILURE"
                raise TransactionError(report["error"])

            for relative in FILES:
                expected = report["files"][str(relative)]["original_sha256"]

                if digest(root / relative) != expected:
                    report["status"] = "rollback_verification_failed"
                    raise TransactionError(
                        f"Rollback hash mismatch: {relative}"
                    )

            report["status"] = "rolled_back_verified"

        raise

    finally:
        report_path.parent.mkdir(parents=True, exist_ok=True)

        report_path.write_text(
            json.dumps(report, indent=2) + "\n"
        )

    return report
