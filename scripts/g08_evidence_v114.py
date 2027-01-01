#!/usr/bin/env python3
"""VolatiAI V114: fail-closed deployment evidence."""

import datetime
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

OUTPUT = ROOT / ".volatiai-acceptance" / "g08-v114"

UUID = re.compile(
    r"^[0-9a-fA-F]{8}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{12}$"
)

DIGEST = re.compile(r"^[0-9a-f]{64}$")

ACCOUNT = os.getenv(
    "CLOUDFLARE_ACCOUNT_ID",
    "79ba1829ed66ef2a9aac49c430e11df1",
)

WORKER = os.getenv(
    "VOLATIAI_WORKER_NAME",
    "sector-slow",
)

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def check(name, status, detail=None):
    assert status in ("PASS", "FAIL", "BLOCKED")
    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def parse_timestamp(value):
    if not isinstance(value, str):
        return None

    try:
        timestamp = datetime.datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if timestamp.tzinfo is None:
            return None

        return timestamp.astimezone(
            datetime.timezone.utc
        )

    except ValueError:
        return None

def fetch_runtime(worker):
    url = (
        f"https://{worker}.fourieranalys.workers.dev/"
        ".well-known/volatiai-build.json"
    )

    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "VolatiAI-G08-V114",
        },
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=15,
        ) as response:

            body = response.read(65537)

            if len(body) > 65536:
                raise ValueError("Runtime response too large")

            data = json.loads(body)

            return {
                "httpStatus": response.status,
                "bodySha256": sha256(body),
                "response": data,
                "url": url,
            }

    except urllib.error.HTTPError as error:
        return {
            "error": "HTTP_ERROR",
            "httpStatus": error.code,
        }

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        ValueError,
    ) as error:
        return {
            "error": type(error).__name__,
        }

def verify_runtime(runtime, worker, source):
    data = runtime.get("response")

    if not isinstance(data, dict):
        return check(
            "runtime_attestation",
            "BLOCKED",
            runtime.get("error", "Invalid runtime response"),
        )

    if runtime.get("httpStatus") != 200:
        return check(
            "runtime_attestation",
            "FAIL",
            "Unexpected HTTP status",
        )

    if data.get("workerName") != worker:
        return check(
            "runtime_worker_identity",
            "FAIL",
            "Worker identity mismatch",
        )

    reported = data.get("sourceDigest")

    if not isinstance(reported, str):
        return check(
            "runtime_source_identity",
            "FAIL",
            "Missing runtime source digest",
        )

    if not DIGEST.fullmatch(reported):
        return check(
            "runtime_source_identity",
            "FAIL",
            "Invalid runtime source digest",
        )

    timestamp = parse_timestamp(
        data.get("buildTime")
    )

    if timestamp is None:
        return check(
            "runtime_build_timestamp",
            "FAIL",
            "Invalid build timestamp",
        )

    if timestamp > datetime.datetime.now(
        datetime.timezone.utc
    ):
        return check(
            "runtime_build_timestamp",
            "FAIL",
            "Build timestamp is in the future",
        )

    if reported != source:
        return check(
            "runtime_source_identity",
            "BLOCKED",
            {
                "localSourceDigest": source,
                "deployedSourceDigest": reported,
                "reason": "Local and deployed source differ",
            },
        )

    return check(
        "runtime_source_identity",
        "PASS",
        {
            "sourceDigest": reported,
            "buildTime": data["buildTime"],
            "scope": "public-runtime-build-claim",
        },
    )

def fetch_deployments(account, worker, token):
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

def verify_deployments(response, expected_id, expected_version):
    if not isinstance(response, dict):
        return check(
            "deployment_metadata",
            "BLOCKED",
            "Invalid API response",
        )

    if response.get("success") is not True:
        return check(
            "deployment_metadata",
            "BLOCKED",
            "Cloudflare API request unsuccessful",
        )

    result = response.get("result")

    if not isinstance(result, dict):
        return check(
            "deployment_metadata",
            "FAIL",
            "Missing deployment result",
        )

    records = result.get("deployments")

    if not isinstance(records, list) or not records:
        return check(
            "deployment_metadata",
            "BLOCKED",
            "No deployment records",
        )

    active = records[0]

    if not isinstance(active, dict):
        return check(
            "deployment_metadata",
            "FAIL",
            "Malformed active deployment",
        )

    deployment_id = active.get("id")
    versions = active.get("versions")

    if not isinstance(deployment_id, str) or not UUID.fullmatch(deployment_id):
        return check(
            "deployment_metadata",
            "FAIL",
            "Invalid deployment ID",
        )

    if not isinstance(versions, list) or not versions:
        return check(
            "deployment_metadata",
            "FAIL",
            "Missing version allocations",
        )

    normalized = []
    seen = set()

    for version in versions:
        if not isinstance(version, dict):
            return check(
                "deployment_metadata",
                "FAIL",
                "Malformed version record",
            )

        identifier = version.get("version_id")
        percentage = version.get("percentage")

        if not isinstance(identifier, str) or not UUID.fullmatch(identifier):
            return check(
                "deployment_metadata",
                "FAIL",
                "Invalid version ID",
            )

        if identifier in seen:
            return check(
                "deployment_metadata",
                "FAIL",
                "Duplicate version ID",
            )

        seen.add(identifier)

        if (
            isinstance(percentage, bool)
            or not isinstance(percentage, (int, float))
            or not 0 < percentage <= 100
        ):
            return check(
                "deployment_metadata",
                "FAIL",
                "Invalid traffic allocation",
            )

        normalized.append({
            "versionId": identifier,
            "percentage": percentage,
        })

    total = sum(
        item["percentage"]
        for item in normalized
    )

    if abs(total - 100) > 0.01:
        return check(
            "deployment_metadata",
            "FAIL",
            "Traffic allocation does not total 100%",
        )

    if not expected_id or not expected_version:
        return check(
            "deployment_metadata",
            "BLOCKED",
            {
                "reason": "Independent expected IDs missing",
                "discoveredDeploymentId": deployment_id,
                "discoveredVersions": normalized,
            },
        )

    if deployment_id != expected_id:
        return check(
            "deployment_metadata",
            "FAIL",
            "Deployment ID mismatch",
        )

    matching = [
        item
        for item in normalized
        if item["versionId"] == expected_version
    ]

    if len(matching) != 1:
        return check(
            "deployment_metadata",
            "FAIL",
            "Expected version not uniquely deployed",
        )

    return check(
        "deployment_metadata",
        "PASS",
        {
            "deploymentId": deployment_id,
            "versionId": expected_version,
            "trafficPercentage": matching[0]["percentage"],
            "scope": "authenticated-cloudflare-metadata",
        },
    )

def wrangler_discovery(worker):
    try:
        process = subprocess.run(
            [
                "npx",
                "--no-install",
                "wrangler",
                "deployments",
                "list",
                "--name",
                worker,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=45,
            env={
                key: value
                for key, value in os.environ.items()
                if key != "CLOUDFLARE_API_TOKEN"
            },
        )

    except (
        OSError,
        subprocess.TimeoutExpired,
    ):
        return check(
            "wrangler_discovery",
            "BLOCKED",
            "Wrangler query unavailable",
        )

    if process.returncode != 0:
        return check(
            "wrangler_discovery",
            "BLOCKED",
            "Wrangler query failed",
        )

    return check(
        "wrangler_discovery",
        "PASS",
        {
            "authenticatedQueryCompleted": True,
            "deploymentIdVerified": False,
            "scope": "human-readable-deployment-discovery",
        },
    )

def publish(report):
    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    payload = canonical(report)
    identifier = sha256(payload)

    destination = OUTPUT / (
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
            dir=OUTPUT,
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

    if sha256(destination.read_bytes()) != identifier:
        raise RuntimeError(
            "Evidence integrity verification failed"
        )

    return identifier, destination

def verify_artifact(identifier, expected_source):
    if not isinstance(identifier, str) or not DIGEST.fullmatch(identifier):
        return False

    path = OUTPUT / (identifier + ".json")

    try:
        payload = path.read_bytes()

        if sha256(payload) != identifier:
            return False

        report = json.loads(payload)

        return (
            isinstance(report, dict)
            and report.get("localSourceDigest") == expected_source
            and canonical(report) == payload
        )

    except (
        OSError,
        ValueError,
        TypeError,
    ):
        return False

def reconcile():
    before = source_manifest()
    source = before["sourceDigest"]

    runtime = fetch_runtime(WORKER)

    runtime_check = verify_runtime(
        runtime,
        WORKER,
        source,
    )

    token = os.getenv(
        "CLOUDFLARE_API_TOKEN",
        "",
    )

    if token:
        try:
            response = fetch_deployments(
                ACCOUNT,
                WORKER,
                token,
            )

            deployment_check = verify_deployments(
                response,
                os.getenv(
                    "VOLATIAI_EXPECTED_DEPLOYMENT_ID",
                    "",
                ),
                os.getenv(
                    "VOLATIAI_EXPECTED_VERSION_ID",
                    "",
                ),
            )

        except (
            urllib.error.URLError,
            ValueError,
            TimeoutError,
        ):
            deployment_check = check(
                "deployment_metadata",
                "BLOCKED",
                "Authenticated API query failed",
            )

        authentication_mode = "api-token"

    else:
        deployment_check = check(
            "deployment_metadata",
            "BLOCKED",
            "Structured API authentication unavailable",
        )

        authentication_mode = "wrangler-oauth"

    discovery = (
        wrangler_discovery(WORKER)
        if not token
        else check(
            "wrangler_discovery",
            "BLOCKED",
            "Not required in API-token mode",
        )
    )

    after = source_manifest()

    stable = (
        before["sourceDigest"]
        == after["sourceDigest"]
    )

    checks = [
        runtime_check,
        deployment_check,
    ]

    if not stable:
        checks.append(check(
            "source_stability",
            "FAIL",
            "Source changed during verification",
        ))

    statuses = [
        item["status"]
        for item in checks
    ]

    if "FAIL" in statuses:
        status = "FAIL"
    elif "BLOCKED" in statuses:
        status = "BLOCKED"
    else:
        status = "PASS"

    return {
        "schemaVersion": "volatiai-g08-v114",
        "status": status,
        "localSourceDigest": source,
        "localSourceFileCount": before["fileCount"],
        "sourceStable": stable,
        "workerName": WORKER,
        "accountId": ACCOUNT,
        "authenticationMode": authentication_mode,
        "runtimeEvidence": runtime,
        "checks": checks,
        "discovery": discovery,
        "deploymentMetadataVerified": (
            deployment_check["status"] == "PASS"
        ),
        "runtimeSourceClaimMatches": (
            runtime_check["status"] == "PASS"
        ),
        "cryptographicArtifactIdentityVerified": False,
        "releaseApproved": False,
    }

def main():
    report = reconcile()

    identifier, path = publish(report)

    verified = verify_artifact(
        identifier,
        report["localSourceDigest"],
    )

    print(json.dumps({
        **report,
        "evidenceDigest": identifier,
        "evidencePath": str(
            path.relative_to(ROOT)
        ),
        "evidenceIntegrityVerified": verified,
    }, indent=2))

    if not verified:
        return 1

    return 0 if report["status"] == "PASS" else 2

if __name__ == "__main__":
    raise SystemExit(main())
