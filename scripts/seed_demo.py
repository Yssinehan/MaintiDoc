import json
import os
from pathlib import Path

from core.security.database import db
from core.security.identity import hash_password

DATA = Path(__file__).resolve().parents[1] / "data" / "seed"


def load(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def main() -> None:
    if os.environ.get("MAINTIDOC_DEMO") != "1":
        raise SystemExit("Le chargement exige la configuration de démonstration.")
    with db() as connection:
        if connection.execute("SELECT current_database() AS db").fetchone()["db"] != "maintidoc_demo":
            raise SystemExit("Cette commande exige la base maintidoc_demo.")
        for row in load("groups"):
            connection.execute(
                "INSERT INTO app_groups VALUES (%s,%s) ON CONFLICT DO NOTHING",
                (row["group_id"], row["label"]),
            )
        for row in load("users"):
            user_id = row["user_id"]
            password = os.environ["PASSWORD_" + user_id.upper().replace("-", "_")]
            inserted = connection.execute(
                """INSERT INTO app_users (id,role,password_hash) VALUES (%s,%s,%s)
                   ON CONFLICT DO NOTHING RETURNING id""",
                (user_id, row["role"], hash_password(password)),
            ).fetchone()
            if inserted:
                for group in row["group_ids"]:
                    connection.execute("INSERT INTO memberships VALUES (%s,%s)", (user_id, group))
        for row in load("equipment"):
            connection.execute(
                "INSERT INTO equipment VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (row["equipment_id"], row["family"], row["model"]),
            )
            for group in row["access_group_ids"]:
                connection.execute(
                    "INSERT INTO equipment_acl VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    (row["equipment_id"], group),
                )
        for row in load("interventions"):
            connection.execute(
                "INSERT INTO interventions VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                tuple(row[key] for key in ("intervention_id", "equipment_id", "date", "status", "description")),
            )
        for row in load("open_tickets"):
            connection.execute(
                """INSERT INTO tickets (id,equipment_id,title,description,status,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                tuple(row[key] for key in (
                    "ticket_id", "equipment_id", "title", "description", "status", "created_at",
                )),
            )
    print("Données fictives chargées.")


if __name__ == "__main__":
    main()
