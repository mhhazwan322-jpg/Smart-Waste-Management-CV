import pytest

from app import create_app
from waste.classifier import category_for_text, classify_predictions


def preds(*pairs):
    return [{"className": n, "probability": p} for n, p in pairs]


@pytest.mark.parametrize(
    "label,expected",
    [
        ("banana", "organic"),
        ("Granny Smith", "organic"),
        ("pineapple, ananas", "organic"),
        ("envelope", "paper"),
        ("carton", "paper"),
        ("paper towel", "paper"),
        ("milk can", "can"),
        ("can opener, tin opener", "can"),
        ("pop bottle, soda bottle", "plastic"),
        ("wine bottle", "glass"),
        ("laptop, laptop computer", None),
    ],
)
def test_label_mapping(label, expected):
    assert category_for_text(label) == expected


def test_recyclable_vs_non_recyclable():
    paper = classify_predictions(preds(("envelope", 0.7), ("carton", 0.1)))
    assert paper["category"] == "paper" and paper["recyclable"] is True

    can = classify_predictions(preds(("milk can", 0.6)))
    assert can["category"] == "can" and can["recyclable"] is True

    food = classify_predictions(preds(("banana", 0.9)))
    assert food["category"] == "organic" and food["recyclable"] is False
    assert food["stream"] == "compost"


def test_scores_are_summed_across_labels():
    r = classify_predictions(preds(("envelope", 0.2), ("carton", 0.2), ("banana", 0.3)))
    assert r["category"] == "paper"


def test_low_confidence_is_unknown():
    r = classify_predictions(preds(("laptop", 0.9), ("banana", 0.05)))
    assert r["category"] == "unknown"


def test_bad_input_is_ignored():
    assert classify_predictions(None)["category"] == "unknown"
    assert classify_predictions([{"className": "banana", "probability": "x"}, 5])["category"] == "unknown"


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path / "t.db"))
    return app.test_client()


def test_api_flow(client):
    assert client.get("/api/health").json == {"status": "ok"}

    r = client.post("/api/classify", json={"predictions": preds(("banana", 0.8))})
    assert r.json["category"] == "organic"
    assert client.post("/api/classify", json={"predictions": "nope"}).status_code == 400

    assert client.get("/api/lookup?q=soda can").json["category"] == "can"
    assert client.get("/api/lookup?q=spaceship").status_code == 404

    assert client.post("/api/scans", json={"category": "paper", "label": "envelope", "confidence": 0.9}).status_code == 201
    client.post("/api/scans", json={"category": "organic", "corrected": True})
    client.post("/api/scans", json={"category": "general"})
    assert client.post("/api/scans", json={"category": "bogus"}).status_code == 400

    s = client.get("/api/stats").json
    assert s["total"] == 3
    assert s["recyclable"] == 1 and s["compostable"] == 1 and s["landfill"] == 1
    assert s["corrected"] == 1
    assert s["diversion_rate"] == 66.7
    assert len(client.get("/api/scans").json) == 3


def test_pages_render(client):
    assert client.get("/").status_code == 200
    assert client.get("/dashboard").status_code == 200
