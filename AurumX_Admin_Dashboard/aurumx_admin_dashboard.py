
from flask import Flask, render_template_string, jsonify, request
from datetime import datetime

app = Flask(__name__)

# ------------------------------
# In-memory Database
# ------------------------------
investors = [
    {"id": 1, "name": "Alice", "role": "Investor", "status": "Active", "portfolio": 120000},
    {"id": 2, "name": "Bob", "role": "Investor", "status": "Active", "portfolio": 45000},
]
transactions = [
    {"id": 1, "user": "Alice", "amount": 120000, "status": "Completed", "timestamp": "2025-09-06T08:00:00"},
    {"id": 2, "user": "Bob", "amount": 45000, "status": "Pending", "timestamp": "2025-09-06T09:00:00"},
]

# ------------------------------
# API Endpoints
# ------------------------------
@app.route("/api/investors")
def get_investors():
    return jsonify(investors)

@app.route("/api/transactions")
def get_transactions():
    return jsonify(transactions)

@app.route("/api/add_investor", methods=["POST"])
def add_investor():
    data = request.json
    if not data.get("name") or data.get("portfolio") is None:
        return jsonify({"success": False, "error": "Invalid data"}), 400
    new_id = max((i["id"] for i in investors), default=0) + 1
    investor = {
        "id": new_id,
        "name": data["name"],
        "role": data.get("role", "Investor"),
        "status": "Active",
        "portfolio": float(data["portfolio"])
    }
    investors.append(investor)
    return jsonify({"success": True, "investor": investor})

@app.route("/api/add_transaction", methods=["POST"])
def add_transaction():
    data = request.json
    if not data.get("user") or data.get("amount") is None:
        return jsonify({"success": False, "error": "Invalid data"}), 400
    new_id = max((t["id"] for t in transactions), default=0) + 1
    tx = {
        "id": new_id,
        "user": data["user"],
        "amount": float(data["amount"]),
        "status": data.get("status", "Pending"),
        "timestamp": datetime.utcnow().isoformat()
    }
    transactions.append(tx)
    return jsonify({"success": True, "transaction": tx})

# ------------------------------
# Admin Dashboard Frontend
# ------------------------------
@app.route("/")
def dashboard():
    return render_template_string("""...same HTML/JS content as before...""")

# ------------------------------
# Run App
# ------------------------------
if __name__ == "__main__":
    app.run(debug=True)
