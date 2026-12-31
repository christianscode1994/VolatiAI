#!/usr/bin/env python3
"""VolatiAI v11.3 structured Cloudflare fleet attestation."""

import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

ACCOUNT_ID = "79ba1829ed66ef2a9aac49c430e11df1"

CAS = (
    ROOT / ".volatiai-acceptance"
    / "cloudflare-fleet-v113"
)

UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-"
    r"[0-9a-f]{4}-[0-9a-f]{4}-"
    r"[0-9a-f]{12}$",
    re.I,
)

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def discover_workers():
    workers = {}

    for config in sorted(
        (ROOT / "workers").glob("*/wrangler.toml")
    ):
        text = config.read_text(encoding="utf-8")

        match = re.search(
            r'^name\s*=\s*"([^"]+)"',
            text,
            re.MULTILINE,
        )

        if match:
            name = match.group(1)

            if name in workers:
                raise ValueError(
                    f"Duplicate Worker name: {name}"
                )

            workers[name] = str(
                config.relative_to(ROOT)
            )

    return workers

def run_json(command, timeout=45):
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    except (OSError, subprocess.TimeoutExpired):
        return None, "command_failed"

    if result.returncode != 0:
        return None, "nonzero_exit"

    try:
        return json.loads(result.stdout), None
    except json.JSONDecodeError:
        return None, "invalid_json"

def validate_timestamp(value):
    if not isinstance(value, str):
        return False

    try:
        parsed = datetime.datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        return parsed.tzinfo is not None

    except ValueError:
        return False

def verify_worker(deployments, versions):
    if not isinstance(deployments, list):
        return {
            "status": "BLOCKED",
            "reason": "Invalid deployment structure",
        }

    if not isinstance(versions, list):
        return {
            "status": "BLOCKED",
            "reason": "Invalid version structure",
        }

    if not deployments:
        return {
            "status": "BLOCKED",
            "reason": "No deployments",
        }

    active = deployments[0]

    if not isinstance(active, dict):
        return {
            "status": "BLOCKED",
            "reason": "Malformed active deployment",
        }

    deployment_id = active.get("id")

    if not isinstance(deployment_id, str) or not UUID.fullmatch(
        deployment_id
    ):
        return {
            "status": "FAIL",
            "reason": "Invalid deployment ID",
        }

    if not validate_timestamp(active.get("created_on")):
        return {
            "status": "FAIL",
            "reason": "Invalid deployment timestamp",
        }

    allocated = active.get("versions")

    if not isinstance(allocated, list) or not allocated:
        return {
            "status": "FAIL",
            "reason": "Missing traffic allocations",
        }

    version_index = {
        item["id"]: item
        for item in versions
        if isinstance(item, dict)
        and isinstance(item.get("id"), str)
        and UUID.fullmatch(item["id"])
    }

    allocations = []
    total = 0.0
    seen = set()

    for item in allocated:
        if not isinstance(item, dict):
            return {
                "status": "FAIL",
                "reason": "Malformed version allocation",
            }

        version_id = item.get("version_id")
        percentage = item.get("percentage")

        if (
            not isinstance(version_id, str)
            or not UUID.fullmatch(version_id)
        ):
            return {
                "status": "FAIL",
                "reason": "Invalid version ID",
            }

        if version_id in seen:
            return {
                "status": "FAIL",
                "reason": "Duplicate version allocation",
            }

        seen.add(version_id)

        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not 0 <= percentage <= 100
        ):
            return {
                "status": "FAIL",
                "reason": "Invalid traffic percentage",
            }

        if version_id not in version_index:
            return {
                "status": "BLOCKED",
                "reason": "Active version absent from version listing",
                "versionId": version_id,
            }

        total += percentage

        allocations.append({
            "versionId": version_id,
            "percentage": percentage,
            "versionNumber": version_index[
                version_id
            ].get("number"),
        })

    if abs(total - 100.0) > 0.01:
        return {
            "status": "FAIL",
            "reason": "Traffic percentages do not total 100",
            "total": total,
        }

    return {
        "status": "PASS",
        "deploymentId": deployment_id,
        "createdOn": active["created_on"],
        "allocations": allocations,
        "trafficTotal": total,
        "activeDeploymentVerified": True,
        "versionRecordsMatched": True,
        "artifactDigestVerified": False,
        "runtimeIdentityVerified": False,
    }

def persist(document):
    CAS.mkdir(parents=True, exist_ok=True)

    payload = canonical(document)
    identifier = hashlib.sha256(payload).hexdigest()

    destination = CAS / f"{identifier}.json"

    if destination.exists():
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Content-addressed evidence mismatch"
            )

        return identifier, destination

    fd, temporary = tempfile.mkstemp(
        prefix=".candidate-",
        dir=CAS,
    )

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

        os.link(temporary, destination)

    except FileExistsError:
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Conflicting evidence artifact"
            )

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    return identifier, destination

def previous_snapshot():
    if not CAS.exists():
        return None

    candidates = []

    for path in CAS.glob("*.json"):
        try:
            document = json.loads(path.read_text())

            if (
                document.get("schemaVersion")
                == "volatiai-fleet-v113"
            ):
                candidates.append(
                    (path.stat().st_mtime_ns, document)
                )

        except (OSError, ValueError):
            continue

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0])

    return candidates[-1][1]

def main():
    workers = discover_workers()

    if not workers:
        raise SystemExit("No Worker configurations found")

    previous = previous_snapshot()

    results = {}

    for name in sorted(workers):
        print("VERIFY:", name, flush=True)

        deployments, deployment_error = run_json([
            "npx",
            "wrangler",
            "deployments",
            "list",
            "--name",
            name,
            "--json",
        ])

        versions, version_error = run_json([
            "npx",
            "wrangler",
            "versions",
            "list",
            "--name",
            name,
            "--json",
        ])

        if deployment_error or version_error:
            results[name] = {
                "status": "BLOCKED",
                "deploymentError": deployment_error,
                "versionError": version_error,
            }
        else:
            results[name] = verify_worker(
                deployments,
                versions,
            )

    previous_workers = (
        previous.get("workers", {})
        if isinstance(previous, dict)
        else {}
    )

    changes = []

    for name, current in results.items():
        old = previous_workers.get(name)

        if not isinstance(old, dict):
            continue

        if (
            old.get("deploymentId")
            != current.get("deploymentId")
        ):
            changes.append({
                "worker": name,
                "previousDeployment": old.get(
                    "deploymentId"
                ),
                "currentDeployment": current.get(
                    "deploymentId"
                ),
            })

    evidence = {
        "schemaVersion": "volatiai-fleet-v113",
        "accountId": ACCOUNT_ID,
        "workerCount": len(workers),
        "workers": results,
        "deploymentChanges": changes,
        "artifactIdentityVerified": False,
        "runtimeIdentityVerified": False,
        "releaseApproved": False,
    }

    identifier, path = persist(evidence)

    passed = sum(
        item["status"] == "PASS"
        for item in results.values()
    )

    failed = sum(
        item["status"] == "FAIL"
        for item in results.values()
    )

    blocked = sum(
        item["status"] == "BLOCKED"
        for item in results.values()
    )

    summary = {
        "workers": len(workers),
        "passed": passed,
        "failed": failed,
        "blocked": blocked,
        "deploymentChanges": len(changes),
        "evidenceDigest": identifier,
        "evidencePath": str(path.relative_to(ROOT)),
        "releaseApproved": False,
    }

    print(json.dumps(summary, indent=2))

    return 0 if passed == len(workers) else 2

if __name__ == "__main__":
    sys.exit(main())
