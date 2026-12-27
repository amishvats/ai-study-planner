import io

import pytest
from pypdf import PdfWriter

from app.llm import LLMError, get_llm
from app.main import app
from app.schemas.extraction import ExtractedTopic, ExtractedUnit, SyllabusExtraction
from tests.conftest import make_user, seed_student

TEXT = "Unit 1: Trees. Binary trees, BST, AVL trees. Unit 2: Graphs. BFS, DFS, shortest paths."


class FakeLLM:
    def __init__(self, result: SyllabusExtraction | None = None, error: LLMError | None = None):
        self.result, self.error, self.calls = result, error, []

    async def complete_json(self, *, system, user, schema):
        self.calls.append((system, user))
        if self.error:
            raise self.error
        return self.result


def topic(title, minutes=45, difficulty=2):
    return ExtractedTopic(title=title, estimated_minutes=minutes, difficulty=difficulty)


MESSY = SyllabusExtraction(units=[
    ExtractedUnit(title="  Trees ", topics=[topic("Binary trees"), topic("binary TREES"), topic("  "), topic("BST", 60, 3)]),
    ExtractedUnit(title="Empty unit", topics=[]),
    ExtractedUnit(title="Graphs", topics=[topic("BFS"), topic("DFS")]),
])


@pytest.fixture
def fake_llm():
    llm = FakeLLM(MESSY)
    app.dependency_overrides[get_llm] = lambda: llm
    yield llm
    app.dependency_overrides.pop(get_llm, None)


def pdf_with_text(text: str) -> bytes:
    """A tiny valid PDF with one line of real, selectable text."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)


def blank_pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(612, 792)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


async def test_preview_cleans_the_answer_and_saves_nothing(client, fake_llm):
    h, sid = await seed_student(client, topics=1)
    r = await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=h)
    assert r.status_code == 200
    units = r.json()["units"]
    assert [u["title"] for u in units] == ["Trees", "Graphs"]                 # empty unit dropped, whitespace trimmed
    assert [t["title"] for t in units[0]["topics"]] == ["Binary trees", "BST"]  # duplicate and blank topic dropped
    assert "DS" in fake_llm.calls[0][1] and TEXT in fake_llm.calls[0][1]        # the subject name is sent as context
    assert len((await client.get(f"/subjects/{sid}/units", headers=h)).json()) == 1   # still only the seeded unit


async def test_preview_validates_input_and_ownership(client, fake_llm):
    a, sid = await seed_student(client)
    b = await make_user(client, "b@example.com", "B")
    assert (await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": "short"}, headers=a)).status_code == 422
    assert (await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": "x" * 40_001}, headers=a)).status_code == 422
    assert (await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=b)).status_code == 404
    assert (await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT})).status_code == 401
    assert fake_llm.calls == []                                                 # none of those reached the AI


async def test_no_topics_found_is_a_clear_422(client):
    llm = FakeLLM(SyllabusExtraction(units=[ExtractedUnit(title="x", topics=[])]))
    app.dependency_overrides[get_llm] = lambda: llm
    try:
        h, sid = await seed_student(client)
        r = await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=h)
    finally:
        app.dependency_overrides.pop(get_llm, None)
    assert r.status_code == 422 and "No study topics" in r.json()["detail"]


async def test_ai_failures_reach_the_client_as_normal_errors(client):
    app.dependency_overrides[get_llm] = lambda: FakeLLM(error=LLMError("busy, retry in a minute", 429))
    try:
        h, sid = await seed_student(client)
        r = await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=h)
    finally:
        app.dependency_overrides.pop(get_llm, None)
    assert r.status_code == 429 and r.json() == {"detail": "busy, retry in a minute"}


async def test_without_an_api_key_the_client_is_told_how_to_fix_it(client):
    h, sid = await seed_student(client)            # no override: the real get_llm runs, and the key is empty in tests
    r = await client.post(f"/subjects/{sid}/syllabus/preview", json={"text": TEXT}, headers=h)
    assert r.status_code == 503 and "OPENROUTER_API_KEY" in r.json()["detail"]


async def test_import_appends_units_after_existing_ones(client):
    h, sid = await seed_student(client, topics=2)                               # existing "Unit 1"
    body = {"units": [
        {"title": "Trees", "topics": [{"title": "BST", "estimated_minutes": 60, "difficulty": 3}, {"title": "AVL"}]},
        {"title": "Graphs", "topics": [{"title": "BFS"}]},
    ]}
    r = await client.post(f"/subjects/{sid}/syllabus/import", json=body, headers=h)
    assert r.status_code == 201
    assert [u["number"] for u in r.json()] == [2, 3]
    units = (await client.get(f"/subjects/{sid}/units", headers=h)).json()
    assert [u["title"] for u in units] == ["Unit 1", "Trees", "Graphs"]
    assert [(t["title"], t["estimated_minutes"], t["order"]) for t in units[1]["topics"]] == [("BST", 60, 0), ("AVL", 45, 1)]


async def test_import_validation_and_ownership(client):
    a, sid = await seed_student(client)
    b = await make_user(client, "b@example.com", "B")
    ok = {"units": [{"title": "T", "topics": [{"title": "x"}]}]}
    assert (await client.post(f"/subjects/{sid}/syllabus/import", json={"units": []}, headers=a)).status_code == 422
    assert (await client.post(f"/subjects/{sid}/syllabus/import", json={"units": [{"title": "T", "topics": [{"title": "x", "estimated_minutes": 1}]}]}, headers=a)).status_code == 422
    assert (await client.post(f"/subjects/{sid}/syllabus/import", json=ok, headers=b)).status_code == 404
    assert len((await client.get(f"/subjects/{sid}/units", headers=a)).json()) == 1       # nothing slipped in


async def test_imported_topics_can_be_planned(client):
    h, sid = await seed_student(client, topics=0)
    await client.post(f"/subjects/{sid}/syllabus/import", headers=h, json={"units": [{"title": "T", "topics": [{"title": "a"}, {"title": "b"}]}]})
    r = await client.post("/schedule/generate", json={"mode": "normal", "study_until": "2027-01-10"}, headers=h)
    assert r.status_code == 200 and r.json()["sessions_created"] > 0


async def test_extract_text_from_a_real_pdf(client):
    h, sid = await seed_student(client)
    r = await client.post(f"/subjects/{sid}/syllabus/extract-text", headers=h, files={"file": ("syllabus.pdf", pdf_with_text("Unit 1 Binary trees and graphs"), "application/pdf")})
    assert r.status_code == 200 and "Binary trees and graphs" in r.json()["text"]


async def test_scanned_pdf_gets_an_honest_message(client):
    h, sid = await seed_student(client)
    r = await client.post(f"/subjects/{sid}/syllabus/extract-text", headers=h, files={"file": ("scan.pdf", blank_pdf(), "application/pdf")})
    assert r.status_code == 422 and "no selectable text" in r.json()["detail"]


async def test_extract_text_accepts_txt_and_rejects_other_things(client):
    h, sid = await seed_student(client)
    url = f"/subjects/{sid}/syllabus/extract-text"
    ok = await client.post(url, headers=h, files={"file": ("s.txt", TEXT.encode(), "text/plain")})
    assert ok.status_code == 200 and ok.json()["text"] == TEXT
    assert (await client.post(url, headers=h, files={"file": ("pic.png", b"\x89PNG....", "image/png")})).status_code == 422
    assert (await client.post(url, headers=h, files={"file": ("bad.pdf", b"%PDF-1.4 garbage", "application/pdf")})).status_code == 422
    assert (await client.post(url, headers=h, files={"file": ("s.txt", b"x" * (10 * 1024 * 1024 + 1), "text/plain")})).status_code == 413
