"""Demo traffic for the claims-status app (used by inject-fault.yml and docs/demo-script.md).

  normal         customers looking up their own claims (known, unknown and mistyped references)
  partner-burst  a partner integration bulk-checking claims, including ones migrated from the legacy platform
"""

from __future__ import annotations

import argparse
import random
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

CURRENT = [f"C-{n}" for n in range(1001, 1011)]
LEGACY = [f"LC-{n}" for n in range(2001, 2005)]


def pick(profile: str) -> str:
    roll = random.random()
    if profile == "partner-burst":
        return random.choice(LEGACY) if roll < 0.35 else random.choice(CURRENT)
    if roll < 0.9:
        return random.choice(CURRENT)
    return random.choice(["C-9999", "C-12", "c-1003"])


def call(base: str, claim: str) -> int:
    request = urllib.request.Request(f"{base}/api/claims/{claim}/status", headers={"User-Agent": "sdlc-demo-traffic"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except Exception:  # noqa: BLE001 - network failures are counted, not raised
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True, help="https://<app fqdn>")
    parser.add_argument("--profile", choices=["normal", "partner-burst"], default="normal")
    parser.add_argument("--requests", type=int, default=240)
    parser.add_argument("--seconds", type=int, default=120, help="spread the traffic over this many seconds")
    args = parser.parse_args()

    base = args.base.rstrip("/")
    delay = args.seconds / max(args.requests, 1)
    results: Counter[int] = Counter()
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = []
        for _ in range(args.requests):
            futures.append(pool.submit(call, base, pick(args.profile)))
            time.sleep(delay)
        for future in futures:
            results[future.result()] += 1
    total = sum(results.values())
    print(f"{args.profile}: {total} requests -> " + ", ".join(f"{code}: {n}" for code, n in sorted(results.items())))
    print(f"5xx rate: {sum(n for c, n in results.items() if c >= 500) / max(total, 1):.1%}")


if __name__ == "__main__":
    main()
