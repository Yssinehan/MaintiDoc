"""Check the system evaluation dataset before publishing MaintiDoc scores."""
import argparse
import json
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator

TARGET_COUNTS = {
    "text": 40,
    "image": 30,
    "mcp": 20,
    "missing_or_conflicting_sources": 20,
    "access_and_approval": 20,
    "prompt_injection": 20,
}


def validate(path: Path, *, fixtures: bool) -> Counter:
    schema = Path(__file__).with_name("scenario_schema.json")
    validator = Draft202012Validator(json.loads(schema.read_text(encoding="utf-8")))
    counts = Counter()
    ids = set()
    versions = set()
    for lineno, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            scenario = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Ligne {lineno} : JSON invalide ({error.msg}).") from None
        error = next(validator.iter_errors(scenario), None)
        if error is not None:
            location = ".".join(map(str, error.absolute_path)) or "scénario"
            raise ValueError(f"Ligne {lineno} ({location}) : {error.validator} non respecté.")
        scenario_id = scenario["scenario_id"]
        if scenario_id in ids:
            raise ValueError(f"Ligne {lineno} : identifiant de scénario dupliqué.")
        if fixtures:
            if (not scenario["fixture_only"] or scenario["ready_for_evaluation"]
                    or scenario["partition"] != "fixture"):
                raise ValueError(f"Ligne {lineno} : scénario de développement attendu.")
        elif (scenario["fixture_only"] or not scenario["ready_for_evaluation"]
              or scenario["partition"] != "test"):
            raise ValueError(f"Ligne {lineno} : scénario annoté de la partition test attendu.")
        ids.add(scenario_id)
        versions.add(scenario["dataset_version"])
        counts[scenario["category"]] += 1

    if len(versions) != 1:
        raise ValueError("Le fichier doit contenir des scénarios d’une même version.")
    if not fixtures and counts != TARGET_COUNTS:
        differences = [
            f"{category} {counts[category]}/{expected}"
            for category, expected in TARGET_COUNTS.items() if counts[category] != expected
        ]
        raise ValueError("Répartition attendue non atteinte : " + ", ".join(differences) + ".")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenarios", type=Path)
    parser.add_argument("--fixtures", action="store_true", help="Vérifier les exemples de développement.")
    args = parser.parse_args()
    try:
        counts = validate(args.scenarios, fixtures=args.fixtures)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    kind = "Exemples de développement" if args.fixtures else "Scénarios de recette"
    print(f"{kind} : {sum(counts.values())}")
    for category, count in sorted(counts.items()):
        print(f"{category} : {count}")


if __name__ == "__main__":
    main()
