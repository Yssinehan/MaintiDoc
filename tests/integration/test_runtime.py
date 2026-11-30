import asyncio
import os
import ssl
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("MAINTIDOC_RUN_LOCAL_IT") != "1",
    reason="Requires the isolated PostgreSQL, Qdrant and Garage Compose services.",
)


class Processes:
    def __init__(self, environment: dict, log_dir: Path):
        self.environment = environment
        self.log_dir = log_dir
        self.children = {}

    def start(self, name, module, port, *, tls=False, ready="/ready"):
        command = [sys.executable, "-m", "uvicorn", module, "--host", "127.0.0.1",
                   "--port", str(port), "--no-access-log", "--loop", "scripts.serve:selector_loop"]
        if tls:
            certs = Path(self.environment["MAINTIDOC_CA"]).parent
            command.extend(["--ssl-certfile", str(certs / f"{name}.pem"),
                            "--ssl-keyfile", str(certs / f"{name}.key")])
        with (self.log_dir / f"{name}.log").open("ab") as log:
            self.children[name] = self.spawn(command, log)
        self.wait(name, f"{'https' if tls else 'http'}://127.0.0.1:{port}{ready}", tls)

    def spawn(self, command, log):
        return subprocess.Popen(
            command, env=self.environment, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    def wait(self, name, url, tls):
        import httpx

        verify = ssl.create_default_context(cafile=self.environment["MAINTIDOC_CA"]) if tls else True
        with httpx.Client(verify=verify, timeout=6, trust_env=False) as client:
            until = time.monotonic() + 90
            while time.monotonic() < until:
                if self.children[name].poll() is not None:
                    break
                try:
                    if client.get(url).status_code == 200:
                        return
                except httpx.HTTPError:
                    pass
                time.sleep(.2)
        raise RuntimeError(f"{name} non disponible. Journaux contrôlés dans {self.log_dir}.")

    def stop(self, name):
        process = self.children.pop(name)
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=8)

    def api(self, health_path="/api/ready"):
        self.start("api", "services.api.app:app", 58000, tls=True, ready=health_path)

    def mcp(self):
        self.start("mcp-maintenance", "services.mcp_maintenance.server:app", 58001, tls=True)

    def inference(self):
        self.start("inference", "services.inference.app:app", 58002)

    def worker(self):
        with (self.log_dir / "worker.log").open("ab") as log:
            self.children["worker"] = self.spawn([sys.executable, "-m", "core.ingestion.worker"], log)


@pytest.fixture(scope="module")
def runtime(tmp_path_factory):
    from core.security.database import db
    from scripts.check_data_services import configuration
    from scripts.setup_demo import setup

    setup()
    env = configuration()
    env.update(
        DATABASE_URL=env["DATABASE_URL"].replace("@postgres:5432", "@127.0.0.1:55432"),
        QDRANT_URL="http://127.0.0.1:56333", S3_ENDPOINT="127.0.0.1:53900",
        OAUTH_ISSUER="https://127.0.0.1:58000", MCP_URL="https://127.0.0.1:58001/mcp",
        API_URL="https://127.0.0.1:58000",
        INFERENCE_URL="http://127.0.0.1:58002", MODEL_MODE="fixture", MAINTIDOC_DEMO="1",
        MAINTIDOC_CA=str(Path("secrets/demo/ca.pem").resolve()),
    )
    with pytest.MonkeyPatch.context() as patch:
        for name, value in env.items():
            patch.setenv(name, value)
        with db() as connection:
            assert connection.execute("SELECT current_database() AS db").fetchone()["db"] == "maintidoc_demo"
        for command in (["alembic", "upgrade", "head"], ["scripts.seed_demo"]):
            subprocess.run([sys.executable, "-m", *command], check=True, timeout=30)
        processes = Processes(os.environ.copy(), tmp_path_factory.mktemp("maintidoc-runtime"))
        try:
            processes.inference()
            processes.mcp()
            processes.api()
            processes.worker()
            yield processes
        finally:
            for name in list(processes.children):
                processes.stop(name)


@contextmanager
def api(runtime, user_id="tech-pumps"):
    import httpx

    with httpx.Client(
        base_url="https://127.0.0.1:58000",
        verify=ssl.create_default_context(cafile=runtime.environment["MAINTIDOC_CA"]),
        timeout=75, trust_env=False,
    ) as client:
        response = client.post("/api/session", json={
            "user_id": user_id, "password": runtime.environment["PASSWORD_" + user_id.upper().replace("-", "_")],
        })
        response.raise_for_status()
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        yield client


def ticket(client, *, history=False):
    response = client.post("/api/requests", data={
        "action": "ticket", "question": "Inspecter la disponibilité du manuel de démonstration.",
        "equipment_id": "DEMO-P01", "history": str(history).lower(),
    })
    response.raise_for_status()
    data = response.json()
    assert data["status"] == "pending_approval", data
    return data


def decision(data):
    draft = data["proposed_action"]
    return f"/api/tickets/drafts/{draft['draft_id']}", {
        key: draft[key] for key in ("draft_hash", "draft_version")
    }


def database_state(request_id):
    from core.security.database import db

    with db() as connection:
        return connection.execute(
            """SELECT r.mcp_calls,r.model_calls,r.state,r.remaining_ms,
               (SELECT COUNT(*) FROM tickets t JOIN approvals a ON a.id=t.approval_id
               JOIN drafts d ON d.id=a.draft_id WHERE d.request_id=r.id) AS tickets
               FROM requests r WHERE r.id=%s""", (request_id,),
        ).fetchone()


def test_real_reads_and_concurrent_approval(runtime):
    from core.security.database import db

    # Keep this seeded ticket in the bounded history when test volumes are reused.
    with db() as connection:
        connection.execute("UPDATE tickets SET created_at=clock_timestamp() WHERE id='DEMO-TKT-01'")
    with api(runtime) as client:
        pending = ticket(client, history=True)
        result = client.get(f"/api/requests/{pending['request_id']}/history").json()
        assert result["interventions"][0]["intervention_id"] == "DEMO-INT-01"
        assert any(item["ticket_id"] == "DEMO-TKT-01" for item in result["tickets"])
        assert database_state(pending["request_id"])["mcp_calls"] == 2
        route, payload = decision(pending)
        with ThreadPoolExecutor(2) as executor:
            operations = [executor.submit(client.post, route + "/approve", json=payload) for _ in range(2)]
            responses = [operation.result().json() for operation in operations]
        assert [result["status"] for result in responses] == ["completed", "completed"], responses
        assert responses[0]["ticket_id"] == responses[1]["ticket_id"]
        state = database_state(pending["request_id"])
        assert state["tickets"] == 1 and state["mcp_calls"] == 3


def test_t06_missing_and_t07_stale_mcp_approval(runtime):
    from core.security.approvals import approve, token_for
    from core.security.database import db
    from core.workflow.state import activate
    from schemas.maintenance import Decision
    from services.mcp_maintenance.client import ToolRefused, call

    with api(runtime) as client:
        pending = ticket(client)
        route, payload = decision(pending)
        request_id = pending["request_id"]
        with db() as connection:
            request = connection.execute("SELECT * FROM requests WHERE id=%s", (request_id,)).fetchone()
            original = connection.execute("SELECT * FROM drafts WHERE request_id=%s", (request_id,)).fetchone()
            activate(connection, request_id, "creating")
        args = {key: original[key] for key in ("equipment_id", "title", "description")}
        with pytest.raises(ToolRefused):
            asyncio.run(call(request, "create_ticket", args | {"approval_token": "0" * 64},
                             idempotency_key=str(original["idempotency_key"])))
        with db() as connection:
            connection.execute(
                "UPDATE requests SET state='pending_approval',deadline=NULL WHERE id=%s", (request_id,),
            )
            approval_id = approve(connection, "tech-pumps", original, Decision.model_validate(payload))
        edited = client.patch(route, json={
            "draft_version": original["version"], "title": "Brouillon de démonstration modifié",
            "description": original["description"],
        })
        assert edited.status_code == 200
        assert client.post(route + "/approve", json=payload).status_code == 409
        with db() as connection:
            current = connection.execute("SELECT * FROM drafts WHERE request_id=%s", (request_id,)).fetchone()
            activate(connection, request_id, "creating")
        with pytest.raises(ToolRefused):
            asyncio.run(call(
                request, "create_ticket", args | {"title": current["title"], "approval_token": token_for(approval_id)},
                idempotency_key=str(original["idempotency_key"]),
            ))
        _, new_decision = decision(edited.json())
        with db() as connection:
            expired_approval = approve(connection, "tech-pumps", current, Decision.model_validate(new_decision))
            connection.execute(
                "UPDATE approvals SET expires=clock_timestamp()-interval '1 second' WHERE id=%s",
                (expired_approval,),
            )
        with pytest.raises(ToolRefused):
            asyncio.run(call(
                request, "create_ticket",
                args | {"title": current["title"], "approval_token": token_for(expired_approval)},
                idempotency_key=str(current["idempotency_key"]),
            ))
        state = database_state(request_id)
        assert state["tickets"] == 0 and state["mcp_calls"] == 3


def test_t09_restart_then_revocation(runtime):
    with api(runtime) as client, api(runtime, "manager-demo") as manager, api(runtime, "admin-demo") as admin:
        client.headers["Connection"] = "close"
        manager.headers["Connection"] = "close"
        admin.headers["Connection"] = "close"
        pending = ticket(client)
        independent = ticket(manager)
        runtime.stop("api")
        runtime.api(health_path="/api/health")
        route, payload = decision(independent)
        restored = manager.post(route + "/approve", json=payload).json()
        assert restored.get("ticket_id"), restored
        membership = "/api/admin/users/tech-pumps/groups"
        assert admin.put(membership, json={"groups": []}).status_code == 200
        try:
            route, payload = decision(pending)
            assert client.post(route + "/approve", json=payload).status_code == 403
            assert database_state(pending["request_id"])["tickets"] == 0
        finally:
            admin.put(membership, json={"groups": ["grp-pumps"]}).raise_for_status()


def test_t08_mcp_retry_reconciles_same_ticket(runtime):
    from core.security.approvals import approve, token_for
    from core.security.database import db
    from core.workflow.state import activate
    from schemas.maintenance import Decision
    from services.mcp_maintenance.client import call

    with api(runtime) as client:
        pending = ticket(client)
        route, decision_data = decision(pending)
        request_id = pending["request_id"]
        with db() as connection:
            request = connection.execute("SELECT * FROM requests WHERE id=%s", (request_id,)).fetchone()
            draft = connection.execute("SELECT * FROM drafts WHERE request_id=%s", (request_id,)).fetchone()
            approval_id = approve(connection, "tech-pumps", draft, Decision.model_validate(decision_data))
            activate(connection, request_id, "creating")

        arguments = {key: draft[key] for key in ("equipment_id", "title", "description")}
        arguments["approval_token"] = token_for(approval_id)
        key = str(draft["idempotency_key"])
        first = asyncio.run(call(request, "create_ticket", arguments, idempotency_key=key))
        retry = asyncio.run(call(request, "create_ticket", arguments, idempotency_key=key))
        assert first["ticket_id"] == retry["ticket_id"]

        confirmation = client.post(route + "/approve", json=decision_data).json()
        assert confirmation["ticket_id"] == first["ticket_id"]
        state = database_state(request_id)
        assert state["tickets"] == 1 and state["mcp_calls"] == 2


def test_t11_budget_t12_mcp_unavailable(runtime):
    from core.security.database import db

    with api(runtime) as client:
        pending = ticket(client)
        route, payload = decision(pending)
        with db() as connection:
            connection.execute("UPDATE requests SET mcp_calls=3 WHERE id=%s", (pending["request_id"],))
        result = client.post(route + "/approve", json=payload).json()
        assert result["status"] == "failed" and not result["ticket_id"]
        assert database_state(pending["request_id"])["mcp_calls"] == 3
        runtime.stop("mcp-maintenance")
        try:
            failed = client.post("/api/requests", data={
                "question": "Consulter l’historique", "action": "history", "equipment_id": "DEMO-P01",
            }).json()
            assert failed["status"] == "failed"
            assert failed["error"]["code"] == "service_unavailable"
            assert database_state(failed["request_id"])["tickets"] == 0
        finally:
            runtime.mcp()
        resumed = client.post(f"/api/requests/{failed['request_id']}/resume", content=b"")
        resumed.raise_for_status()
        assert resumed.json()["status"] == "completed", resumed.json()
        assert database_state(failed["request_id"])["mcp_calls"] == 2


def test_t11_model_and_active_time_limits(runtime):
    from core.security.database import db
    from core.workflow.state import BudgetExceeded, activate, remaining, reserve

    with api(runtime) as client:
        pending = ticket(client)
        request_id = pending["request_id"]
        with db() as connection:
            activate(connection, request_id, "creating")
        assert 0 < remaining(request_id) <= 60
        for _ in range(6):
            reserve(request_id, "model")
        with pytest.raises(BudgetExceeded):
            reserve(request_id, "model")

        with db() as connection:
            connection.execute(
                "UPDATE requests SET deadline=clock_timestamp()-interval '1 second' WHERE id=%s",
                (request_id,),
            )
        with pytest.raises(BudgetExceeded):
            remaining(request_id)
        with pytest.raises(BudgetExceeded):
            reserve(request_id, "mcp")
        state = database_state(request_id)
        assert state["model_calls"] == 6 and state["mcp_calls"] == 0


def test_document_fixture_acl_abstention_and_clarification(runtime):
    import io

    import pymupdf
    from PIL import Image

    with api(runtime) as client, api(runtime, "tech-compressors") as other, api(runtime, "admin-demo") as admin:
        canvas = Image.new("RGB", (100, 100), "pink")
        stream = io.BytesIO()
        canvas.save(stream, "PNG")
        photo = stream.getvalue()
        with pymupdf.open() as doc:
            page = doc.new_page()
            page.insert_text((72, 90), "Manuel fictif pompe. Le voyant documentaire indique la disponibilite.")
            page.insert_image(pymupdf.Rect(80, 120, 180, 220), stream=photo)
            page.insert_text((85, 240), "Figure 1. Voyant fictif de demonstration.")
            pdf = doc.tobytes()
        result = admin.post("/api/admin/documents", data={
            "title": "Manuel fictif fixture", "license": "fixture synthétique", "family": "pompes",
            "group_ids": "grp-pumps",
        }, files={"pdf": ("fixture.pdf", pdf, "application/pdf")})
        assert result.status_code == 202, result.text
        document = "/api/admin/documents/" + result.json()["job_id"]
        try:
            for _ in range(40):
                status = admin.get(document).json()["status"]
                if status in {"published", "failed"}:
                    break
                time.sleep(.3)
            assert status == "published"
            query = {"question": "Que signifie le voyant documentaire ?", "equipment_id": "DEMO-P01"}
            answer = client.post("/api/requests", data=query).json()
            assert answer["status"] == "answered" and answer["citations"], answer
            for entry in answer["citations"]:
                proof = "/api/evidence/" + entry["element_id"]
                assert client.get(proof).status_code == 200
                assert other.get(proof).status_code == 403
            assert other.post("/api/requests", data={"question": query["question"]}).json()["status"] == "insufficient_evidence"
            unclear = client.post("/api/requests", data=query,
                                  files={"photo": ("image.png", photo, "image/png")}).json()
            assert unclear["status"] == "needs_clarification", unclear
            assert admin.put(document + "/groups", json={"groups": []}).status_code == 200
            assert client.get(proof).status_code == 403
            assert client.get("/api/requests/" + answer["request_id"]).json()["status"] == "insufficient_evidence"
        finally:
            admin.delete(document).raise_for_status()


def test_san_user_assets(runtime):
    from core.ingestion.extract import clean_image, extract_pdf
    from core.retrieval.search import retrieve
    from scripts.prepare_san import page_copy

    folder = Path("docs/MaintiDoc_SAN")
    manual = folder / "Manuel_Maintenance_SAN_Projet_Integrateur.pdf"
    if not manual.is_file():
        pytest.skip("Dossier de documents utilisateur absent.")
    with pytest.raises(ValueError):
        extract_pdf(manual.read_bytes())
    prepared = page_copy(manual)
    figures = [item for item in extract_pdf(prepared) if item.kind == "figure"]
    assert figures and all(item.page >= 1 and item.image for item in figures)
    for number in range(1, 6):
        assert any(
            item.page == number + 1 and item.text.startswith(f"FIG-{number:02d}")
            for item in figures
        )
    photos = sorted(folder.glob("*.png"))
    assert photos and all(clean_image(photo.read_bytes()) for photo in photos)
    photo = Path("evaluation/assets/san-lab-2000-photo-test.png")
    assert clean_image(photo.read_bytes())
    with api(runtime) as client, api(runtime, "tech-compressors") as other, api(runtime, "admin-demo") as admin:
        uploaded = admin.post("/api/admin/documents", data={
            "title": "Manuel Maintenance SAN-LAB 2000",
            "license": "fourni par l’utilisateur pour ses essais locaux",
            "family": "san", "group_ids": "grp-pumps",
        }, files={"pdf": ("Manuel_Maintenance_SAN_pages.pdf", prepared, "application/pdf")})
        assert uploaded.status_code == 202, uploaded.text
        job = uploaded.json()
        endpoint = "/api/admin/documents/" + job["job_id"]
        try:
            for _ in range(150):
                status = admin.get(endpoint).json()["status"]
                if status in {"published", "failed"}:
                    break
                time.sleep(.35)
            assert status == "published"
            figure_question = "Sur FIG-02, combien de chemins relient les HBA aux contrôleurs ?"
            choices = retrieve("tech-pumps", figure_question, None, None)
            assert any(
                str(item["document_id"]) == job["document_id"] and item["kind"] == "figure"
                and item["page"] == 3 and item["body"].startswith("FIG-02")
                for item in choices
            )
            assert all(
                str(item["document_id"]) != job["document_id"]
                for item in retrieve("tech-compressors", figure_question, None, None)
            )
            fields = {"question": "Quelle architecture décrit le manuel de maintenance SAN ?"}
            answer = client.post("/api/requests", data=fields).json()
            assert answer["status"] == "answered", answer
            relevant = [row for row in answer["citations"] if row["document_id"] == job["document_id"]]
            assert relevant, answer
            for row in relevant:
                path = "/api/evidence/" + row["element_id"]
                assert client.get(path).status_code == 200
                assert other.get(path).status_code == 403
            visual = client.post("/api/requests", data=fields, files={
                "photo": (photo.name, photo.read_bytes(), "image/png"),
            }).json()
            assert visual["status"] == "needs_clarification", visual
        finally:
            admin.delete(endpoint).raise_for_status()


def test_operations_metrics_are_aggregated_and_admin_only(runtime):
    route = "/api/admin/operations"
    with api(runtime, "tech-pumps") as client:
        assert client.get(route).status_code == 403
        response = client.post("/api/requests", data={
            "question": "Consulter l'historique.", "action": "history", "equipment_id": "DEMO-P01",
        })
        response.raise_for_status()
        assert response.json()["status"] == "completed"
    with api(runtime, "admin-demo") as client:
        response = client.get(route)
        response.raise_for_status()
        report = response.json()
        assert set(report) == {"requests", "documents", "audit_events"}
        assert any(
            row["state"] == "completed" and row["count"] > 0 for row in report["requests"]
        )
        assert any(
            row["event"] == "mcp.history" and row["result"] == "ok" and row["count"] > 0
            for row in report["audit_events"]
        )
        for name, fields in (
            ("requests", {"state", "count"}),
            ("documents", {"status", "count"}),
            ("audit_events", {"event", "result", "count"}),
        ):
            assert all(set(row) == fields for row in report[name])


def test_streamlit_history(runtime):
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    script = Path(__file__).resolve().parents[2] / "apps" / "ui" / "app.py"
    ui = AppTest.from_file(script).run(timeout=20)
    assert not ui.exception
    ui.text_input[0].set_value("tech-pumps")
    ui.text_input[1].set_value(runtime.environment["PASSWORD_TECH_PUMPS"])
    ui.button[0].click().run(timeout=25)
    assert not ui.exception
    ui.text_area[0].set_value("Consulter l’historique de la pompe de démonstration.")
    ui.selectbox[0].select("Consulter l’historique")
    ui.text_input[0].set_value("DEMO-P01")
    next(button for button in ui.button if button.label == "Envoyer").click().run(timeout=60)
    assert not ui.exception
    assert any("Historique de maintenance disponible" in text.value for text in ui.text)
