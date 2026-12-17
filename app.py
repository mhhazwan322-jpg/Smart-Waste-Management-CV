import os

from flask import Flask, jsonify, render_template, request

from waste import db
from waste.classifier import CATEGORIES, classify_predictions, classify_text

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VALID_CATEGORIES = set(CATEGORIES)


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.path.join(BASE_DIR, "data", "waste.db")
    os.makedirs(os.path.dirname(app.config["DB_PATH"]), exist_ok=True)
    db.init_db(app.config["DB_PATH"])

    # ---------- pages ----------
    @app.get("/")
    def scanner():
        return render_template("index.html", categories=CATEGORIES)

    @app.get("/dashboard")
    def dashboard():
        return render_template("dashboard.html", categories=CATEGORIES)

    # ---------- API ----------
    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.post("/api/classify")
    def classify():
        data = request.get_json(silent=True) or {}
        preds = data.get("predictions")
        if not isinstance(preds, list):
            return jsonify(error="'predictions' must be a list"), 400
        return jsonify(classify_predictions(preds))

    @app.get("/api/lookup")
    def lookup():
        q = request.args.get("q", "").strip()
        if not q:
            return jsonify(error="missing ?q="), 400
        result = classify_text(q)
        if result is None:
            return jsonify(error=f"no match for '{q}'"), 404
        return jsonify(result)

    @app.post("/api/scans")
    def add_scan():
        data = request.get_json(silent=True) or {}
        category = data.get("category")
        if category not in VALID_CATEGORIES:
            return jsonify(error=f"category must be one of {sorted(VALID_CATEGORIES)}"), 400
        conf = data.get("confidence")
        try:
            conf = None if conf is None else max(0.0, min(1.0, float(conf)))
        except (TypeError, ValueError):
            return jsonify(error="confidence must be a number"), 400
        scan_id = db.add_scan(
            app.config["DB_PATH"],
            category=category,
            label=str(data.get("label") or "")[:200] or None,
            confidence=conf,
            source=str(data.get("source") or "camera")[:30],
            corrected=data.get("corrected", False),
        )
        return jsonify(id=scan_id, category=category, **CATEGORIES[category]), 201

    @app.get("/api/scans")
    def list_scans():
        limit = min(max(request.args.get("limit", 20, type=int), 1), 200)
        return jsonify(db.recent_scans(app.config["DB_PATH"], limit))

    @app.get("/api/stats")
    def get_stats():
        return jsonify(db.stats(app.config["DB_PATH"]))

    @app.post("/api/reset")
    def reset():
        db.clear(app.config["DB_PATH"])
        return jsonify(status="cleared")

    return app


app = create_app()

if __name__ == "__main__":
    # 0.0.0.0 so the Codespaces port forwarder (and your phone) can reach it.
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
