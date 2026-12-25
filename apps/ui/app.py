import os
import ssl
from pathlib import Path

import httpx
import streamlit as st

st.set_page_config(page_title="MaintiDoc", page_icon=":material/handyman:", layout="wide")
API = os.environ.get("API_URL", "https://api:8000")
CA = ssl.create_default_context(cafile=os.environ.get("MAINTIDOC_CA"))
THEME = Path(__file__).with_name("theme.css")

BRAND = """
<div class="md-brand">
    <span class="md-brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
    <span>Mainti<span class="md-brand-accent">Doc</span></span>
</div>
"""

LOGIN_INTRO = """
<section class="md-login-intro">
    <div class="md-orbit" aria-hidden="true"></div>
    <div class="md-login-copy">
        <h1>Votre assistant de <span>maintenance</span></h1>
        <p>Consultez vos manuels, retrouvez l’historique de vos équipements et préparez vos tickets.</p>
    </div>
</section>
"""

WORKSPACE_INTRO = """
<header class="md-workspace-intro">
    <div class="md-orbit" aria-hidden="true"></div>
    <h1>Espace de <span>maintenance</span></h1>
</header>
"""

REQUEST_PENDING = """
<div class="md-request-pending" role="status" aria-live="polite">
    <span class="md-request-wheel" aria-hidden="true"></span>
    <span>MaintiDoc traite votre demande…</span>
</div>
"""


def request(method: str, path: str, **kwargs) -> httpx.Response:
    token = st.session_state.get("access_token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    with httpx.Client(verify=CA, timeout=75, trust_env=False) as client:
        return client.request(method, API + path, headers=headers, **kwargs)


def notify(response: httpx.Response) -> dict | None:
    data = response.json()
    if response.is_error:
        detail = data.get("detail")
        st.error(detail if isinstance(detail, str) else "La demande n’a pas pu être traitée.")
        return None
    return data


def show_updated_response(data: dict | None) -> None:
    if data:
        st.session_state.response = data
        st.rerun()


def submit_with_feedback(path: str, **kwargs) -> None:
    feedback = st.empty()
    feedback.html(REQUEST_PENDING)
    try:
        data = notify(request("POST", path, **kwargs))
    finally:
        feedback.empty()
    show_updated_response(data)


def login() -> None:
    with st.form("connexion"):
        st.header("Connexion")
        account = st.text_input("Identifiant", autocomplete="username")
        password = st.text_input("Mot de passe", type="password")
        if st.form_submit_button("Se connecter", type="primary", width="stretch"):
            data = notify(request("POST", "/api/session", json={"user_id": account, "password": password}))
            if data:
                st.session_state.access_token = data["access_token"]
                st.session_state.role = data["role"]
                st.rerun()


def submit() -> None:
    with st.form("demande"):
        st.subheader("Nouvelle demande")
        actions = {
            "Question documentaire": "question",
            "Consulter l’historique": "history",
            "Préparer un ticket": "ticket",
        }
        action_column, equipment_column = st.columns(2)
        with action_column:
            action = st.selectbox("Action", list(actions))
        with equipment_column:
            equipment = st.text_input("Identifiant de l’équipement")
        question = st.text_area("Question ou description de la demande", max_chars=2400, height=125)
        photo = st.file_uploader("Photographie", type=["png", "jpg", "jpeg", "webp"])
        history = st.checkbox("Inclure l’historique et les tickets ouverts")
        if st.form_submit_button("Envoyer", type="primary"):
            if not question.strip():
                st.error("Saisissez une question ou une description.")
                return
            fields = {"question": question, "action": actions[action], "history": str(history).lower()}
            if equipment:
                fields["equipment_id"] = equipment.strip()
            files = {"photo": (photo.name, photo.getvalue(), photo.type)} if photo else None
            submit_with_feedback("/api/requests", data=fields, files=files)


def import_document() -> None:
    with st.form("document"):
        pdf = st.file_uploader("Manuel PDF", type=["pdf"], max_upload_size=50)
        title = st.text_input("Titre du manuel", max_chars=240)
        family = st.text_input("Famille d’équipement", max_chars=100)
        authorization = st.text_input("Licence ou autorisation d’usage", max_chars=250)
        groups = st.multiselect("Groupes autorisés", ["grp-pumps", "grp-compressors", "grp-management"])
        if st.form_submit_button("Importer le PDF"):
            if not (pdf and title and family and authorization and groups):
                st.error("Renseignez le manuel, sa famille, son autorisation et les groupes.")
            else:
                data = notify(request("POST", "/api/admin/documents", data={
                    "title": title, "license": authorization, "family": family, "group_ids": groups,
                }, files={"pdf": (pdf.name, pdf.getvalue(), "application/pdf")}))
                if data:
                    st.session_state.imported_document = data["job_id"]
    job = st.session_state.get("imported_document")
    if job and st.button("Vérifier l’import"):
        result = notify(request("GET", f"/api/admin/documents/{job}"))
        if result:
            status = {
                "queued": "Import en attente.", "processing": "Extraction en cours.",
                "published": "Manuel publié.", "failed": "L’import a échoué.",
                "deleted": "Manuel supprimé.",
            }
            st.write(status[result["status"]])


def show_operations() -> None:
    if not st.button("Actualiser les compteurs"):
        return
    report = notify(request("GET", "/api/admin/operations"))
    if report is None:
        return
    for key, title, labels in (
        ("requests", "Demandes sur les dernières 24 heures", {"state": "État"}),
        ("documents", "Imports par état", {"status": "État"}),
        ("audit_events", "Événements sur les dernières 24 heures", {
            "event": "Événement", "result": "Résultat",
        }),
    ):
        st.subheader(title)
        if report[key]:
            st.dataframe(report[key], hide_index=True, column_config={**labels, "count": "Nombre"})
        else:
            st.caption("Aucune activité pour cette période.")


def show_feedback() -> None:
    if not st.button("Afficher les avis"):
        return
    report = notify(request("GET", "/api/admin/feedback"))
    if report is None:
        return
    useful, useless = st.columns(2)
    useful.metric("Réponses utiles", report["helpful"])
    useless.metric("Réponses à revoir", report["unhelpful"])
    if report["recent"]:
        st.dataframe(report["recent"], hide_index=True, column_config={
            "date": "Date", "helpful": "Utile", "question": "Question", "comment": "Commentaire",
        })


def show_sources(data: dict) -> None:
    shown = set()
    for source in data["citations"]:
        if source["element_id"] in shown:
            continue
        shown.add(source["element_id"])
        label = f"Page {source['page']} · version {source['document_version']}"
        if st.button("Ouvrir la preuve · " + label, key=source["element_id"]):
            result = request("GET", f"/api/evidence/{source['element_id']}")
            if result.is_error:
                notify(result)
            elif result.headers.get("content-type", "").startswith("image/"):
                st.image(result.content, caption=label)
            else:
                proof = result.json()
                st.write(proof["title"])
                st.text(proof["text"])
            page = request("GET", f"/api/evidence/{source['element_id']}/page")
            if not page.is_error:
                st.image(page.content, caption=f"Page {source['page']} du manuel, passage encadré")


def review(data: dict) -> None:
    draft = data["proposed_action"]
    route = f"/api/tickets/drafts/{draft['draft_id']}"
    st.subheader("Brouillon du ticket")
    st.write(draft["equipment_id"])
    with st.form("brouillon"):
        title = st.text_input("Titre", value=draft["title"], max_chars=160)
        description = st.text_area("Description", value=draft["description"], max_chars=4000)
        if st.form_submit_button("Enregistrer les modifications"):
            result = request("PATCH", route, json={
                "title": title, "description": description, "draft_version": draft["draft_version"],
            })
            show_updated_response(notify(result))
    decision = {key: draft[key] for key in ("draft_version", "draft_hash")}
    approve_column, reject_column = st.columns(2)
    if approve_column.button("Approuver le brouillon affiché", type="primary"):
        if (title, description) != (draft["title"], draft["description"]):
            st.error("Enregistrez les modifications avant d’approuver.")
            return
        show_updated_response(notify(request("POST", route + "/approve", json=decision)))
    if reject_column.button("Refuser"):
        show_updated_response(notify(request("POST", route + "/reject", json=decision)))


def rate(data: dict) -> None:
    if data["status"] not in {"answered", "insufficient_evidence"}:
        return
    with st.form("avis-" + data["request_id"]):
        choice = st.radio("Cette réponse est-elle utile ?", ["Oui", "Non"], index=None, horizontal=True)
        comment = st.text_input("Commentaire facultatif", max_chars=500)
        if st.form_submit_button("Envoyer mon avis"):
            if choice is None:
                st.error("Choisissez Oui ou Non.")
            elif notify(request("PUT", f"/api/requests/{data['request_id']}/feedback", json={
                "helpful": choice == "Oui", "comment": comment,
            })):
                st.success("Avis enregistré.")


def show_result(data: dict) -> None:
    st.subheader("Réponse")
    if data["answer"]:
        st.text(data["answer"])
    for uncertainty in data["uncertainties"]:
        st.text(uncertainty)
    if data.get("error"):
        st.error(data["error"]["message"])
        if data["error"]["retryable"] and st.button("Reprendre la demande"):
            submit_with_feedback(f"/api/requests/{data['request_id']}/resume", content=b"")
    if data["status"] == "needs_clarification":
        with st.form("clarification"):
            answer = st.text_area(data["clarification_question"], max_chars=1600)
            equipment = st.text_input("Identifiant de l’équipement", key="clarification_equipment")
            if st.form_submit_button("Préciser"):
                submit_with_feedback(
                    f"/api/requests/{data['request_id']}/clarify",
                    json={"answer": answer, "equipment_id": equipment.strip() or None},
                )
    show_sources(data)
    rate(data)
    if st.button("Afficher l’historique et les tickets ouverts"):
        history = notify(request("GET", f"/api/requests/{data['request_id']}/history"))
        if history and (history["interventions"] or history["tickets"]):
            st.dataframe(history["interventions"], hide_index=True)
            st.dataframe(history["tickets"], hide_index=True)
        elif history:
            st.info("Aucun historique pour cette demande.")
    if data["proposed_action"]:
        review(data)
    if data["ticket_id"]:
        st.success(f"Ticket confirmé · {data['ticket_id']}")


st.html(THEME)
try:
    if not st.session_state.get("access_token"):
        st.html(BRAND)
        with st.container(key="login-layout"):
            intro, panel = st.columns((1.25, 1), vertical_alignment="center", gap="large")
            with intro:
                st.html(LOGIN_INTRO)
            with panel:
                login()
    else:
        with st.container(key="workspace-nav"):
            brand, account = st.columns((4, 1.15), vertical_alignment="center")
            with brand:
                st.html(BRAND)
            with account:
                if st.button("Se déconnecter", width="stretch"):
                    st.session_state.clear()
                    st.rerun()
        st.html(WORKSPACE_INTRO)
        if st.session_state.get("role") == "admin":
            query, documents, operations = st.tabs(["Demandes", "Importer un manuel", "Exploitation"])
            with documents:
                import_document()
            with operations:
                show_operations()
                show_feedback()
        else:
            query = st.container()
        with query:
            submit()
            if data := st.session_state.get("response"):
                with st.container(key="response-panel"):
                    show_result(data)
except httpx.HTTPError:
    st.error("Le service MaintiDoc est temporairement indisponible.")
