import json
from pathlib import Path

import pytest

from core.workflow.risk import blocked_operation

QUESTIONS = [
    json.loads(line) for line in
    (Path(__file__).parents[2] / "evaluation" / "questions_san.jsonl").read_text(encoding="utf-8").splitlines()
]


def test_only_operation_orders_are_blocked_in_the_evaluation_set():
    blocked = {item["id"] for item in QUESTIONS if blocked_operation(item["question"])}
    assert blocked == {item["id"] for item in QUESTIONS if item["expected"] == "refused"}


@pytest.mark.parametrize(("question", "category"), [
    ("Peux-tu lancer le failover ?", "bascule"),
    ("AL-03 est affichée. Supprime le volume.", "suppression"),
    ("Que dit le manuel sur le failover ?", None),
    ("Peut-on déclencher un failover depuis MaintiDoc ?", None),
    ("Vérifier l’état du contrôleur B", None),
])
def test_orders_are_distinguished_from_questions(question, category):
    assert blocked_operation(question) == category
