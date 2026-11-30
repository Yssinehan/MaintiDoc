"""Structural acceptance tests only; no claim of live ACL or ticket security."""
import unittest

from pydantic import ValidationError

from schemas.response import Citation, ResponseEnvelope, TicketDraft


def payload(**changes: object) -> dict[str, object]:
    data = {
        "request_id": "fixture-request", "trace_id": "fixture-trace",
        "status": "answered", "answer": "Réponse de fixture.", "citations": [],
        "uncertainties": [], "clarification_question": None, "proposed_action": None,
    }
    data.update(changes)
    return data


class ResponseContractTests(unittest.TestCase):
    def test_clarification_requires_question(self) -> None:
        for question in (None, "", " "):
            with self.subTest(question=question), self.assertRaises(ValidationError):
                ResponseEnvelope.model_validate(payload(
                    status="needs_clarification", clarification_question=question
                ))
        ResponseEnvelope.model_validate(payload(
            status="needs_clarification", clarification_question="Quel modèle ?"
        ))

    def test_pending_requires_draft(self) -> None:
        with self.assertRaises(ValidationError):
            ResponseEnvelope.model_validate(payload(status="pending_approval"))
        draft = TicketDraft(
            draft_id="fixture-draft", draft_version=1, draft_hash="0" * 64,
            equipment_id="DEMO-P01", title="Fixture", description="Brouillon fictif."
        )
        result = ResponseEnvelope.model_validate(payload(
            status="pending_approval", proposed_action=draft
        ))
        self.assertIsNone(result.ticket_id)

    def test_completed_does_not_imply_ticket(self) -> None:
        result = ResponseEnvelope.model_validate(payload(status="completed"))
        self.assertIsNone(result.ticket_id)
        ResponseEnvelope.model_validate(payload(status="completed", ticket_id="DEMO-TKT-01"))
        with self.assertRaises(ValidationError):
            ResponseEnvelope.model_validate(payload(ticket_id="invented"))

    def test_public_error_is_structured(self) -> None:
        with self.assertRaises(ValidationError):
            ResponseEnvelope.model_validate(payload(status="failed"))
        ResponseEnvelope.model_validate(payload(
            status="failed", error={"code": "UNAVAILABLE", "message": "Indisponible.",
                                    "retryable": True}
        ))
        with self.assertRaises(ValidationError):
            ResponseEnvelope.model_validate(payload(approval_token="forbidden-field"))

    def test_citation_requires_version_page_and_claims(self) -> None:
        citation = {"document_id": "fixture-doc", "document_version": "v1", "page": 1,
                    "element_id": "fixture-element", "claim_ids": ["fixture-claim"]}
        Citation.model_validate(citation)
        for changes in ({"page": 0}, {"page": "1"}, {"claim_ids": []},
                        {"document_version": ""}):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                Citation.model_validate(citation | changes)


if __name__ == "__main__":
    unittest.main()
