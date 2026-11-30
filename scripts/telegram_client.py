"""Optional Telegram client for a single MaintiDoc demo technician."""
import logging
import os
import re
import ssl
import time
from urllib.parse import quote
from uuid import UUID

import httpx

from core.ingestion.objects import MAX_IMAGE
from schemas.response import ResponseEnvelope

logger = logging.getLogger(__name__)
HELP = (
    "Envoyez une question ou une photo avec sa légende. "
    "Pour consulter un équipement, utilisez /historique suivi de son identifiant. "
    "Pour préparer et valider un ticket, utilisez l’interface web MaintiDoc."
)


class ClientError(Exception):
    pass


class TelegramClient:
    def __init__(
        self, telegram: httpx.Client, api: httpx.Client, chat_id: int, user: str, password: str,
    ):
        self.telegram = telegram
        self.api = api
        self.chat_id = chat_id
        self.user = user
        self.password = password
        self.session = None

    def telegram_call(self, method: str, **data):
        response = self.telegram.post(method, json=data)
        response.raise_for_status()
        payload = response.json()
        if not payload.get("ok"):
            raise ClientError("Telegram a refusé l’opération.")
        return payload["result"]

    def read_photo(self, photo: dict) -> bytes:
        if photo.get("file_size", 0) > MAX_IMAGE:
            raise ClientError("La photo dépasse la limite de 10 Mo.")
        file = self.telegram_call("getFile", file_id=photo["file_id"])
        path = file.get("file_path", "")
        parts = path.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise ClientError("Telegram n’a pas fourni de photo lisible.")
        # Paths returned by getFile are relative to the bot's fixed file endpoint.
        url = self.telegram.base_url.copy_with(
            raw_path=f"/file{self.telegram.base_url.path}{quote(path, safe='/')}".encode("ascii"),
        )
        content = bytearray()
        with self.telegram.stream("GET", url) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes(chunk_size=64 * 1024):
                if len(content) + len(chunk) > MAX_IMAGE:
                    raise ClientError("La photo dépasse la limite de 10 Mo.")
                content.extend(chunk)
        return bytes(content)

    def api_request(self, method: str, path: str, **data) -> httpx.Response:
        for _ in range(2):
            if self.session is None:
                login = self.api.post("api/session", json={
                    "user_id": self.user, "password": self.password,
                })
                login.raise_for_status()
                identity = login.json()
                if identity["role"] != "technician":
                    raise ClientError("Configurez un compte technicien dédié à la démo.")
                self.session = identity["access_token"]
            response = self.api.request(
                method, path, headers={"Authorization": f"Bearer {self.session}"}, **data,
            )
            if response.status_code != 401:
                return response
            self.session = None
        return response

    def reply(self, message: dict) -> str | None:
        chat = message.get("chat", {})
        if chat.get("type") != "private" or chat.get("id") != self.chat_id:
            return None
        if message.get("from", {}).get("id") != self.chat_id:
            return None

        photos = message.get("photo", [])
        question = (message.get("text") or message.get("caption") or "").strip()
        command, _, argument = question.partition(" ")
        history_requested = command == "/historique"
        if command == "/preciser" and not photos:
            request_id, _, detail = argument.strip().partition(" ")
            try:
                request_id = str(UUID(request_id))
            except ValueError:
                return "Utilisez /preciser suivi de l’identifiant et de votre précision."
            if not detail.strip() or len(detail) > 1600:
                return "Saisissez une précision de 1 à 1 600 caractères."
            response = self.api_request(
                "POST", f"api/requests/{request_id}/clarify", json={"answer": detail},
            )
        else:
            fields = {}
            if command.startswith("/"):
                if not history_requested or not argument.strip() or photos:
                    return HELP
                equipment = argument.strip()
                fields = {"action": "history", "equipment_id": equipment}
                question = f"Consulter l’historique de {equipment}."
            if not question and not photos:
                return HELP
            if len(question) > 2400:
                return "Limitez la question à 2 400 caractères."
            files = None
            if photos:
                photo = max(photos, key=lambda item: item["width"] * item["height"])
                files = {"photo": ("photo.jpg", self.read_photo(photo), "image/jpeg")}
            response = self.api_request("POST", "api/requests", data={
                "question": question or "Que montre cette photo ?",
                **fields,
            }, files=files)
        if response.status_code in {403, 404}:
            return "Cette ressource est indisponible avec votre compte."
        if response.status_code in {413, 422}:
            return "Vérifiez le format de la demande ou de la photo."
        response.raise_for_status()
        result = ResponseEnvelope.model_validate_json(response.content)
        lines = [result.answer, *result.uncertainties, result.clarification_question or ""]
        if result.status == "needs_clarification":
            lines.append(f"Répondez avec /preciser {result.request_id} suivi de votre précision.")
        if result.error:
            lines.append(result.error.message)
        citations = dict.fromkeys(
            f"Page {citation.page}, version {citation.document_version} ({citation.document_id})"
            for citation in result.citations
        )
        if citations:
            lines.extend(("Sources à ouvrir dans MaintiDoc", *citations))
        if history_requested and result.status == "completed":
            history = self.api_request("GET", f"api/requests/{result.request_id}/history")
            history.raise_for_status()
            data = history.json()
            if data["interventions"] or data["tickets"]:
                lines.append("Dernières interventions et tickets ouverts")
                lines.extend(
                    f"{row['date']} · {row['status']} · {row['description']}"
                    for row in data["interventions"][:5]
                )
                lines.extend(
                    f"{row['ticket_id']} · {row['status']} · {row['title']}"
                    for row in data["tickets"][:5]
                )
        return "\n".join(line for line in lines if line) or "Consultez la réponse dans MaintiDoc."

    def run(self) -> None:
        offset = None
        while True:
            try:
                updates = self.telegram_call(
                    "getUpdates", offset=offset, timeout=30, allowed_updates=["message"],
                )
                for update in updates:
                    message = update.get("message", {})
                    try:
                        answer = self.reply(message)
                    except ClientError as error:
                        answer = str(error)
                    except (httpx.HTTPError, KeyError, ValueError) as error:
                        logger.warning("Échec du traitement Telegram (%s).", type(error).__name__)
                        answer = "MaintiDoc est temporairement indisponible."
                    # Never send a fallback to a destination taken from the update.
                    if answer:
                        for start in range(0, len(answer), 2000):
                            self.telegram_call(
                                "sendMessage", chat_id=self.chat_id, text=answer[start:start + 2000],
                                protect_content=True,
                            )
                    offset = update["update_id"] + 1
            except (httpx.HTTPError, ClientError, KeyError, ValueError) as error:
                logger.warning("Client Telegram indisponible (%s).", type(error).__name__)
                time.sleep(5)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    user = os.environ.get("TELEGRAM_MAINTIDOC_USER", "")
    password = os.environ.get("TELEGRAM_MAINTIDOC_PASSWORD", "")
    if not (
        re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token)
        and re.fullmatch(r"[1-9]\d*", chat_id) and user and password
    ):
        raise SystemExit("Configurez le jeton, le chat privé et le compte technicien Telegram.")
    ca = ssl.create_default_context(cafile=os.environ.get("MAINTIDOC_CA"))
    with (
        httpx.Client(
            base_url=f"https://api.telegram.org/bot{token}/", trust_env=False, timeout=40,
        ) as telegram,
        httpx.Client(
            base_url=os.environ.get("API_URL", "https://api:8000"), verify=ca,
            trust_env=False, timeout=75,
        ) as api,
    ):
        TelegramClient(telegram, api, int(chat_id), user, password).run()


if __name__ == "__main__":
    main()
