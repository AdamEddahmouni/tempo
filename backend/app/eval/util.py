"""Small deterministic helpers shared by the W4 evaluation modules."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from math import sqrt
from typing import Any

JsonValue = Any


def canonical_json(value: JsonValue) -> str:
    """Stable JSON encoding used for hashing and comparisons."""

    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dataset_digest(payloads: Iterable[JsonValue]) -> str:
    """Hash a dataset from its canonical payloads, order-independent by id."""

    ordered = sorted(canonical_json(payload) for payload in payloads)
    return sha256_text("\n".join(ordered))


def mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def percentile(values: Sequence[float], fraction: float) -> float | None:
    """Nearest-rank percentile (no interpolation), deterministic."""

    if not values:
        return None
    from math import ceil

    ordered = sorted(values)
    rank = max(1, min(len(ordered), ceil(fraction * len(ordered))))
    return ordered[rank - 1]


def wilson_interval(successes: float, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """Wilson score interval for a binomial proportion.

    Small samples produce wide intervals; the report never upgrades them into
    significance claims.
    """

    if n <= 0:
        return None
    p = min(1.0, max(0.0, successes / n))
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    margin = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - margin), min(1.0, centre + margin)


def paired_bootstrap_ci(
    differences: Sequence[float], samples: int = 2000, seed: int = 7
) -> tuple[float, float] | None:
    """Percentile bootstrap CI for the mean paired difference.

    Deterministic given the seed. With fewer than two pairs it returns None:
    a single case cannot support an interval.
    """

    if len(differences) < 2 or samples <= 0:
        return None
    import random

    rng = random.Random(seed)
    n = len(differences)
    means: list[float] = []
    for _ in range(samples):
        draw = [differences[rng.randrange(n)] for _ in range(n)]
        means.append(sum(draw) / n)
    means.sort()
    low = means[int(0.025 * (len(means) - 1))]
    high = means[int(0.975 * (len(means) - 1))]
    return low, high


def clustered_bootstrap_interval(
    clusters: dict[str, list[tuple[float, float]]],
    samples: int = 2000,
    seed: int = 7,
) -> tuple[float, float] | None:
    """Percentile bootstrap CI that resamples whole scenarios, not stages.

    ``clusters`` maps a scenario id to its (numerator, denominator)
    observations. Stages inside one scenario are correlated (same deal, same
    template, often the same method state), so treating them as independent
    draws understates the interval. Resampling scenario ids with replacement
    and pooling their observations keeps that correlation.

    Returns None with fewer than two scenarios or no positive denominator.
    """

    if len(clusters) < 2 or samples <= 0:
        return None
    import random

    cluster_ids = sorted(clusters)
    rng = random.Random(seed)
    n = len(cluster_ids)
    values: list[float] = []
    for _ in range(samples):
        numerator = 0.0
        denominator = 0.0
        for _ in range(n):
            for item_numerator, item_denominator in clusters[cluster_ids[rng.randrange(n)]]:
                numerator += item_numerator
                denominator += item_denominator
        if denominator > 0:
            values.append(numerator / denominator)
    if len(values) < 2:
        return None
    values.sort()
    low = values[int(0.025 * (len(values) - 1))]
    high = values[int(0.975 * (len(values) - 1))]
    return low, high


def paired_cluster_bootstrap_ci(
    differences_by_cluster: dict[str, list[float]],
    samples: int = 2000,
    seed: int = 7,
) -> tuple[float, float] | None:
    """Percentile bootstrap CI for a paired mean difference, resampling scenarios."""

    if len(differences_by_cluster) < 2 or samples <= 0:
        return None
    import random

    cluster_ids = sorted(differences_by_cluster)
    rng = random.Random(seed)
    n = len(cluster_ids)
    means: list[float] = []
    for _ in range(samples):
        total = 0.0
        count = 0
        for _ in range(n):
            for difference in differences_by_cluster[cluster_ids[rng.randrange(n)]]:
                total += difference
                count += 1
        if count:
            means.append(total / count)
    if not means:
        return None
    means.sort()
    low = means[int(0.025 * (len(means) - 1))]
    high = means[int(0.975 * (len(means) - 1))]
    return low, high


def git_commit(path) -> str | None:
    """Current HEAD of a checkout, or None outside git.

    Recorded as provenance so a report can be tied to the code that built it.
    """

    import subprocess
    from pathlib import Path

    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(path),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None
