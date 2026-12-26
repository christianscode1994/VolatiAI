import hashlib
import json
import math
import subprocess


def canonical_python(value):
    """
    Conservative JSON canonicalization.

    Rejects unsupported numeric cases rather than
    silently claiming JavaScript parity.
    """
    def validate(obj):
        if isinstance(obj, float):
            if not math.isfinite(obj):
                raise ValueError("Nonfinite number")
        elif isinstance(obj, dict):
            for v in obj.values():
                validate(v)
        elif isinstance(obj, list):
            for v in obj:
                validate(v)

    validate(value)

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def sha256(value):
    return hashlib.sha256(
        canonical_python(value).encode("utf-8")
    ).hexdigest()


def compare_with_js(value):
    """
    Executes the actual repository canonicalizer.
    """
    script = r'''
import { canonicalize } from "./workers/sector-slow/src/signing.js";

let input = "";

for await (const chunk of process.stdin) {
  input += chunk;
}

const value = JSON.parse(input);

process.stdout.write(canonicalize(value));
'''

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(value, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )

    py = canonical_python(value)
    js = result.stdout

    return {
        "match": py == js,
        "python": py,
        "javascript": js,
    }
