#!/usr/bin/env python3
"""VolatiAI V111 source-bound evidence DAG."""

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
OUTPUT = ROOT / ".volatiai-acceptance" / "v111"

sys.path.insert(0, str(SCRIPTS))

from release_authority_v109 import source_manifest

SCHEMA = "volatiai-evidence-dag-v111"

PRODUCERS = {
    "semantic": {
        "script": "semantic_acceptance_v105.py",
        "depends": [],
    },
    "runtime": {
        "script": "runtime_evidence_v106.py",
        "depends": [],
    },
    "hardening": {
        "script": "evidence_hardening_v108.py",
        "depends": [],
    },
}

REQUIRED = [
    "semantic",
    "runtime",
    "hardening",
    "baseline_comparison",
    "worker_contracts",
    "cryptographic_approval",
    "deployment_identity",
]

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

VOLATILE_KEYS = {
    "wallSeconds",
    "childUserCpuSeconds",
    "childSystemCpuSeconds",
    "candidateSeconds",
    "baselineSeconds",
    "ratio",
}

def strip_volatile(value):
    if isinstance(value, dict):
        return {k: strip_volatile(v) for k, v in value.items() if k not in VOLATILE_KEYS}
    if isinstance(value, list):
        return [strip_volatile(v) for v in value]
    return value

def order_graph(graph):
    ordered = []
    visiting = set()
    visited = set()

    def visit(name):
        if name in visiting:
            raise ValueError(
                "Dependency cycle: " + name
            )

        if name in visited:
            return

        if name not in graph:
            raise ValueError(
                "Missing dependency: " + name
            )

        visiting.add(name)

        for dependency in graph[name]["depends"]:
            visit(dependency)

        visiting.remove(name)
        visited.add(name)
        ordered.append(name)

    for name in graph:
        visit(name)

    return ordered

def run_producer(name, config):
    path = SCRIPTS / config["script"]

    if not path.is_file():
        return {
            "status": "BLOCKED",
            "reason": "Producer missing",
        }

    try:
        process = subprocess.run(
            [sys.executable, str(path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )

    except subprocess.TimeoutExpired:
        return {
            "status": "BLOCKED",
            "reason": "Producer timeout",
        }

    try:
        report = json.loads(process.stdout)
    except ValueError:
        return {
            "status": "FAIL",
            "reason": "Invalid producer JSON",
        }

    if not isinstance(report, dict):
        return {
            "status": "FAIL",
            "reason": "Invalid producer report",
        }

    status = report.get("status")

    if status not in ("PASS", "FAIL", "BLOCKED"):
        status = "BLOCKED"

    if process.returncode != 0 and status == "PASS":
        status = "FAIL"

    if status == "PASS" and report.get("approved") is not True:
        status = "BLOCKED"

    return {
        "status": status,
        "exitCode": process.returncode,
        "reportDigest": digest(strip_volatile(report)),
        "schemaVersion": report.get("schemaVersion"),
        "sourceDigest": report.get("sourceDigest"),
    }

def publish(report):
    OUTPUT.mkdir(parents=True, exist_ok=True)

    payload = canonical(report)
    identifier = hashlib.sha256(payload).hexdigest()

    destination = OUTPUT / (identifier + ".json")

    if destination.exists():
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Existing artifact integrity mismatch"
            )
    else:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=OUTPUT,
            prefix=".pending-",
            delete=False,
        ) as handle:
            temporary = pathlib.Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        try:
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    if hashlib.sha256(
        destination.read_bytes()
    ).hexdigest() != identifier:
        raise RuntimeError(
            "Published evidence digest mismatch"
        )

    return identifier, destination



def build():
    from evidence_closure_v107 import (
        build_report_from_evidence as verify_closure,
    )
    from release_authority_v109 import (
        build_report_from_evidence as verify_authority,
    )

    frozen = source_manifest()
    source_digest = frozen["sourceDigest"]

    order = order_graph(PRODUCERS)

    raw = {}
    evidence = {}

    for name in order:
        config = PRODUCERS[name]

        if any(
            evidence[d]["status"] != "PASS"
            for d in config["depends"]
        ):
            evidence[name] = {
                "status": "BLOCKED",
                "reason": "Dependency not approved",
            }
            continue

        path = SCRIPTS / config["script"]

        try:
            process = subprocess.run(
                [sys.executable, str(path)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=180,
                env={
                    **os.environ,
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
            )

            report = json.loads(process.stdout)

            if not isinstance(report, dict):
                raise ValueError("Invalid producer evidence")

            raw[name] = report

            status = report.get("status")

            if status not in (
                "PASS", "FAIL", "BLOCKED"
            ):
                status = "BLOCKED"

            if process.returncode != 0 and status == "PASS":
                status = "FAIL"

            evidence[name] = {
                "status": status,
                "exitCode": process.returncode,
                "reportDigest": digest(strip_volatile(report)),
            }

        except (
            subprocess.TimeoutExpired,
            ValueError,
            OSError,
        ) as exc:
            evidence[name] = {
                "status": "BLOCKED",
                "reason": type(exc).__name__,
            }

    closure = verify_closure(
        raw.get("semantic"),
        raw.get("runtime"),
    )

    authority = verify_authority(
        closure,
        raw.get("hardening"),
        frozen,
    )

    evidence["closure"] = {
        "status": closure.get("status", "BLOCKED"),
        "reportDigest": digest(closure),
    }

    evidence["authority"] = {
        "status": authority.get("status", "BLOCKED"),
        "reportDigest": digest(authority),
    }

    expected_g08 = os.environ.get(
        "VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST",
        "",
    )

    if not expected_g08:
        evidence["deployment_identity"] = {
            "status": "BLOCKED",
            "reason": "Expected G08 evidence digest missing",
        }
    else:
        evidence["deployment_identity"] = (
            consume_g08_evidence(
                expected_g08,
                source_digest,
            )
        )

    # --- produce previously-stubbed gates ---
    try:
        _rt_report = raw.get("runtime") if isinstance(raw, dict) else None
    except NameError:
        _rt_report = None
    if not isinstance(_rt_report, dict):
        _rt_report = evidence.get("runtime") if isinstance(evidence.get("runtime"), dict) else {}
    _rt_checks = {}
    for _c in (_rt_report.get("checks") or []):
        if isinstance(_c, dict) and _c.get("name"):
            _rt_checks[_c["name"]] = _c

    _bc = _rt_checks.get("baseline_comparison")
    if _bc:
        _det = _bc.get("detail")
        evidence["baseline_comparison"] = {
            "status": _bc.get("status", "BLOCKED"),
            "reason": _det if isinstance(_det, str) else "baseline_comparison from runtime",
        }
    else:
        evidence["baseline_comparison"] = {
            "status": "BLOCKED",
            "reason": "baseline_comparison from runtime not found",
        }

    _oc = _rt_checks.get("observation_contracts")
    if _oc:
        _det = _oc.get("detail")
        _rsn = _det.get("reason", "") if isinstance(_det, dict) else (_det if isinstance(_det, str) else "")
        evidence["worker_contracts"] = {
            "status": _oc.get("status", "BLOCKED"),
            "reason": _rsn,
        }
    else:
        evidence["worker_contracts"] = {
            "status": "BLOCKED",
            "reason": "observation_contracts not found in runtime",
        }

    try:
        from verify_signature import verify_signed as _vs
        import glob as _glob
        _snaps = sorted(
            _glob.glob(".volatiai-acceptance/**/*signed*.json", recursive=True) +
            _glob.glob(".volatiai-acceptance/**/*snapshot*.json", recursive=True) +
            _glob.glob("docs/snapshots/*.json"),
            key=os.path.getmtime, reverse=True)
        _keys = sorted(
            _glob.glob(".volatiai-acceptance/**/*.pub.pem", recursive=True) +
            _glob.glob("docs/pubkey.pem"),
            key=os.path.getmtime, reverse=True)
        if _snaps and _keys:
            _snap_obj = json.loads(pathlib.Path(_snaps[0]).read_text())
            _valid, _info = _vs(_snap_obj, pathlib.Path(_keys[0]).read_bytes())
            evidence["cryptographic_approval"] = {
                "status": "PASS" if _valid else "FAIL",
                "reason": _info if isinstance(_info, str) else "valid",
            }
        else:
            evidence["cryptographic_approval"] = {
                "status": "BLOCKED",
                "reason": "no signed snapshot+pubkey (snaps=%d, keys=%d)" % (len(_snaps), len(_keys)),
            }
    except Exception as _e:
        evidence["cryptographic_approval"] = {
            "status": "BLOCKED",
            "reason": "verifier error: %s: %s" % (type(_e).__name__, _e),
        }

    for name in REQUIRED:
        if name not in evidence:
            evidence[name] = {
                "status": "BLOCKED",
                "reason": "Independent verifier unavailable",
            }

    final = source_manifest()

    stable = (
        final["sourceDigest"]
        == source_digest
    )

    statuses = [
        item["status"]
        for item in evidence.values()
    ]

    if not stable or "FAIL" in statuses:
        status = "FAIL"
    elif "BLOCKED" in statuses:
        status = "BLOCKED"
    else:
        status = "PASS"

    return {
        "schemaVersion": "volatiai-evidence-dag-v111.5",
        "sourceDigest": source_digest,
        "sourceStable": stable,
        "executionOrder": order,
        "evidence": evidence,
        "status": status,
        "releaseApproved": False,
        "verificationScope": "mandatory-g08-evidence-dag",
    }



def main():
    report = build()

    identifier, destination = publish(report)

    print(json.dumps({
        **report,
        "artifactDigest": identifier,
        "artifactPath": str(
            destination.relative_to(ROOT)
        ),
    }, indent=2))

    return 0 if report["releaseApproved"] else 2

def consume_g08_evidence(identifier, expected_source):
    """Independently verify stored G08 evidence."""

    import hashlib
    import re

    from g08_evidence_v114 import (
        OUTPUT,
        canonical,
        verify_runtime,
    )

    if not isinstance(identifier, str):
        return {
            "status": "BLOCKED",
            "reason": "Missing G08 evidence digest",
        }

    if not re.fullmatch(r"[a-f0-9]{64}", identifier):
        return {
            "status": "FAIL",
            "reason": "Invalid G08 evidence digest",
        }

    path = OUTPUT / (identifier + ".json")

    try:
        payload = path.read_bytes()

        if hashlib.sha256(payload).hexdigest() != identifier:
            raise ValueError("Evidence digest mismatch")

        report = json.loads(payload)

        if canonical(report) != payload:
            raise ValueError("Noncanonical evidence")

        if report.get("schemaVersion") != "volatiai-g08-v114":
            raise ValueError("Unexpected evidence schema")

        if report.get("localSourceDigest") != expected_source:
            raise ValueError("Stale source identity")

        if report.get("sourceStable") is not True:
            raise ValueError("Unstable source evidence")

        worker = report.get("workerName")

        if worker != "sector-slow":
            raise ValueError("Unexpected Worker identity")

        runtime = report.get("runtimeEvidence")

        if not isinstance(runtime, dict):
            raise ValueError("Missing runtime evidence")

        runtime_result = verify_runtime(
            runtime,
            worker,
            expected_source,
        )

        if runtime_result["status"] != "PASS":
            return {
                "status": "BLOCKED",
                "reason": "Runtime source identity mismatch",
                "runtime": runtime_result,
            }

        # The current V114 artifact does not contain
        # the authenticated raw deployment API response.
        # Therefore deployment identity cannot be
        # independently reconstructed from this artifact.
        return {
            "status": "BLOCKED",
            "reason": (
                "Authenticated raw deployment metadata "
                "not available for independent verification"
            ),
            "runtime": runtime_result,
            "evidenceDigest": identifier,
        }

    except (
        OSError,
        ValueError,
        TypeError,
        AttributeError,
    ) as error:
        return {
            "status": "FAIL",
            "reason": str(error),
        }

if __name__ == "__main__":
    raise SystemExit(main())


def persist_producer_evidence(
    name,
    report,
    source_digest,
):
    """Persist and verify complete source-bound evidence."""

    import hashlib
    import tempfile

    directory = (
        ROOT
        / ".volatiai-acceptance"
        / "v111"
        / "producers"
    )

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    envelope = {
        "schemaVersion": "volatiai-producer-evidence-v111.3",
        "producer": name,
        "sourceDigest": source_digest,
        "report": report,
    }

    payload = canonical(envelope)

    identifier = hashlib.sha256(
        payload
    ).hexdigest()

    destination = directory / (
        identifier + ".json"
    )

    if destination.exists():
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Existing evidence was modified"
            )
    else:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=directory,
            prefix=".pending-",
            delete=False,
        ) as handle:
            temporary = pathlib.Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        try:
            os.replace(
                temporary,
                destination,
            )
        finally:
            temporary.unlink(
                missing_ok=True
            )

    stored = destination.read_bytes()

    if hashlib.sha256(
        stored
    ).hexdigest() != identifier:
        raise RuntimeError(
            "Evidence digest mismatch"
        )

    decoded = json.loads(
        stored.decode("utf-8")
    )

    if decoded != envelope:
        raise RuntimeError(
            "Evidence content mismatch"
        )

    return {
        "artifactDigest": identifier,
        "artifactPath": str(
            destination.relative_to(ROOT)
        ),
        "sourceDigest": source_digest,
        "verified": True,
        "verificationScope": (
            "source-bound-local-execution-envelope"
        ),
    }


def verify_producer_evidence(
    artifact_digest,
    expected_source,
):
    """Independently reopen and validate stored evidence."""

    import hashlib
    import re

    if not isinstance(artifact_digest, str):
        return False

    if not re.fullmatch(
        r"[a-f0-9]{64}",
        artifact_digest,
    ):
        return False

    path = (
        ROOT
        / ".volatiai-acceptance"
        / "v111"
        / "producers"
        / (artifact_digest + ".json")
    )

    if not path.is_file():
        return False

    try:
        payload = path.read_bytes()

        if hashlib.sha256(
            payload
        ).hexdigest() != artifact_digest:
            return False

        envelope = json.loads(
            payload.decode("utf-8")
        )

        if envelope.get("sourceDigest") != expected_source:
            return False

        if canonical(envelope) != payload:
            return False

        if not isinstance(
            envelope.get("report"),
            dict,
        ):
            return False

        return True

    except (
        OSError,
        ValueError,
        TypeError,
    ):
        return False


