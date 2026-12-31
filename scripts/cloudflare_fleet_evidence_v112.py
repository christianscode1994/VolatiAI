#!/usr/bin/env python3
"""Read-only VolatiAI Cloudflare fleet deployment discovery."""

import hashlib
import json
import os
import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAS = ROOT / ".volatiai-acceptance" / "cloudflare-fleet-v112"

ACCOUNT_ID = "79ba1829ed66ef2a9aac49c430e11df1"

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()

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
            workers[match.group(1)] = str(
                config.relative_to(ROOT)
            )

    return workers

def query_worker(name):
    try:
        result = subprocess.run(
            [
                "npx",
                "wrangler",
                "deployments",
                "list",
                "--name",
                name,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=45,
        )

    except (OSError, subprocess.TimeoutExpired):
        return {
            "status": "BLOCKED",
            "reason": "Wrangler execution failed",
        }

    if result.returncode:
        return {
            "status": "BLOCKED",
            "reason": "Deployment query failed",
        }

    output = result.stdout

    versions = re.findall(
        r'Version\(s\):\s*\(\d+(?:\.\d+)?%\)\s*'
        r'([a-f0-9-]{36})',
        output,
    )

    if not versions:
        return {
            "status": "BLOCKED",
            "reason": "No parseable version evidence",
        }

    return {
        "status": "OBSERVED",
        "versionsFound": versions,
        "activeVersionVerified": False,
        "artifactDigestVerified": False,
    }

def save_evidence(document):
    CAS.mkdir(parents=True, exist_ok=True)

    identifier = digest(document)
    destination = CAS / f"{identifier}.json"

    if destination.exists():
        if destination.read_bytes() != canonical(document):
            raise RuntimeError("Evidence collision")
        return identifier, destination

    fd, temporary = tempfile.mkstemp(
        prefix=".candidate-",
        dir=CAS,
    )

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(document))
            stream.flush()
            os.fsync(stream.fileno())

        os.link(temporary, destination)

    except FileExistsError:
        if destination.read_bytes() != canonical(document):
            raise RuntimeError("Conflicting evidence")

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    return identifier, destination

def main():
    workers = discover_workers()

    observations = {}

    for name in workers:
        print("CHECK:", name, flush=True)
        observations[name] = query_worker(name)

    evidence = {
        "schemaVersion": "volatiai-fleet-v112",
        "accountId": ACCOUNT_ID,
        "workerCount": len(workers),
        "workers": observations,
        "deploymentIdentityVerified": False,
        "artifactIdentityVerified": False,
    }

    identifier, destination = save_evidence(evidence)

    print(json.dumps({
        "workerCount": len(workers),
        "observed": sum(
            x["status"] == "OBSERVED"
            for x in observations.values()
        ),
        "blocked": sum(
            x["status"] == "BLOCKED"
            for x in observations.values()
        ),
        "evidenceDigest": identifier,
        "evidencePath": str(destination.relative_to(ROOT)),
        "releaseApproved": False,
    }, indent=2))

if __name__ == "__main__":
    main()
