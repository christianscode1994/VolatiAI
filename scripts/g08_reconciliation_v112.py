#!/usr/bin/env python3
"""Read-only authenticated Cloudflare deployment reconciliation."""

import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from release_authority_v109 import source_manifest
from verify_cloudflare_deployment_v11 import verify_deployment

OUTPUT = ROOT / ".volatiai-acceptance" / "g08"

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

def blocked(reason):
    return {
        "status": "BLOCKED",
        "verified": False,
        "reason": reason,
    }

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

def reconcile():
    manifest = source_manifest()

    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    worker = os.getenv("VOLATIAI_WORKER_NAME", "")
    token = os.getenv("CLOUDFLARE_API_TOKEN", "")

    expected_deployment = os.getenv(
        "VOLATIAI_EXPECTED_DEPLOYMENT_ID", ""
    )

    expected_version = os.getenv(
        "VOLATIAI_EXPECTED_VERSION_ID", ""
    )

    if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        return blocked("Invalid Cloudflare account ID")

    if not re.fullmatch(
        r"[a-z0-9_][a-z0-9_-]*", worker
    ):
        return blocked("Invalid Worker name")

    if not token:
        return blocked(
            "Cloudflare API token missing; "
            "Wrangler OAuth is not an API token"
        )

    if not expected_deployment or not expected_version:
        return blocked(
            "Expected deployment/version IDs missing"
        )

    try:
        response = fetch_deployments(
            account,
            worker,
            token,
        )

    except (
        urllib.error.URLError,
        ValueError,
        TimeoutError,
    ):
        return blocked(
            "Authenticated deployment query failed"
        )

    result = verify_deployment(
        response,
        expected_deployment,
        expected_version,
    )

    if result.get("verified") is not True:
        return result

    # Deployment metadata verification does not
    # establish source or runtime identity.
    return {
        **result,
        "sourceDigest": manifest["sourceDigest"],
        "sourceBindingScope": "local-manifest-only",
        "runtimeIdentityVerified": False,
        "artifactDigestVerified": False,
        "releaseApproved": False,
    }

def main():
    report = reconcile()

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True,
    )

    payload = canonical(report)
    identifier = hashlib.sha256(
        payload
    ).hexdigest()

    path = OUTPUT / (
        identifier + ".json"
    )

    if path.exists():
        if path.read_bytes() != payload:
            raise RuntimeError(
                "Evidence artifact mismatch"
            )
    else:
        path.write_bytes(payload)

    if hashlib.sha256(
        path.read_bytes()
    ).hexdigest() != identifier:
        raise RuntimeError(
            "Stored evidence verification failed"
        )

    print(json.dumps({
        **report,
        "evidenceDigest": identifier,
        "evidencePath": str(
            path.relative_to(ROOT)
        ),
    }, indent=2))

    return 0 if report.get("verified") is True else 2

if __name__ == "__main__":
    raise SystemExit(main())
