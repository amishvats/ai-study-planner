import pytest

from app.llm import LLMError, get_llm
from app.main import app
from app.schemas.pyq import MatchedQuestion, PyqExtraction
from app.services.pyq import paper_weights
from tests.conftest import make_user, seed_student

PAPER = "Q1. Explain binary search trees (10 marks). Q2. Define a graph (5 marks). Q3. Write BFS (5 marks)."


class FakeLLM:
    def __init__(self, questions=None, error=None):
        self.questions, self.error, self.calls = questions or [], error, []

    async def complete_json(self, *, system, user, schema):
        self.calls.append(user)
        if self.error:
            raise self.error
        return PyqExtraction(questions=self.questions)


def q(text, topic_id, marks=0):
    return MatchedQuestion(question=text, marks=marks, topic_id=topic_id)


def use_llm(llm):
    app.dependency_overrides[get_llm] = lambda: llm


@pytest.fixture(autouse=True)
def reset_llm():
    yield
    app.dependency_overrides.pop(get_llm, None)


async def topic_ids(client, h, sid):
    return [t["id"] for u in (await client.get(f"/subjects/{sid}/units", headers=h)).json() for t in u["topics"]]


async def scores(client, h, sid):
    return {t["id"]: t["pyq_score"] for u in (await client.get(f"/subjects/{sid}/units", headers=h)).json() for t in u["topics"]}


# ---- the maths ----
def test_paper_weights_are_percent_of_the_paper():
    assert paper_weights([(1, 10), (1, 5), (2, 5)]) == {1: 75.0, 2: 25.0}


def test_missing_marks_count_as_the_typical_question():
    w = paper_weights([(1, 10), (2, None), (3, 10)])        # unknown marks -> median (10)
    assert w == {1: pytest.approx(100 / 3), 2: pytest.approx(100 / 3), 3: pytest.approx(100 / 3)}


def test_paper_with_no_marks_at_all_counts_questions_equally():
    assert paper_weights([(1, None), (1, None), (2, None)]) == {1: pytest.approx(200 / 3), 2: pytest.approx(100 / 3)}


# ---- preview ----
async def test_preview_matches_questions_and_treats_invented_ids_as_unmatched(client):
    h, sid = await seed_student(client, topics=3)
    a, b, _ = await topic_ids(client, h, sid)
    llm = FakeLLM([q("BSTs", a, 10), q("Graph", b, 5), q("Mystery", 99999, 5), q("None fits", 0), q("   ", a)])
    use_llm(llm)
    r = await client.post(f"/subjects/{sid}/pyq/preview", json={"text": PAPER}, headers=h)
    assert r.status_code == 200
    body = r.json()
    assert [x["topic_id"] for x in body["questions"]] == [a, b, 0, 0]          # blank question dropped, bad id -> 0
    assert body["questions"][0]["topic_title"] == "Topic 1" and body["questions"][0]["unit_title"] == "Unit 1"
    assert body["unmatched"] == 2
    assert f"{a}: Unit 1 > Topic 1" in llm.calls[0]                             # the topic list is given to the AI
    assert (await scores(client, h, sid)) == {t: 0 for t in (a, b, _)}          # nothing saved


async def test_preview_needs_topics_and_valid_input_and_ownership(client):
    h, sid = await seed_student(client, topics=0)
    use_llm(FakeLLM([q("x", 1)]))
    assert (await client.post(f"/subjects/{sid}/pyq/preview", json={"text": PAPER}, headers=h)).status_code == 422
    h2, sid2 = await seed_student(client, "c@example.com", topics=2)
    b = await make_user(client, "b@example.com", "B")
    assert (await client.post(f"/subjects/{sid2}/pyq/preview", json={"text": "short"}, headers=h2)).status_code == 422
    assert (await client.post(f"/subjects/{sid2}/pyq/preview", json={"text": PAPER}, headers=b)).status_code == 404


async def test_preview_with_no_questions_found(client):
    h, sid = await seed_student(client, topics=2)
    use_llm(FakeLLM([]))
    r = await client.post(f"/subjects/{sid}/pyq/preview", json={"text": PAPER}, headers=h)
    assert r.status_code == 422 and "No questions" in r.json()["detail"]


async def test_ai_errors_pass_through(client):
    h, sid = await seed_student(client, topics=2)
    use_llm(FakeLLM(error=LLMError("busy", 429)))
    r = await client.post(f"/subjects/{sid}/pyq/preview", json={"text": PAPER}, headers=h)
    assert (r.status_code, r.json()["detail"]) == (429, "busy")


# ---- import, scores, delete ----
async def test_import_sets_weights_from_marks(client):
    h, sid = await seed_student(client, topics=3)
    a, b, c = await topic_ids(client, h, sid)
    body = {"filename": "2023.pdf", "year": 2023, "questions": [
        {"question": "BST", "marks": 10, "topic_id": a}, {"question": "BST again", "marks": 5, "topic_id": a}, {"question": "Graph", "marks": 5, "topic_id": b}]}
    r = await client.post(f"/subjects/{sid}/pyq/import", json=body, headers=h)
    assert r.status_code == 201 and r.json()["questions"] == 3 and r.json()["year"] == 2023
    assert await scores(client, h, sid) == {a: 75.0, b: 25.0, c: 0.0}


async def test_two_papers_add_up_and_deleting_one_recalculates(client):
    h, sid = await seed_student(client, topics=2)
    a, b = await topic_ids(client, h, sid)
    first = (await client.post(f"/subjects/{sid}/pyq/import", headers=h, json={"questions": [{"question": "x", "marks": 10, "topic_id": a}, {"question": "y", "marks": 10, "topic_id": b}]})).json()
    second = (await client.post(f"/subjects/{sid}/pyq/import", headers=h, json={"questions": [{"question": "z", "marks": 8, "topic_id": b}]})).json()
    assert await scores(client, h, sid) == {a: 50.0, b: 150.0}
    assert [d["id"] for d in (await client.get(f"/subjects/{sid}/pyq", headers=h)).json()] == [second["id"], first["id"]]

    assert (await client.delete(f"/subjects/{sid}/pyq/{second['id']}", headers=h)).status_code == 204
    assert await scores(client, h, sid) == {a: 50.0, b: 50.0}
    assert (await client.delete(f"/subjects/{sid}/pyq/{first['id']}", headers=h)).status_code == 204
    assert await scores(client, h, sid) == {a: 0.0, b: 0.0}


async def test_import_rejects_foreign_topics_and_bad_input(client):
    a_h, a_sid = await seed_student(client, "a@example.com", topics=2)
    b_h, b_sid = await seed_student(client, "b@example.com", topics=2)
    mine = (await topic_ids(client, a_h, a_sid))[0]
    theirs = (await topic_ids(client, b_h, b_sid))[0]
    url = f"/subjects/{a_sid}/pyq/import"
    assert (await client.post(url, headers=a_h, json={"questions": [{"question": "x", "topic_id": theirs}]})).status_code == 422
    assert (await client.post(url, headers=a_h, json={"questions": []})).status_code == 422
    assert (await client.post(url, headers=a_h, json={"questions": [{"question": "x", "topic_id": 0}]})).status_code == 422
    assert (await client.post(url, headers=a_h, json={"year": 1800, "questions": [{"question": "x", "topic_id": mine}]})).status_code == 422
    assert (await client.post(url, headers=b_h, json={"questions": [{"question": "x", "topic_id": mine}]})).status_code == 404
    assert (await client.get(f"/subjects/{a_sid}/pyq", headers=a_h)).json() == []


async def test_other_users_cannot_list_or_delete_papers(client):
    h, sid = await seed_student(client, topics=1)
    a = (await topic_ids(client, h, sid))[0]
    doc = (await client.post(f"/subjects/{sid}/pyq/import", headers=h, json={"questions": [{"question": "x", "topic_id": a}]})).json()
    b = await make_user(client, "b@example.com", "B")
    assert (await client.get(f"/subjects/{sid}/pyq", headers=b)).status_code == 404
    assert (await client.delete(f"/subjects/{sid}/pyq/{doc['id']}", headers=b)).status_code == 404
    assert (await client.delete(f"/subjects/{sid}/pyq/99999", headers=h)).status_code == 404
    assert len((await client.get(f"/subjects/{sid}/pyq", headers=h)).json()) == 1


async def test_weights_drive_crash_mode(client):
    h, sid = await seed_student(client, topics=4, minutes=60)
    ids = await topic_ids(client, h, sid)
    await client.post(f"/subjects/{sid}/pyq/import", headers=h, json={"questions": [
        {"question": "q1", "marks": 14, "topic_id": ids[0]}, {"question": "q2", "marks": 4, "topic_id": ids[1]}, {"question": "q3", "marks": 2, "topic_id": ids[2]}]})
    preview = (await client.get("/schedule/crash-preview?coverage_percent=70", headers=h)).json()
    assert [t["topic_id"] for t in preview["topics"] if t["selected"]] == [ids[0]]       # 70% of the marks sit in one topic
    assert preview["subjects_without_data"] == []
