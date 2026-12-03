"""Benchmarks for the README. Run from the repo root:  python -m benchmarks.bench

1. Typo-tolerant name search: trie vs. comparing the query against every name.
2. Finding the next delivery window: binary search vs. scanning from the start.
Saves a chart to docs/benchmark.png (needs: pip install matplotlib).
"""

import random
import string
import time
from bisect import bisect_left
from pathlib import Path

from src.dsa.trie import Trie

random.seed(42)


def levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        row = [i]
        for j, cb in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = row
    return prev[-1]


def brute_force(query: str, names: list, max_dist: int = 1) -> list:
    return [n for n in names if levenshtein(query, n) <= max_dist]


def random_names(count: int) -> list:
    return list({"".join(random.choices(string.ascii_lowercase, k=random.randint(6, 12)))
                 for _ in range(count)})


def add_typo(word: str) -> str:
    i = random.randrange(len(word))
    return word[:i] + random.choice(string.ascii_lowercase) + word[i + 1:]


def bench_fuzzy(sizes, queries=15):
    brute_ms, trie_ms = [], []
    for size in sizes:
        names = random_names(size)
        trie = Trie()
        for i, name in enumerate(names):
            trie.insert(name, i)
        tests = [add_typo(random.choice(names)) for _ in range(queries)]

        start = time.perf_counter()
        for q in tests:
            brute_force(q, names)
        brute_ms.append((time.perf_counter() - start) / queries * 1000)

        start = time.perf_counter()
        for q in tests:
            trie.fuzzy_search(q, 1)
        trie_ms.append((time.perf_counter() - start) / queries * 1000)
        print(f"fuzzy  n={size:>6}: brute {brute_ms[-1]:8.2f} ms | trie {trie_ms[-1]:8.2f} ms")
    return brute_ms, trie_ms


def bench_slots(sizes, queries=2000):
    linear_us, binary_us = [], []
    for size in sizes:
        starts = list(range(0, size * 2, 2))  # sorted window start times
        targets = [random.randrange(size * 2) for _ in range(queries)]

        start = time.perf_counter()
        for t in targets:
            next((s for s in starts if s >= t), None)
        linear_us.append((time.perf_counter() - start) / queries * 1e6)

        start = time.perf_counter()
        for t in targets:
            i = bisect_left(starts, t)
            starts[i] if i < len(starts) else None
        binary_us.append((time.perf_counter() - start) / queries * 1e6)
        print(f"slots  n={size:>6}: linear {linear_us[-1]:8.2f} us | binary {binary_us[-1]:6.2f} us")
    return linear_us, binary_us


if __name__ == "__main__":
    fuzzy_sizes = [1000, 5000, 20000]
    slot_sizes = [1000, 10000, 100000]
    brute, trie = bench_fuzzy(fuzzy_sizes)
    linear, binary = bench_slots(slot_sizes)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4))
    a.plot(fuzzy_sizes, brute, "o-", label="brute force")
    a.plot(fuzzy_sizes, trie, "o-", label="trie")
    a.set(title="Typo-tolerant product search", xlabel="products in catalog", ylabel="ms per query")
    b.plot(slot_sizes, linear, "o-", label="linear scan")
    b.plot(slot_sizes, binary, "o-", label="binary search")
    b.set(title="Next open delivery window", xlabel="windows", ylabel="µs per query", xscale="log", yscale="log")
    for ax in (a, b):
        ax.legend()
        ax.grid(alpha=0.3)
    fig.tight_layout()
    out = Path("docs/benchmark.png")
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150)
    print(f"saved {out}")
