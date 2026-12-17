from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.llm.answer import Answer, GenerationError, Point, validate_answer
from backend.settings import ROOT, Settings


@pytest.fixture
def client(tmp_path):
    calls = []

    def generator(question, vehicle, chunks, settings):
        calls.append((question, vehicle, chunks))
        return Answer(status="answer", points=[Point(text=chunks[0]["text"], citations=[1])])

    with TestClient(create_app(replace(Settings(), index=tmp_path / "index.json"), generator)) as client:
        client.calls = calls
        yield client


def ask(client, question, model="W213", **vehicle):
    return client.post("/api/ask", json={"question": question, "vehicle": {"model_code": model, **vehicle}})


def test_catalog_and_static_frontend(client):
    data = client.get("/api/vehicles").json()["vehicles"]
    assert [v["documents"] for v in data] == [10, 10, 10]
    assert all(v["engines"] == [] for v in data)
    assert "ManualMate" in client.get("/").text


def test_sources_come_from_index_and_model_filter(client):
    data = ask(client, "Как долить моторное масло?", "X253").json()
    assert data["status"] == "answer" and len(client.calls) == 1
    assert all(s["doc_id"] in {f"D{n}" for n in range(21, 31)} for s in data["sources"])
    assert data["points"][0]["citations"] == [1]
    assert data["sources"][0]["text"] == client.calls[0][2][0]["text"]
    assert data["sources"][0]["matched_terms"]


def test_clarification_and_empty_context_skip_llm(client):
    assert ask(client, "Какое масло?").json()["status"] == "clarify"
    assert ask(client, "ксенофобия").json()["status"] == "no_context"
    assert client.calls == []


@pytest.mark.parametrize("question", ["", "   ", "x" * 501, None, 42])
def test_question_validation(client, question):
    response = ask(client, question)
    assert response.status_code == 400 and response.json() == {"error": "question_invalid"}


def test_unknown_vehicle_engine_and_invalid_json(client):
    assert ask(client, "масло", "BMW").status_code == 404
    assert ask(client, "масло", engine="M264").status_code == 404
    assert client.post("/api/ask", content="{broken", headers={"Content-Type": "application/json"}).status_code == 400


def test_llm_failure_is_503_and_not_refusal(tmp_path):
    def fail(*args):
        raise GenerationError("test")
    with TestClient(create_app(replace(Settings(), index=tmp_path / "index.json"), fail)) as client:
        result = ask(client, "Как долить моторное масло?")
        assert result.status_code == 503
        assert result.json() == {"error": "service_unavailable"}


def test_llm_refusal_keeps_searched_documents(tmp_path):
    with TestClient(create_app(replace(Settings(), index=tmp_path / "index.json"), lambda *args: Answer(status="no_context", points=[]))) as client:
        data = ask(client, "Сколько стоит долив моторного масла?").json()
        assert data["status"] == "no_context" and len(data["searched"]) == 10


def test_no_index_503_and_health(tmp_path, monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, json={"models": []}, request=httpx.Request("GET", "http://test")))
    with TestClient(create_app(replace(Settings(), corpus=tmp_path / "missing"))) as client:
        assert client.get("/api/vehicles").status_code == 503
        assert ask(client, "сервис").status_code == 503
        assert client.get("/api/health").json()["status"] == "degraded"


def test_cors(client):
    response = client.options("/api/ask", headers={"Origin": "http://localhost:8080", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:8080"
    assert "access-control-allow-origin" not in client.get("/api/vehicles", headers={"Origin": "https://unrelated.example"}).headers


@pytest.mark.parametrize("data", [
    {"status": "answer", "points": []},
    {"status": "answer", "points": [{"text": "масло", "citations": [2]}]},
    {"status": "answer", "points": [{"text": "15 литров", "citations": [1]}]},
    {"status": "no_context", "points": [{"text": "масло", "citations": [1]}]},
])
def test_generation_validation(data):
    with pytest.raises(GenerationError):
        validate_answer(data, [{"text": "Моторное масло"}])


def test_metadata_numbers_are_valid_but_new_quantities_are_not():
    chunk = {"text": "Моторное масло", "title": "C-класс W205", "page": 407}
    result = {"status": "answer", "points": [{"text": "Для W205 см. страницу 407 в источнике 1.", "citations": [1]}]}
    assert validate_answer(result, [chunk]).status == "answer"
    result["points"][0]["text"] = "Добавьте 1 литр масла."
    with pytest.raises(GenerationError):
        validate_answer(result, [chunk])


def test_grouped_service_intervals_validate_as_complete_numbers():
    chunk = {"text": "Рекомендованный интервал: 15 000 км или 1 год.", "page": None}
    result = {"status": "answer", "points": [{"text": "Интервал 15000 км или 1 год.", "citations": [1]}]}
    assert validate_answer(result, [chunk]).status == "answer"
    result["points"][0]["text"] = "Интервал 1 000 км."
    with pytest.raises(GenerationError):
        validate_answer(result, [chunk])


def test_service_sources_and_engine_applicability(tmp_path):
    settings = replace(Settings(), service_corpus=ROOT / "corpus/service-ru.jsonl", index=tmp_path / "index.json")

    def generator(question, vehicle, chunks, settings):
        return Answer(status="answer", points=[Point(text=chunks[0]["text"], citations=[1])])

    with TestClient(create_app(settings, generator)) as client:
        catalog = client.get("/api/vehicles").json()
        assert catalog["total_documents"] == 93
        e_class = next(v for v in catalog["vehicles"] if v["model_code"] == "W213")
        assert e_class["documents"] == 43
        assert {"M274", "OM654"} <= {e["code"] for e in e_class["engines"]}
        plan = ask(client, "У меня GLC X253, пробег 75 000 км. Что делать на ТО?", "X253").json()
        assert plan["status"] == "clarify" and "последнего ТО" in plan["message"]
        transfer_option = next(o for o in plan["options"] if "раздатке" in o["label"])
        e450_plan = ask(client, "у меня на e-class 450 w213 пробег 80000 что делать на то", "W213").json()
        assert e450_plan["status"] == "clarify" and "ASSYST PLUS" in e450_plan["message"]
        interval = ask(client, "Через сколько километров или лет делают ТО A и ТО B?").json()
        assert interval["status"] == "answer"
        assert "15 000 км" in interval["points"][0]["text"]
        assert interval["sources"][0]["page"] is None
        assert interval["sources"][0]["source_url"].startswith("https://")
        transfer = ask(client, transfer_option["question"], "X253").json()
        assert transfer["status"] == "answer"
        assert transfer["sources"][0]["doc_id"] == "RU19"
        oil = ask(client, "Когда менять масло?", "X253").json()
        assert oil["status"] == "clarify" and oil["options"][0]["question"] == "Когда менять масло?"
        question = "сколько литров масо надо лить на то"
        quantity = ask(client, question, "X253").json()
        assert quantity["status"] == "clarify" and "объём" in quantity["message"]
        for option in quantity["options"]:
            assert option["question"] == question
            result = client.post("/api/ask", json={
                "question": option["question"],
                "oil_component": option["oil_component"],
                "vehicle": {"model_code": "X253"},
            })
            assert result.status_code == 200
            if option["oil_component"] == "automatic_transmission":
                assert result.json()["status"] == "clarify" and "тип АКПП" in result.json()["message"]
            else:
                assert result.json()["status"] == "clarify"
                capacity = next(o for o in result.json()["options"] if "GLC 220 d 4MATIC" in o["label"])
                answer = ask(client, capacity["question"], "X253").json()
                assert answer["status"] == "answer"
                assert "6,0 л" in answer["points"][0]["text"] and "03/2020" in answer["sources"][0]["title"]
        question_without_units = "сколько масла заливать на то"
        clarification = ask(client, question_without_units, "W205").json()
        assert clarification["message"] == "Для какого узла нужен объём масла?"
        for option in clarification["options"]:
            assert option["question"] == question_without_units
            followup = client.post("/api/ask", json={
                "question": option["question"],
                "oil_component": option["oil_component"],
                "vehicle": {"model_code": "W205"},
            }).json()
            if option["oil_component"] == "engine":
                assert followup["status"] == "clarify"
                assert any("C 200 4MATIC" in item["label"] for item in followup["options"])
            else:
                assert followup["status"] == "clarify" and "тип АКПП" in followup["message"]
        gearbox = ask(client, "сколько масла заливать в коробку", "W213").json()
        assert gearbox["status"] == "clarify" and "тип АКПП" in gearbox["message"]
        nine_speed = ask(client, gearbox["options"][0]["question"], "W213").json()
        assert nine_speed["status"] == "answer"
        assert "10 л" in nine_speed["points"][0]["text"] and "BF27.00-P-1001-01I" in nine_speed["points"][1]["text"]
        seven_speed = ask(client, gearbox["options"][1]["question"], "W213").json()
        assert seven_speed["status"] == "no_context"
        w205_7g = ask(client, gearbox["options"][1]["question"], "W205").json()
        assert w205_7g["status"] == "answer"
        assert [source["doc_id"] for source in w205_7g["sources"]] == ["RU61", "RU62", "RU63"]
        volumes = [point["text"] for point in w205_7g["points"]]
        assert "6 л" in volumes[0] and "10 л" in volumes[0] and "A89" in volumes[0]
        assert "7 л" in volumes[1] and "11 л" in volumes[2]
        exact_7g = ask(client, "Сколько литров масла заливать в АКПП 722.995?", "W205").json()
        assert exact_7g["sources"][0]["doc_id"] == "RU61"
        other_7g = ask(client, "Сколько литров масла заливать в АКПП 722.994?", "W205").json()
        assert [source["doc_id"] for source in other_7g["sources"]] == ["RU62", "RU63"]
        assert ask(client, "Какой допуск масла 7G-Tronic?", "W205").json()["status"] == "no_context"
        approval = ask(client, "Какой допуск моторного масла?", "W213", engine="OM654").json()
        assert approval["status"] == "answer" and "229.52" in approval["points"][0]["text"]
        brake = ask(client, "Какой допуск тормозной жидкости?", "W213").json()
        assert brake["status"] == "answer" and "331.0" in brake["points"][0]["text"]
        atf = ask(client, "Какой допуск масла 9G-Tronic?", "X253").json()
        assert atf["status"] == "answer" and "231.1" in atf["points"][0]["text"]
        dual_capacity = ask(client, "Сколько литров моторного масла в E 220 d 2022?", "W213").json()
        assert "6,0 или 6,3" in dual_capacity["points"][0]["text"]
        missing = ask(client, "Сколько литров моторного масла в C 200 2015?", "W205").json()
        assert missing["status"] == "no_context"
        for model in ("W205", "X253"):
            clarification = ask(client, "Когда менять ремень ГРМ?", model).json()
            assert clarification["status"] == "clarify"
            matched = ask(client, clarification["options"][0]["question"], model).json()
            assert matched["status"] == "answer"
            assert "80 000 км" in matched["points"][0]["text"]
            selected = ask(client, "Когда проверять ГРМ?", model, engine="M274").json()
            assert selected["status"] == "answer"
            assert "80 000 км" in selected["points"][0]["text"]
            mismatch = ask(client, "Когда проверять ГРМ двигателя M274?", model, engine="OM654").json()
            assert mismatch["status"] == "no_context"
            assert ask(client, "Когда менять цепь ГРМ у OM654?", model).json()["status"] == "no_context"
        assert ask(client, "Когда менять ремень ГРМ?").json()["status"] == "no_context"
        assert ask(client, "Когда менять моторное масло и масляный фильтр?", engine="OM654").status_code == 200
