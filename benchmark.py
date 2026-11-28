"""Measure synthetic transformation and parity independently, including traced Python memory."""
from itertools import cycle, islice
import json
import platform
from time import perf_counter
import tracemalloc

from botmodernize.core import GOLDEN, ROWS, calculate_rows, compare


def measure(count):
    work = [(f"CN-{i}", *fixture[1:]) for i, fixture in enumerate(islice(cycle(ROWS), count))]
    expected = [{**fixture, "key": f"CN-{i}"} for i, fixture in enumerate(islice(cycle(GOLDEN), count))]
    tracemalloc.start()
    start = perf_counter()
    actual = calculate_rows(work)
    transformed = perf_counter()
    mismatches = compare(expected, actual)
    validated = perf_counter()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert not mismatches and len(actual) == count
    return {"rows": count, "transform_seconds": round(transformed - start, 4),
            "parity_seconds": round(validated - transformed, 4), "peak_python_bytes": peak,
            "mismatches": len(mismatches)}


if __name__ == "__main__":
    print(json.dumps({"python": platform.python_version(), "platform": platform.platform(),
                      "processor": platform.processor(), "results": [measure(n) for n in (1000, 10000, 100000)]}, indent=2))
