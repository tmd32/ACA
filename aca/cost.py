"""Estimate balanced compact costs using read-only local samples and verified frames."""

import itertools
import statistics

from .core import BLOCK

LANES = 4
MAX_SETUP = 10**12


def setup_cost(total, files, reads):
    """Return a per-MiB small-file penalty. No writes or persistent calibration data."""
    if len(reads) < 8 or files < 8 or total > files * BLOCK // 8:
        return 0
    # The first read includes opening, checking and closing a local file.
    # Approximate concurrent file work. This is a proxy, not a write benchmark.
    ns = min(10_000_000, max(1, int(statistics.median(reads))))
    lanes = 8 if files >= 384 else 4 if files >= 96 else 1
    return min(MAX_SETUP, ns * files * BLOCK // (total * lanes))


def sqlite_split(total):
    """Retile an uneven final wave of 8 MiB groups. Identical for balanced and Deep."""
    cap = 8 * BLOCK
    if total <= cap:
        return None
    wave = LANES * cap
    waves = (total + wave - 1) // wave
    # Align to every legal SQLite page width. Keep enough history per frame.
    unit = 64 * 1024
    quantum = waves * LANES * unit
    target = ((total + quantum - 1) // quantum) * unit
    if target < 3 * BLOCK or target > 7 * BLOCK:
        return None
    return target // 1024


def estimate(rows, sampled, total, setup):
    """Attach comparable serial cost estimates to bounded, already verified probes."""
    for row in rows:
        row["estimated_bytes"] = (row["bytes"] * total + sampled - 1) // sampled
        row["estimated_ns"] = (row["ns"] * total + sampled - 1) // sampled + setup * total // BLOCK


def choose(rows, overhead, *, sample=False, weight=0.10):
    """Charge bytes for a reliable inverse win, with a dead band for timing noise."""
    size, ns = ("estimated_bytes", "estimated_ns") if sample else ("bytes", "ns")
    smallest = min(rows, key=lambda r: (r[size], r[ns]))
    base = smallest[ns] + overhead

    def objective(r):
        duration = r[ns] + overhead
        # A more expensive frame must beat the smallest by at least 8% in time.
        if duration * 100 > base * 92:
            duration = max(duration, base)
        return (r[size] * (duration / base) ** weight, r[size], r[ns])

    return min(rows, key=objective)


def batch(groups):
    """Choose a combination of paired, verified row frames for one worker wave.

    Weight the slowest inverse by (n-1)/n and average work by 1/n.
    Scaling all timings by n squared keeps comparisons in integer units.
    """
    n = len(groups)
    if not 1 <= n <= LANES or any(len(pair) != 2 for pair in groups):
        raise ValueError("Expected at most four pairs of row frames")
    alternatives = []
    for picks in itertools.product(*groups):
        times = [p["ns"] for p in picks]
        alternatives.append(
            dict(
                picks=picks,
                bytes=sum(p["bytes"] for p in picks),
                ns=(n - 1) * n * max(times) + sum(times),
            )
        )
    return choose(alternatives, 0)["picks"]
