
import time
import math
import httpx

from collections import Counter
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://127.0.0.1:8000"
TOTAL_REQUESTS = 100
CONCURRENT_WORKERS = 10


def send_request(client):
    start = time.perf_counter()

    try:
        response = client.get(f"{BASE_URL}/health")
        latency = (time.perf_counter() - start) * 1000

        if response.status_code == 200:
            return latency, response.json().get("instance"), True

        return latency, None, False

    except httpx.HTTPError:
        latency = (time.perf_counter() - start) * 1000
        return latency, None, False


def run_benchmark():
    with httpx.Client(timeout=10) as client:
        start = time.perf_counter()

        with ThreadPoolExecutor(
            max_workers=CONCURRENT_WORKERS
        ) as executor:
            results = list(executor.map(
                lambda _: send_request(client),
                range(TOTAL_REQUESTS)
            ))

        total_time = time.perf_counter() - start

    successful = [r for r in results if r[2]]
    latencies = sorted(r[0] for r in successful)
    instances = Counter(r[1] for r in successful)

    print("\n=== PERFORMANCE BENCHMARK ===")
    print(f"Total requests: {TOTAL_REQUESTS}")
    print(f"Concurrent workers: {CONCURRENT_WORKERS}")
    print(f"Successful requests: {len(successful)}")
    print(f"Failed requests: {TOTAL_REQUESTS - len(successful)}")
    print(f"Total time: {total_time:.3f} s")
    print(f"Requests per second: {TOTAL_REQUESTS / total_time:.2f}")
    print(f"Successful RPS: {len(successful) / total_time:.2f}")

    if latencies:
        average = sum(latencies) / len(latencies)
        p95 = latencies[math.ceil(len(latencies) * 0.95) - 1]

        print(f"Average latency: {average:.2f} ms")
        print(f"Minimum latency: {min(latencies):.2f} ms")
        print(f"Maximum latency: {max(latencies):.2f} ms")
        print(f"P95 latency: {p95:.2f} ms")

    print("\n=== LOAD DISTRIBUTION ===")

    for instance, count in instances.items():
        print(f"{instance}: {count} requests")


if __name__ == "__main__":
    run_benchmark()
