import pytest

pymupdf = pytest.importorskip("pymupdf")

from core.ingestion.extract import extract_pdf
from core.retrieval.search import fuse
from core.security.approvals import draft_hash


def test_hash_binds_exact_text_and_version():
    baseline = draft_hash("DEMO-P01", "Titre", "Description", 1)
    assert baseline == draft_hash("DEMO-P01", "Titre", "Description", 1)
    assert baseline != draft_hash("DEMO-P01", "Titre", "Description ", 1)
    assert baseline != draft_hash("DEMO-P01", "Titre", "Description", 2)
    assert baseline != draft_hash("DEMO-C01", "Titre", "Description", 1)


def test_pdf_preserves_page_and_bbox_and_refuses_active_document():
    with pymupdf.open() as document:
        document.new_page().insert_text(
            (55, 100), "MaintiDoc document fictif. Reperes du manuel de demonstration.",
        )
        elements = extract_pdf(document.tobytes())
        assert elements[0].page == 1
        assert elements[0].kind == "text"
        assert elements[0].bbox[0] == 55
        with pytest.raises(ValueError):
            extract_pdf(b"plain text")
        document.xref_set_key(document.pdf_catalog(), "OpenAction", "[0 /Fit]")
        with pytest.raises(ValueError, match="actif"):
            extract_pdf(document.tobytes())


def test_rrf_counts_a_duplicate_once_per_branch():
    assert fuse([["a", "a", "b"], ["b", "c"]]) == ["b", "a", "c"]
