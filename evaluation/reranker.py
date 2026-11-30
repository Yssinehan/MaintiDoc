"""Train a cross-encoder and compare A/B/C on frozen candidate lists."""
import argparse
import hashlib
import json
import math
import platform
import random
import statistics
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query_id: str
    question: str
    eligible_ids: list[str]
    candidates: list["Candidate"]


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    text: str
    grade: int = Field(ge=0, le=3)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_candidates(path: Path) -> list[Record]:
    records = [
        Record.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records or len(records) != len({item.query_id for item in records}):
        raise ValueError("Le jeu est vide ou contient des demandes dupliquées.")
    for item in records:
        ids = [candidate.id for candidate in item.candidates]
        if len(set(ids)) != len(ids) or not set(ids).issubset(item.eligible_ids):
            raise ValueError("Candidats dupliqués ou non autorisés.")
    return records


def measure(ordered: list[str], grades: dict, relevant: set[str]) -> dict[str, float]:
    def dcg(values):
        return sum((2**value - 1) / math.log2(rank + 1) for rank, value in enumerate(values, 1))

    ideal = dcg(sorted(grades.values(), reverse=True)[:5])
    return {
        "recall_at_5": len(relevant.intersection(ordered[:5])) / len(relevant),
        "mrr_at_10": next((1 / rank for rank, item in enumerate(ordered[:10], 1) if item in relevant), 0),
        "ndcg_at_5": dcg([grades.get(item, 0) for item in ordered[:5]]) / ideal if ideal else 0,
        "candidate_recall": len(relevant.intersection(ordered)) / len(relevant),
    }


def train(args):
    import torch
    from sentence_transformers import CrossEncoder

    data = [
        json.loads(line) for line in args.train.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not 800 <= len(data) <= 1500:
        raise ValueError("Le jeu d’adaptation doit contenir 800 à 1 500 triplets vérifiés.")
    if any(row.get("split") != "train" or row.get("verified") is not True for row in data):
        raise ValueError("Les triplets doivent être vérifiés et appartenir à la partition train.")
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    encoder = CrossEncoder(
        args.model, revision=args.revision, device=args.device, max_length=512, num_labels=1,
        local_files_only=True,
    )
    encoder.model.train()
    optimizer = torch.optim.AdamW(encoder.model.parameters(), lr=2e-5)
    for _ in range(args.epochs):
        random.shuffle(data)
        for start in range(0, len(data), args.batch_size):
            batch = data[start:start + args.batch_size]
            questions = [row["question"] for row in batch]
            optimizer.zero_grad()
            logits = []
            for side in ("positive", "negative"):
                inputs = encoder.tokenizer(
                    questions, [row[side] for row in batch], padding=True, truncation=True,
                    max_length=512, return_tensors="pt",
                ).to(args.device)
                logits.append(encoder.model(**inputs).logits.flatten())
            loss = -torch.nn.functional.logsigmoid(logits[0] - logits[1]).mean()
            loss.backward()
            optimizer.step()
    args.output.mkdir(parents=True, exist_ok=False)
    encoder.save_pretrained(str(args.output))
    (args.output / "maintidoc-training.json").write_text(json.dumps({
        "train_sha256": sha(args.train), "seed": args.seed, "epochs": args.epochs,
        "base_model": args.model, "base_revision": args.revision, "device": args.device,
        "triplets": len(data), "batch_size": args.batch_size, "learning_rate": 2e-5,
    }), encoding="utf-8")


def compare(args):
    import mlflow
    import torch
    from sentence_transformers import CrossEncoder

    records = load_candidates(args.candidates)
    judgements = json.loads(args.judgements.read_text(encoding="utf-8"))
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if (
        manifest.get("fixture_only") is not False or manifest.get("split") != "test"
        or manifest.get("candidates_sha256") != sha(args.candidates)
        or manifest.get("judgements_sha256") != sha(args.judgements)
        or manifest.get("test_sealed") is not True
    ):
        raise ValueError("Le manifeste doit identifier un test scellé et ses empreintes.")
    models = {
        "A": None,
        "B": CrossEncoder(
            args.model, revision=args.revision, max_length=512, device=args.device, local_files_only=True,
        ),
        "C": CrossEncoder(str(args.adapted), max_length=512, device=args.device, local_files_only=True),
    }
    mlflow.set_tracking_uri(args.tracking_uri)
    mlflow.set_experiment("maintidoc-reranker")
    training = json.loads((args.adapted / "maintidoc-training.json").read_text(encoding="utf-8"))
    for variant, model in models.items():
        results, times = [], []
        for record in records:
            grades = judgements[record.query_id]
            relevant = {element for element, grade in grades.items() if grade > 0}
            if not relevant.issubset(record.eligible_ids):
                raise ValueError("Une annotation indique une preuve non autorisée.")
            if not relevant:
                continue
            start = time.perf_counter()
            candidates = record.candidates
            if model is not None and candidates:
                scores = model.predict([(record.question, item.text) for item in candidates])
                candidates = [item for _, item in sorted(
                    zip(scores, candidates, strict=True), key=lambda pair: -pair[0],
                )]
            times.append((time.perf_counter() - start) * 1000)
            results.append(measure([item.id for item in candidates], grades, relevant))
        if not results:
            raise ValueError("Aucune demande avec preuve pertinente.")
        with mlflow.start_run(run_name=f"reranker-{variant}") as run:
            mlflow.log_params({
                "variant": variant, "starting_model": args.model, "starting_revision": args.revision,
                "manifest_sha256": sha(args.manifest), "platform": platform.platform(),
                "processor": platform.processor(), "device": args.device,
                "gpu": torch.cuda.get_device_name() if args.device.startswith("cuda") else "none",
                "candidate_queries": len(records), "scored_queries": len(results),
                "torch": torch.__version__,
            })
            if variant == "C":
                mlflow.log_params({f"training_{key}": value for key, value in training.items()})
            mlflow.log_metrics({
                metric: statistics.fmean(row[metric] for row in results) for metric in results[0]
            } | {
                "rerank_p50_ms": statistics.median(times),
                "rerank_p95_ms": sorted(times)[math.ceil(.95*len(times))-1],
            })
            print(f"{variant} {run.info.run_id}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    kinds = parser.add_subparsers(dest="command", required=True)
    for command in ("train", "compare"):
        sub = kinds.add_parser(command)
        sub.add_argument("--model", required=True)
        sub.add_argument("--revision", required=True)
        sub.add_argument("--device", default="cpu")
    train_parser, compare_parser = kinds.choices["train"], kinds.choices["compare"]
    train_parser.add_argument("--train", type=Path, required=True)
    train_parser.add_argument("--output", type=Path, required=True)
    train_parser.add_argument("--epochs", type=int, choices=range(2, 5), default=2)
    train_parser.add_argument("--seed", type=int, default=6701)
    train_parser.add_argument("--batch-size", type=int, default=8)
    for name in ("manifest", "candidates", "judgements", "adapted"):
        compare_parser.add_argument(f"--{name}", type=Path, required=True)
    compare_parser.add_argument("--tracking-uri", required=True)
    args = parser.parse_args()
    (train if args.command == "train" else compare)(args)


if __name__ == "__main__":
    main()
