from flask import Flask, render_template, request, jsonify, abort
import sqlite3
from datetime import datetime
from pathlib import Path

app = Flask(__name__)

DB_PATH = Path("medicine_box.db")

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()
    
    # Create tables
    c.execute("""
    CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine TEXT NOT NULL,
        dosage_quantity INTEGER NOT NULL DEFAULT 1,
        times TEXT NOT NULL,
        frequency TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1,
        compartment_number INTEGER NOT NULL CHECK (compartment_number BETWEEN 1 AND 8)
    )""")
    
    c.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        medicine TEXT NOT NULL,
        dosage_quantity INTEGER NOT NULL DEFAULT 1,
        scheduled_time TEXT NOT NULL,
        actual_time TEXT NOT NULL,
        status TEXT NOT NULL
    )""")
    
    c.execute("""
    CREATE TABLE IF NOT EXISTS settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_name TEXT UNIQUE NOT NULL,
        setting_value TEXT NOT NULL
    )""")
    
    c.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        channel TEXT NOT NULL,
        recipient TEXT NOT NULL,
        message TEXT NOT NULL,
        status TEXT NOT NULL
    )""")
    
    # Insert default settings
    defaults = {
        "alert_before_minutes": "10",
        "telegram_enabled": "0",
        "whatsapp_enabled": "0",
        "telegram_chat_id": "",
        "whatsapp_phone": ""
    }
    
    for k, v in defaults.items():
        c.execute(
            "INSERT OR IGNORE INTO settings (setting_name, setting_value) VALUES (?, ?)",
            (k, v)
        )
    
    conn.commit()
    conn.close()

@app.route("/")
def dashboard():
    return render_template("dashboard.html")

# Helper functions
def parse_json():
    if not request.is_json:
        abort(400, description="Content-Type must be application/json")
    data = request.get_json(silent=True)
    if data is None:
        abort(400, description="Invalid JSON")
    return data

def schedule_row_to_dict(r):
    return {
        "id": r["id"],
        "medicine": r["medicine"],
        "dosage_quantity": r["dosage_quantity"],
        "times": r["times"],
        "frequency": r["frequency"],
        "active": bool(r["active"]),
        "compartment_number": r["compartment_number"],
    }

def log_row_to_dict(r):
    return {
        "id": r["id"],
        "medicine": r["medicine"],
        "dosage_quantity": r["dosage_quantity"],
        "scheduled_time": r["scheduled_time"],
        "actual_time": r["actual_time"],
        "status": r["status"],
    }

def alert_row_to_dict(r):
    return {
        "id": r["id"],
        "created_at": r["created_at"],
        "channel": r["channel"],
        "recipient": r["recipient"],
        "message": r["message"],
        "status": r["status"],
    }

def get_setting(name, default=None):
    conn = get_conn()
    row = conn.execute("SELECT setting_value FROM settings WHERE setting_name = ?", (name,)).fetchone()
    conn.close()
    return row["setting_value"] if row else default

def set_setting(name, value):
    conn = get_conn()
    conn.execute("""
        INSERT INTO settings (setting_name, setting_value) VALUES (?, ?)
        ON CONFLICT(setting_name) DO UPDATE SET setting_value = excluded.setting_value
    """, (name, str(value)))
    conn.commit()
    conn.close()

def record_alert(channel, recipient, message, status="sent"):
    conn = get_conn()
    conn.execute(
        "INSERT INTO alerts (created_at, channel, recipient, message, status) VALUES (?,?,?,?,?)",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), channel, recipient, message, status)
    )
    conn.commit()
    conn.close()

# API Routes
@app.route("/api/settings", methods=["GET"])
def get_settings():
    keys = ["alert_before_minutes", "telegram_enabled", "whatsapp_enabled", "telegram_chat_id", "whatsapp_phone"]
    data = {k: get_setting(k, "") for k in keys}
    data["telegram_enabled"] = bool(int(data["telegram_enabled"] or 0))
    data["whatsapp_enabled"] = bool(int(data["whatsapp_enabled"] or 0))
    data["alert_before_minutes"] = int(data["alert_before_minutes"] or 10)
    return jsonify(data)

@app.route("/api/settings", methods=["PUT", "PATCH"])
def update_settings():
    data = parse_json()
    
    if "alert_before_minutes" in data:
        try:
            mins = int(data["alert_before_minutes"])
            if mins < 0 or mins > 120:
                abort(400, description="alert_before_minutes must be 0-120")
            set_setting("alert_before_minutes", mins)
        except (ValueError, TypeError):
            abort(400, description="alert_before_minutes must be integer")
    
    if "telegram_enabled" in data:
        set_setting("telegram_enabled", 1 if data["telegram_enabled"] else 0)
    
    if "whatsapp_enabled" in data:
        set_setting("whatsapp_enabled", 1 if data["whatsapp_enabled"] else 0)
    
    if "telegram_chat_id" in data:
        set_setting("telegram_chat_id", data["telegram_chat_id"].strip())
    
    if "whatsapp_phone" in data:
        set_setting("whatsapp_phone", data["whatsapp_phone"].strip())
    
    return get_settings()

@app.route("/api/alerts", methods=["GET"])
def list_alerts():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 50").fetchall()
    conn.close()
    return jsonify([alert_row_to_dict(r) for r in rows])

@app.route("/api/alerts", methods=["POST"])
def create_alert():
    data = parse_json()
    channel = str(data.get("channel", "")).strip().lower()
    recipient = str(data.get("recipient", "")).strip()
    message = str(data.get("message", "")).strip()
    
    if channel not in ("telegram", "whatsapp"):
        abort(400, description="channel must be telegram or whatsapp")
    
    if not recipient or not message:
        abort(400, description="recipient and message required")
    
    record_alert(channel, recipient, message, "sent")
    return jsonify({"status": "queued"}), 201

@app.route("/api/schedules", methods=["GET"])
def get_schedules():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM schedules ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([schedule_row_to_dict(r) for r in rows])

@app.route("/api/schedules", methods=["POST"])
def add_schedule():
    data = parse_json()
    medicine = str(data.get("medicine", "")).strip()
    dosage_quantity = int(data.get("dosage_quantity", 1))
    times = str(data.get("times", "")).strip()
    frequency = str(data.get("frequency", "daily")).strip().lower()
    active = 1 if bool(data.get("active", True)) else 0
    compartment_number = int(data.get("compartment_number", 1))
    
    if not medicine or not times:
        abort(400, description="medicine and times are required")
    
    if dosage_quantity < 1 or dosage_quantity > 10:
        abort(400, description="dosage_quantity must be 1-10")
    
    if compartment_number < 1 or compartment_number > 8:
        abort(400, description="compartment_number must be 1-8")
    
    # Validate time format
    def valid_time(t):
        try:
            datetime.strptime(t.strip(), "%H:%M")
            return True
        except ValueError:
            return False
    
    parts = [t.strip() for t in times.split(",") if t.strip()]
    if not parts or not all(valid_time(t) for t in parts):
        abort(400, description="times must be comma-separated HH:MM")
    
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO schedules (medicine, dosage_quantity, times, frequency, active, compartment_number)
        VALUES (?,?,?,?,?,?)
    """, (medicine, dosage_quantity, ",".join(parts), frequency, active, compartment_number))
    
    conn.commit()
    new_id = cur.lastrowid
    row = conn.execute("SELECT * FROM schedules WHERE id = ?", (new_id,)).fetchone()
    conn.close()
    
    return jsonify(schedule_row_to_dict(row)), 201

@app.route("/api/schedules/<int:schedule_id>", methods=["PATCH"])
def update_schedule(schedule_id):
    data = parse_json()
    allowed = {"medicine", "dosage_quantity", "times", "frequency", "active", "compartment_number"}
    updates = {k: v for k, v in data.items() if k in allowed}
    
    if not updates:
        abort(400, description="No valid fields to update")
    
    sets, params = [], []
    
    if "medicine" in updates:
        sets.append("medicine = ?")
        params.append(str(updates["medicine"]).strip())
    
    if "dosage_quantity" in updates:
        dq = int(updates["dosage_quantity"])
        if dq < 1 or dq > 10:
            abort(400, description="dosage_quantity must be 1-10")
        sets.append("dosage_quantity = ?")
        params.append(dq)
    
    if "times" in updates:
        parts = [t.strip() for t in str(updates["times"]).split(",") if t.strip()]
        for t in parts:
            try:
                datetime.strptime(t, "%H:%M")
            except ValueError:
                abort(400, description="Invalid time format")
        sets.append("times = ?")
        params.append(",".join(parts))
    
    if "frequency" in updates:
        sets.append("frequency = ?")
        params.append(str(updates["frequency"]).strip().lower())
    
    if "active" in updates:
        sets.append("active = ?")
        params.append(1 if bool(updates["active"]) else 0)
    
    if "compartment_number" in updates:
        comp = int(updates["compartment_number"])
        if comp < 1 or comp > 8:
            abort(400, description="compartment_number must be 1-8")
        sets.append("compartment_number = ?")
        params.append(comp)
    
    params.append(schedule_id)
    
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(f"UPDATE schedules SET {', '.join(sets)} WHERE id = ?", params)
    
    if cur.rowcount == 0:
        conn.close()
        abort(404, description="Schedule not found")
    
    conn.commit()
    row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
    conn.close()
    
    return jsonify(schedule_row_to_dict(row))

@app.route("/api/schedules/<int:schedule_id>", methods=["DELETE"])
def delete_schedule(schedule_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
    
    if cur.rowcount == 0:
        conn.close()
        abort(404, description="Schedule not found")
    
    conn.commit()
    conn.close()
    return jsonify({"status": "deleted", "id": schedule_id})

@app.route("/api/logs", methods=["GET"])
def get_logs():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM logs ORDER BY actual_time DESC").fetchall()
    conn.close()
    return jsonify([log_row_to_dict(r) for r in rows])

@app.route("/api/logs", methods=["POST"])
def create_log():
    data = parse_json()
    medicine = str(data.get("medicine", "")).strip()
    dosage_quantity = int(data.get("dosage_quantity", 1))
    scheduled_time = str(data.get("scheduled_time", "")).strip()
    status = str(data.get("status", "taken")).strip().lower()
    
    if not medicine or not scheduled_time:
        abort(400, description="medicine and scheduled_time are required")
    
    try:
        datetime.strptime(scheduled_time, "%Y-%m-%d %H:%M")
    except ValueError:
        abort(400, description="scheduled_time must be YYYY-MM-DD HH:MM")
    
    actual_time = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO logs (medicine, dosage_quantity, scheduled_time, actual_time, status)
        VALUES (?,?,?,?,?)
    """, (medicine, dosage_quantity, scheduled_time, actual_time, status))
    
    conn.commit()
    new_id = cur.lastrowid
    row = conn.execute("SELECT * FROM logs WHERE id = ?", (new_id,)).fetchone()
    conn.close()
    
    if status == "missed":
        telegram_enabled = bool(int(get_setting("telegram_enabled", 0)))
        whatsapp_enabled = bool(int(get_setting("whatsapp_enabled", 0)))
        tg_chat = get_setting("telegram_chat_id", "")
        wa_phone = get_setting("whatsapp_phone", "")
        
        msg = f"Missed dose: {medicine} ({dosage_quantity} tablet(s)) scheduled at {scheduled_time}"
        
        if telegram_enabled and tg_chat:
            record_alert("telegram", tg_chat, msg, "sent")
        
        if whatsapp_enabled and wa_phone:
            record_alert("whatsapp", wa_phone, msg, "sent")
    
    return jsonify(log_row_to_dict(row)), 201

@app.route("/api/device_status", methods=["GET"])
def device_status():
    return jsonify({
        "battery_level": 85,
        "connected": True,
        "last_sync": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "next_dose": "12:00"
    })

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)