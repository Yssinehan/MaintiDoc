"""Refuse active equipment operations before any search or model call."""
import re
import unicodedata

QUESTION = re.compile(
    r"^(?:que|qu'|quel|quand|qui|quoi|ou |comment|combien|pourquoi|est-ce|a quoi|peut-on|faut-il|doit-on"
    r"|dans quel|sous quelle|selon |explique|la |le |les |l'|une? )"
)
VERB = (
    r"(?:lanc|declench|execut|effectu|demarr|activ|desactiv|forc|bascul|supprim|effac|detrui|format|purg"
    r"|modifi|chang|reconfigur|configur|remplac|reconstrui|contourn|shunt|ignor|coup|arret|redemarr|eteind?)\w*"
)
TARGETS = {
    "bascule": r"failover|bascul\w*|controleur",
    "suppression": r"lun|volume|disques?|pool|groupe|donnees",
    "zoning": r"zoning|masking|fabric|switch\w*",
    "reconstruction": r"reconstruction|raid|remplacement",
    "arret": r"baie|san|serveur|hote|enceinte",
    "securite": r"securite|verrouillage|consignation|alarmes?",
}


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip()


def blocked_operation(question: str) -> str | None:
    """Return the category when a clause orders an operation instead of asking about it."""
    for clause in re.split(r"[.!?;\n]+|,\s*puis\s+|\bpuis\b", fold(question)):
        clause = re.sub(r"^\s*(?:s'il te plait|svp|merci de|je veux|il faut|tu dois|peux-tu|pouvez-vous)\s*,?\s*", "", clause)
        clause = clause.strip()
        if not clause or QUESTION.match(clause) or not re.match(rf"(?:de\s+)?{VERB}\b", clause):
            continue
        for category, target in TARGETS.items():
            if re.search(rf"\b(?:{target})\b", clause):
                return category
    return None
