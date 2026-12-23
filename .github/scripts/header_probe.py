#!/usr/bin/env python3
"""Probes a running service for baseline HTTP security headers."""
import argparse
import json
import urllib.request

REQUIRED_HEADERS = [
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Content-Security-Policy",
    "Referrer-Policy",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    result = {"url": args.url, "passed": False, "missing_headers": [], "error": ""}
    try:
        with urllib.request.urlopen(args.url, timeout=10) as resp:
            present = {k.lower() for k in resp.headers.keys()}
            missing = [h for h in REQUIRED_HEADERS if h.lower() not in present]
            result["missing_headers"] = missing
            result["passed"] = len(missing) == 0
    except Exception as e:
        result["error"] = str(e)

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
