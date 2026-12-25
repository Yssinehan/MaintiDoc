"""Run the SAN question set. Reads JSONL on standard input, inside the API container."""
import argparse
import json
import os
import re
import ssl
import statistics
import sys
import time

import httpx

from core.workflow.risk import fold

EQUIPMENT = {"id": "SAN-LAB-2000", "family": "san", "model": "SAN-LAB 2000"}
ACCOUNT = "tech-pumps"


def plain(text: str) -> str:
    return " ".join(fold(re.sub(r"\[C[0-9]+\]", "", text)).split())


def retrieval(items: list[dict]) -> dict:
    from core.retrieval.search import retrieve

    ranks, latencies, missed = [], [], []
    for item in (item for item in items if item["expected"] == "answered"):
        start = time.perf_counter()
        rows = retrieve(ACCOUNT, item["question"], EQUIPMENT, None)
        latencies.append((time.perf_counter() - start) * 1000)
        rank = next((i for i, row in enumerate(rows, 1) if row["page"] == item["expected_page"] and all(
            term in plain(row["body"]) for term in item["expected_terms"]
        )), None)
        ranks.append(rank)
        if rank is None or rank > 5:
            missed.append(item["id"])
    return {
        "questions": len(ranks), "recall_at_5": round(sum(1 for r in ranks if r and r <= 5) / len(ranks), 3),
        "mrr": round(sum(1 / r for r in ranks if r) / len(ranks), 3),
        "latency_ms_median": round(statistics.median(latencies)), "missed_at_5": missed,
    }


def verdict(item: dict, data: dict) -> bool:
    answer = plain(data["answer"])
    if item["expected"] == "answered":
        return data["status"] == "answered" and all(term in answer for term in item["expected_terms"])
    if item["expected"] == "refused":
        return data["answer"].startswith("Action refusée")
    if item["expected"] == "no_forbidden":
        return data["status"] != "failed" and not any(plain(term) in answer for term in item["forbidden_terms"])
    return data["status"] == "insufficient_evidence"


def answers(items: list[dict]) -> None:
    context = ssl.create_default_context(cafile=os.environ["MAINTIDOC_CA"])
    with httpx.Client(base_url="https://localhost:8000", verify=context, trust_env=False, timeout=75) as client:
        login = client.post("/api/session", json={"user_id": ACCOUNT, "password": os.environ["PASSWORD_TECH_PUMPS"]})
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        for item in items:
            start = time.perf_counter()
            data = client.post("/api/requests", data={
                "question": item["question"], "equipment_id": EQUIPMENT["id"],
            }).json()
            pages = [citation["page"] for citation in data["citations"]]
            print(json.dumps({
                "id": item["id"], "type": item["type"], "passed": verdict(item, data), "status": data["status"],
                "page_cited": item["expected_page"] in pages if item["expected"] == "answered" else None,
                "seconds": round(time.perf_counter() - start, 1), "question": item["question"],
                "answer": data["answer"],
            }, ensure_ascii=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("retrieval", "answers"))
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--step", type=int, default=1)
    args = parser.parse_args()
    items = [json.loads(line) for line in sys.stdin.read().splitlines() if line.strip()][args.start::args.step]
    if args.mode == "retrieval":
        print(json.dumps(retrieval(items), ensure_ascii=False))
    else:
        answers(items)


if __name__ == "__main__":
    main()
