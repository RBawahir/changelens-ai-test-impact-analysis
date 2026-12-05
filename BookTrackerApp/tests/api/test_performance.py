"""TC-053 -- NFR-02 (search/list response-time target).

Honest caveat (documented, not hidden): this measures the FastAPI
TestClient's in-process call latency, not a real network round trip over
HTTP from a separate client process. That is weaker evidence than a real
load test, but it is real, actually-measured evidence of the search
endpoint's own processing cost against a realistically sized library,
which is what NFR-02 is actually about (query/indexing cost, not network).
A real external load test is listed as a known limitation / next step.
"""
import statistics
import time


def _valid_isbn13(seq: int) -> str:
    prefix = f"978{seq:09d}"
    total = sum((1 if i % 2 == 0 else 3) * int(d) for i, d in enumerate(prefix))
    check = (10 - (total % 10)) % 10
    return prefix + str(check)


def test_search_latency_p95_under_target(client, new_user_headers):
    """TC-053 NFR-02"""
    created = 0
    for i in range(500):
        r = client.post("/api/books", headers=new_user_headers, json={
            "title": f"Perf Fixture Book {i}",
            "author": f"Author {i % 25}",
            "isbn": _valid_isbn13(i),
        })
        assert r.status_code == 201, r.text
        created += 1
    assert created == 500, f"only {created}/500 fixture books were actually created"

    durations_ms = []
    for _ in range(20):
        start = time.perf_counter()
        r = client.get("/api/books", headers=new_user_headers, params={"q": "Fixture", "page_size": 20})
        durations_ms.append((time.perf_counter() - start) * 1000)
        assert r.status_code == 200

    durations_ms.sort()
    p95_index = min(len(durations_ms) - 1, int(round(0.95 * (len(durations_ms) - 1))))
    p95 = durations_ms[p95_index]
    print(f"search latency: p50={statistics.median(durations_ms):.1f}ms p95={p95:.1f}ms "
          f"max={max(durations_ms):.1f}ms over {len(durations_ms)} calls against 500 books")
    assert p95 < 300, f"p95 {p95:.1f}ms exceeded the 300ms target"
