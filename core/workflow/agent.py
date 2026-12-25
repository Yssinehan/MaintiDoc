"""Deterministic agent decisions: which tools to use, and how to search again."""
import re
import unicodedata

HISTORY = re.compile(r"\b(historique|interventions?|tickets?|maintenances? precedentes?|deja (?:repare|remplace)\w*)\b")
INTERROGATIVE = re.compile(r"\b(que|quoi|qui|quels?|quelles?|comment|combien|ou|pourquoi|quand)\b|\bqu['’]")
INVERSION = re.compile(r"\b\w+(?:-t)?-(?:on|il|elle|ils|elles|ce)\b", re.IGNORECASE)
SYNONYMS = {
    "voyant": "LED", "erreur": "alarme", "panne": "alarme", "lenteur": "latence", "lent": "latence",
    "switch": "fabric", "commutateur": "fabric", "multipath": "MPIO", "secours": "sauvegarde",
}
# Below this margin a second search could consume the time needed to save an answer.
SECOND_SEARCH_SECONDS = 25


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def choose_tools(payload: dict, equipment: dict | None) -> list[str]:
    """Pick the authorized tools a request needs. Ticket creation stays behind human approval."""
    action = payload["action"]
    tools = ["analyze_photo"] if payload.get("photo_key") and action == "question" else []
    if action == "question":
        tools.append("search_manual")
    asked = action == "history" or payload.get("history") or (
        action == "question" and HISTORY.search(fold(payload["question"]))
    )
    if equipment and asked:
        tools += ["get_equipment_history", "get_open_tickets"]
    return tools


def reformulate(question: str) -> str | None:
    """Open a yes/no question or add manual vocabulary. Return None when nothing would change."""
    text = re.sub(r"\best-ce qu(?:e\s+|['’])", "", question, flags=re.IGNORECASE)
    folded = fold(text)
    if (text != question or INVERSION.search(folded)) and not INTERROGATIVE.search(folded):
        topic = " ".join(INVERSION.sub(" ", text).strip(" ?.!").split())
        return f"Que dit le manuel sur : {topic} ?" if topic else None
    words = set(re.findall(r"\w+", folded))
    added = [term for word, term in SYNONYMS.items() if word in words and term.lower() not in words]
    return f"{question.rstrip(' ?')} ({', '.join(dict.fromkeys(added))}) ?" if added else None
