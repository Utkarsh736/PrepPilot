"""Upload ingress bounds: size before parse, parser caps, chunk caps."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.rag import parser
from app.rag import sessions as sess


def _create(client: TestClient) -> str:
    r = client.post("/api/sessions")
    assert r.status_code == 200
    return r.json()["session_id"]


def test_oversized_upload_is_rejected_at_ingress(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "1024")
    with TestClient(app) as client:
        sid = _create(client)
        try:
            r = client.post(
                "/api/documents/upload",
                files={"file": ("big.txt", b"x" * 5000, "text/plain")},
                data={"session_id": sid, "doc_type": "other"},
            )
            assert r.status_code == 413
            assert "Maximum is 1024 bytes" in r.json()["detail"]
        finally:
            sess.delete_session(sid)


def test_pdf_page_limit_rejects_before_extraction(monkeypatch):
    from fpdf import FPDF

    monkeypatch.setenv("MAX_DOCUMENT_PAGES", "2")
    pdf = FPDF()
    for _ in range(3):
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        pdf.multi_cell(0, 8, "Some readable resume content on this page for parsing.")
    with pytest.raises(parser.ParseError, match="maximum is 2"):
        parser.parse_upload("resume.pdf", bytes(pdf.output()))


def test_parsed_text_char_limit(monkeypatch):
    monkeypatch.setenv("MAX_PARSED_TEXT_CHARS", "1024")
    with pytest.raises(parser.ParseError, match="too large"):
        parser.parse_upload("notes.txt", b"word " * 2000)


def test_chunk_limit_rejects_at_ingest(monkeypatch):
    monkeypatch.setenv("MAX_CHUNKS_PER_DOCUMENT", "2")
    text = " ".join(["A sufficiently detailed sentence about experience."] * 200)
    with TestClient(app) as client:
        sid = _create(client)
        try:
            r = client.post(
                "/api/documents/text",
                json={
                    "session_id": sid,
                    "text": text,
                    "doc_type": "other",
                    "name": "long.txt",
                },
            )
            assert r.status_code == 413
            assert "chunks" in r.json()["detail"]
        finally:
            sess.delete_session(sid)
