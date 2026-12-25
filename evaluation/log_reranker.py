"""Record a finished Colab reranker comparison in the local MLflow server. Reads the JSON on stdin."""
import json
import sys

import mlflow

NAMES = {"A": "A-ordre-lexical", "B": "B-bge-origine", "C": "C-bge-adapte"}


def main() -> None:
    report = json.load(sys.stdin)
    mlflow.set_tracking_uri(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:5000")
    mlflow.set_experiment("maintidoc-reranker")
    parameters = {key: value for key, value in report.items() if key != "results" and value is not None}
    for variant, metrics in report["results"].items():
        with mlflow.start_run(run_name=NAMES[variant]) as run:
            mlflow.log_params(parameters if variant == "C" else {
                key: parameters[key] for key in ("date", "model", "test_queries", "candidates_per_query", "device")
            })
            mlflow.log_metrics(metrics)
            print(variant, run.info.run_id)


if __name__ == "__main__":
    main()
