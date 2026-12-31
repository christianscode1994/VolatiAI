#!/usr/bin/env python3
"""Read-only Cloudflare Worker deployment reconciliation."""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

def blocked(reason):
    return {
        "status": "BLOCKED",
        "verified": False,
        "reason": reason,
    }

def verify_deployment(
    response,
    expected_deployment,
    expected_version,
):
    if not isinstance(response, dict):
        return blocked("Invalid API response")

    if response.get("success") is not True:
        return blocked("Cloudflare API did not succeed")

    result = response.get("result")

    if not isinstance(result, dict):
        return blocked("Missing deployment result")

    deployments = result.get("deployments")

    if not isinstance(deployments, list) or not deployments:
        return blocked("No deployment records")

    # Select newest deployment by created_on when present;
    # fall back to index 0 for API responses without the field.
    active = max(
        deployments,
        key=lambda d: d.get("created_on", "") if isinstance(d, dict) else "",
    )

    if not isinstance(active, dict):
        return blocked("Malformed active deployment")

    if active.get("id") != expected_deployment:
        return blocked("Active deployment ID mismatch")

    versions = active.get("versions")

    if not isinstance(versions, list) or not versions:
        return blocked("No deployed versions")

    matches = [
        version
        for version in versions
        if isinstance(version, dict)
        and version.get("version_id") == expected_version
    ]

    if len(matches) != 1:
        return blocked("Expected version not uniquely deployed")

    percentage = matches[0].get("percentage")

    if (
        isinstance(percentage, bool)
        or not isinstance(percentage, (int, float))
        or percentage <= 0
        or percentage > 100
    ):
        return blocked("Expected version not serving normal traffic")

    return {
        "status": "PASS",
        "verified": True,
        "deploymentId": expected_deployment,
        "versionId": expected_version,
        "trafficPercentage": percentage,
        "verificationScope": "cloudflare-deployment-metadata",
        "artifactDigestVerified": False,
        "runtimeIdentityVerified": False,
    }

def main():
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    token = os.getenv("CLOUDFLARE_API_TOKEN", "")
    worker = os.getenv("VOLATIAI_WORKER_NAME", "")
    deployment = os.getenv("VOLATIAI_EXPECTED_DEPLOYMENT_ID", "")
    version = os.getenv("VOLATIAI_EXPECTED_VERSION_ID", "")

    if not all([account, token, worker, deployment, version]):
        print(json.dumps(blocked(
            "Required Cloudflare credentials or expected IDs missing"
        ), indent=2))
        return 2

    if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        print(json.dumps(blocked("Invalid account ID"), indent=2))
        return 2

    if not re.fullmatch(r"[a-z0-9_][a-z0-9_-]*", worker):
        print(json.dumps(blocked("Invalid Worker name"), indent=2))
        return 2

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

    try:
        with urllib.request.urlopen(
            request,
            timeout=15,
        ) as response:
            data = json.load(response)

    except (
        urllib.error.URLError,
        ValueError,
        TimeoutError,
    ):
        print(json.dumps(blocked(
            "Authenticated deployment query failed"
        ), indent=2))
        return 2

    result = verify_deployment(data, deployment, version)

    result["accountId"] = account
    result["workerName"] = worker

    print(json.dumps(result, indent=2))

    return 0 if result["verified"] else 2

if __name__ == "__main__":
    sys.exit(main())
