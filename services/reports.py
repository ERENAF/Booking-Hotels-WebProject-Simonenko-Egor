from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/reports")
def create_report():
    data = request.get_json(silent=True) or {}

    print(f"Booking report: {data}", flush=True)

    return jsonify({
        "status": "accepted"
    }), 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8001,
        debug=False
    )
