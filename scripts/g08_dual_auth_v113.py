#!/usr/bin/env python3
"""VolatiAI G08: dual-auth, read-only deployment verification."""

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from release_authority_v109 import source_manifest
from verify_cloudflare_deployment_v11 import verify_deployment

OUTPUT = ROOT / ".volatiai-acceptance" / "g08"

ACCOUNT = os.getenv(
    "CLOUDFLARE_ACCOUNT_ID",
    "79ba1829ed66ef2a9aac49c430e11df1",
)

WORKER = os.getenv(
    "VOLATIAI_WORKER_NAME",
    "sector-slow",
)

UUID = re.compile(
    r"^[0-9a-fA-F]{8}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{12}$"
)

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def blocked(reason, **extra):
    return {
        "status": "BLOCKED",
        "verified": False,
        "reason": reason,
        **extra,
    }

def fetch_api(account, worker, token):
    url = (
        "https://api.cloudflare.com/client/v4/accounts/"
        + account
        + "/workers/scripts/"
        + urllib.parse.quote(worker, safe="")
        + "/deployments?per_page=10"
    )

    request = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )

    with urllib.request.urlopen(
        request,
        timeout=15,
    ) as response:
        return json.load(response)

def discover_api(response):
    if not isinstance(response, dict):
        return blocked("Malformed API response")

    if response.get("success") is not True:
        return blocked("Cloudflare API rejected request")

    result = response.get("result")

    if not isinstance(result, dict):
        return blocked("Missing deployment result")

    deployments = result.get("deployments")

    if not isinstance(deployments, list) or not deployments:
        return blocked("No deployment records")

    # Cloudflare documents the first record as active.
    active = deployments[0]

    if not isinstance(active, dict):
        return blocked("Malformed active deployment")

    deployment_id = active.get("id")
    versions = active.get("versions")

    if not isinstance(deployment_id, str):
        return blocked("Missing deployment ID")

    if not UUID.fullmatch(deployment_id):
        return blocked("Invalid deployment ID")

    if not isinstance(versions, list) or not versions:
        return blocked("Missing active versions")

    normalized = []

    for item in versions:
        if not isinstance(item, dict):
            return blocked("Malformed version record")

        version_id = item.get("version_id")
        percentage = item.get("percentage")

        if not isinstance(version_id, str):
            return blocked("Missing version ID")

        if not UUID.fullmatch(version_id):
            return blocked("Invalid version ID")

        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not 0 < percentage <= 100
        ):
            return blocked("Invalid traffic percentage")

        normalized.append({
            "versionId": version_id,
            "percentage": percentage,
        })

    total = sum(
        item["percentage"]
        for item in normalized
    )

    if abs(total - 100) > 0.01:
        return blocked("Traffic allocation does not total 100%")

    return {
        "status": "PASS",
        "verified": True,
        "deploymentId": deployment_id,
        "versions": normalized,
        "createdOn": active.get("created_on"),
        "scope": "authenticated-cloudflare-deployment-metadata",
    }

def discover_wrangler(worker):
    command = [
        "npx",
        "--no-install",
        "wrangler",
        "deployments",
        "list",
        "--name",
        worker,
    ]

    env = dict(os.environ)

    # Prefer the existing OAuth session when no API token
    # is configured. Never read Wrangler credential files.
    env.pop("CLOUDFLARE_API_TOKEN", None)

    try:
        process = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
        )
    except (
        OSError,
        subprocess.TimeoutExpired,
    ):
        return blocked("Wrangler authentication query failed")

    if process.returncode != 0:
        return blocked("Wrangler deployment query failed")

    output = process.stdout

    # Human-readable output is discovery evidence only.
    # Never invent deployment IDs from version IDs.
    versions = re.findall(
        r"\(\s*([0-9]+(?:\.[0-9]+)?)%\s*\)\s*"
        r"([0-9a-fA-F-]{36})",
        output,
    )

    discovered = [
        {
            "versionId": version,
            "percentage": float(percent),
        }
        for percent, version in versions
        if UUID.fullmatch(version)
    ]

    return blocked(
        "Wrangler OAuth discovery succeeded, but "
        "structured deployment ID verification is unavailable",
        authenticationVerified=True,
        discoveredVersions=discovered,
        scope="wrangler-oauth-discovery",
    )

def verify_runtime(worker, expected_source):
    url = (
        "https://"
        + worker
        + ".fourieranalys.workers.dev/"
        + ".well-known/volatiai-build.json"
    )

    try:
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json"},
            method="GET",
        )

        with urllib.request.urlopen(
            request,
            timeout=15,
        ) as response:
            data = json.load(response)

    except (
        OSError,
        ValueError,
        TimeoutError,
    ):
        return blocked("Runtime attestation unavailable")

    if not isinstance(data, dict):
        return blocked("Malformed runtime attestation")

    if data.get("workerName") != worker:
        return blocked("Runtime Worker identity mismatch")

    if data.get("sourceDigest") != expected_source:
        return blocked(
            "Runtime source differs from current local source",
            runtimeSourceDigest=data.get("sourceDigest"),
        )

    return {
        "status": "PASS",
        "verified": True,
        "sourceDigest": expected_source,
        "workerName": worker,
        "scope": "public-runtime-source-claim",
        "cryptographicRuntimeIdentityVerified": False,
    }

def reconcile():
    manifest = source_manifest()
    source = manifest["sourceDigest"]

    if not re.fullmatch(r"[a-fA-F0-9]{32}", ACCOUNT):
        return blocked("Invalid account ID")

    if not re.fullmatch(r"[a-z0-9_][a-z0-9_-]*", WORKER):
        return blocked("Invalid Worker name")

    token = os.getenv("CLOUDFLARE_API_TOKEN", "")

    if token:
        try:
            response = fetch_api(
                ACCOUNT,
                WORKER,
                token,
            )
            deployment = discover_api(response)
            auth_mode = "api-token"
        except (
            urllib.error.URLError,
            ValueError,
            TimeoutError,
        ):
            deployment = blocked(
                "Authenticated Cloudflare API query failed"
            )
            auth_mode = "api-token"
    else:
        deployment = discover_wrangler(WORKER)
        auth_mode = "wrangler-oauth"

    expected_deployment = os.getenv(
        "VOLATIAI_EXPECTED_DEPLOYMENT_ID", ""
    )

    expected_version = os.getenv(
        "VOLATIAI_EXPECTED_VERSION_ID", ""
    )

    expected = {
        "deploymentId": expected_deployment,
        "versionId": expected_version,
    }

    identity_verified = False

    if deployment.get("verified") is True:
        identity_verified = (
            bool(expected_deployment)
            and bool(expected_version)
            and deployment["deploymentId"]
            == expected_deployment
            and any(
                item["versionId"] == expected_version
                and item["percentage"] > 0
                for item in deployment["versions"]
            )
        )

    runtime = verify_runtime(
        WORKER,
        source,
    )

    source_after = source_manifest()["sourceDigest"]

    stable = source_after == source

    # A public runtime claim alone is not a cryptographic
    # deployment-to-source attestation.
    verified = (
        deployment.get("verified") is True
        and identity_verified
        and stable
        and runtime.get("verified") is True
    )

    return {
        "schemaVersion": "volatiai-g08-dual-auth-v113",
        "status": "PASS" if verified else "BLOCKED",
        "verified": verified,
        "authenticationMode": auth_mode,
        "accountId": ACCOUNT,
        "workerName": WORKER,
        "sourceDigest": source,
        "sourceStable": stable,
        "deployment": deployment,
        "expectedIdentityConfigured": bool(
            expected_deployment and expected_version
        ),
        "expectedIdentityMatches": identity_verified,
        "runtime": runtime,
        "runtimeCryptographicallyBound": False,
        "releaseApproved": False,
    }

def publish(report):
    OUTPUT.mkdir(parents=True, exist_ok=True)

    payload = canonical(report)
    identifier = sha256(payload)

    destination = OUTPUT / (identifier + ".json")

    if destination.exists():
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Existing evidence integrity mismatch"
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

    if sha256(destination.read_bytes()) != identifier:
        raise RuntimeError("Evidence verification failed")

    return identifier, destination

def main():
    report = reconcile()

    identifier, path = publish(report)

    print(json.dumps({
        **report,
        "evidenceDigest": identifier,
        "evidencePath": str(path.relative_to(ROOT)),
        "evidenceIntegrityVerified": True,
    }, indent=2))

    return 0 if report["verified"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
