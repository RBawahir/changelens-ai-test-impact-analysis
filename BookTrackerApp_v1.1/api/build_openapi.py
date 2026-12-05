"""Fetches the live FastAPI-generated OpenAPI 3.1 doc, annotates every
operation with x-fr-ids (requirement traceability, instructions item A2:
'every endpoint must trace to FR IDs'), and writes openapi.yaml.
"""
import json
import sys
import httpx
import yaml

FR_TRACE = {
    ("get", "/health"): ["NFR-06"],
    ("post", "/api/auth/register"): ["FR-01"],
    ("post", "/api/auth/login"): ["FR-02"],
    ("post", "/api/books"): ["FR-03"],
    ("get", "/api/books"): ["FR-06", "FR-14", "FR-15", "FR-16"],
    ("get", "/api/books/{book_id}"): ["FR-06"],
    ("patch", "/api/books/{book_id}"): ["FR-04"],
    ("delete", "/api/books/{book_id}"): ["FR-05"],
    ("post", "/api/books/{book_id}/status"): ["FR-07"],
    ("post", "/api/books/{book_id}/progress"): ["FR-08"],
    ("post", "/api/books/{book_id}/rating"): ["FR-09", "FR-10"],
    ("post", "/api/books/{book_id}/shelves/{shelf_id}"): ["FR-12"],
    ("delete", "/api/books/{book_id}/shelves/{shelf_id}"): ["FR-12"],
    ("put", "/api/books/{book_id}/tags"): ["FR-13"],
    ("post", "/api/shelves"): ["FR-11"],
    ("get", "/api/shelves"): ["FR-11"],
    ("delete", "/api/shelves/{shelf_id}"): ["FR-11"],
    ("put", "/api/goals"): ["FR-17"],
    ("get", "/api/goals/{year}"): ["FR-17"],
    ("get", "/api/stats"): ["FR-18"],
    ("post", "/api/dev/reset-seed"): ["NFR-04"],
    # CR-001 (v1.1): proposed requirements from the approved impact report TIA-CR-001
    ("get", "/api/books/archive"): ["FR-19"],
    ("post", "/api/books/{book_id}/restore"): ["FR-19"],
    ("post", "/api/books/{book_id}/loans"): ["FR-20"],
    ("get", "/api/loans"): ["FR-20", "FR-22"],
    ("post", "/api/loans/{loan_id}/return"): ["FR-21"],
    ("get", "/api/shelves/lent-out"): ["FR-23"],
}


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "8811"
    spec = httpx.get(f"http://localhost:{port}/openapi.json").json()
    spec["info"]["version"] = "1.1.0"
    spec["servers"] = [{"url": "http://localhost:8000", "description": "Local development"}]

    missing = []
    for path, methods in spec["paths"].items():
        for method, op in methods.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            key = (method, path)
            frs = FR_TRACE.get(key)
            if frs is None:
                missing.append(key)
                continue
            op["x-fr-ids"] = frs

    if missing:
        print("WARNING: endpoints with no FR trace:", missing)

    with open("openapi.yaml", "w") as f:
        yaml.dump(spec, f, sort_keys=False, allow_unicode=True)
    print("wrote openapi.yaml,", len(spec["paths"]), "paths")


if __name__ == "__main__":
    main()
