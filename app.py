from flask import Flask, request, redirect, url_for, render_template_string, flash
import sqlite3
from contextlib import contextmanager
from datetime import datetime, date

app = Flask(__name__)
app.secret_key = "change-this-before-deployment"
DB = "mediqueue.db"

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS patients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  phone TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS doctors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  department TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS slots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doctor_id INTEGER NOT NULL REFERENCES doctors(id),
  slot_date TEXT NOT NULL,
  start_time TEXT NOT NULL,
  end_time TEXT NOT NULL,
  is_booked INTEGER NOT NULL DEFAULT 0,
  UNIQUE(doctor_id, slot_date, start_time)
);
CREATE TABLE IF NOT EXISTS appointments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL REFERENCES patients(id),
  slot_id INTEGER NOT NULL REFERENCES slots(id),
  status TEXT NOT NULL DEFAULT 'CONFIRMED',
  created_at TEXT NOT NULL,
  UNIQUE(slot_id)
);
CREATE TABLE IF NOT EXISTS queue_tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id),
  token_number INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'WAITING',
  checked_in_at TEXT NOT NULL
);
"""

@contextmanager
def db():
    conn = sqlite3.connect(DB, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    with db() as con:
        con.executescript(SCHEMA)
        count = con.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        if count == 0:
            con.executemany(
                "INSERT INTO doctors(name, department) VALUES (?, ?)",
                [("Dr. Asha Mehta", "Cardiology"),
                 ("Dr. Rahul Shah", "Orthopaedics"),
                 ("Dr. Neha Patil", "General Medicine")]
            )
        count = con.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
        if count == 0:
            today = date.today().isoformat()
            rows = []
            for doctor_id in (1, 2, 3):
                for hour in (9, 10, 11, 12, 14, 15):
                    rows.append((doctor_id, today, f"{hour:02d}:00", f"{hour:02d}:20"))
            con.executemany(
                "INSERT OR IGNORE INTO slots(doctor_id,slot_date,start_time,end_time) VALUES (?,?,?,?)",
                rows
            )

@app.route("/")
def home():
    with db() as con:
        slots = con.execute("""
          SELECT s.id, d.name doctor, d.department, s.slot_date, s.start_time, s.end_time
          FROM slots s JOIN doctors d ON d.id=s.doctor_id
          WHERE s.is_booked=0 ORDER BY s.slot_date,s.start_time
        """).fetchall()
        appointments = con.execute("""
          SELECT a.id, p.name patient, p.phone, d.name doctor, s.slot_date,
                 s.start_time, a.status
          FROM appointments a JOIN patients p ON p.id=a.patient_id
          JOIN slots s ON s.id=a.slot_id JOIN doctors d ON d.id=s.doctor_id
          ORDER BY a.id DESC LIMIT 20
        """).fetchall()
    return render_template_string(PAGE, slots=slots, appointments=appointments)

@app.post("/book")
def book():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    slot_id = request.form.get("slot_id", type=int)
    if not name or not phone or not slot_id:
        flash("Please enter patient name, phone number and select a slot.")
        return redirect(url_for("home"))
    try:
        with db() as con:
            # BEGIN IMMEDIATE serialises writers; UNIQUE(slot_id) is the final
            # database-level protection against two bookings for one slot.
            con.execute("BEGIN IMMEDIATE")
            con.execute(
                "INSERT OR IGNORE INTO patients(name,phone,created_at) VALUES (?,?,?)",
                (name, phone, datetime.utcnow().isoformat())
            )
            patient = con.execute("SELECT id FROM patients WHERE phone=?", (phone,)).fetchone()
            slot = con.execute("SELECT id,is_booked FROM slots WHERE id=?", (slot_id,)).fetchone()
            if slot is None or slot["is_booked"]:
                con.execute("ROLLBACK")
                flash("Sorry, this slot is no longer available. Please choose another.")
                return redirect(url_for("home"))
            con.execute(
                "INSERT INTO appointments(patient_id,slot_id,status,created_at) VALUES (?,?,?,?)",
                (patient["id"], slot_id, "CONFIRMED", datetime.utcnow().isoformat())
            )
            con.execute("UPDATE slots SET is_booked=1 WHERE id=?", (slot_id,))
            con.execute("COMMIT")
        flash("Appointment booked successfully.")
    except sqlite3.IntegrityError:
        flash("This slot has already been booked. Please select another.")
    return redirect(url_for("home"))

@app.post("/cancel/<int:appointment_id>")
def cancel(appointment_id):
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute(
            "SELECT slot_id,status FROM appointments WHERE id=?", (appointment_id,)
        ).fetchone()
        if row is None or row["status"] != "CONFIRMED":
            con.execute("ROLLBACK")
            flash("Appointment not found or cannot be cancelled.")
            return redirect(url_for("home"))
        con.execute("UPDATE appointments SET status='CANCELLED' WHERE id=?", (appointment_id,))
        con.execute("UPDATE slots SET is_booked=0 WHERE id=?", (row["slot_id"],))
        con.execute("COMMIT")
    flash("Appointment cancelled.")
    return redirect(url_for("home"))

@app.post("/checkin/<int:appointment_id>")
def checkin(appointment_id):
    with db() as con:
        row = con.execute(
            "SELECT id FROM appointments WHERE id=? AND status='CONFIRMED'",
            (appointment_id,)
        ).fetchone()
        if not row:
            flash("Only confirmed appointments can be checked in.")
            return redirect(url_for("home"))
        existing = con.execute(
            "SELECT id FROM queue_tokens WHERE appointment_id=?", (appointment_id,)
        ).fetchone()
        if existing:
            flash("Patient is already checked in.")
            return redirect(url_for("home"))
        token = con.execute(
            "SELECT COALESCE(MAX(token_number),0)+1 FROM queue_tokens"
        ).fetchone()[0]
        con.execute(
            "INSERT INTO queue_tokens(appointment_id,token_number,status,checked_in_at) VALUES (?,?,?,?)",
            (appointment_id, token, "WAITING", datetime.utcnow().isoformat())
        )
    flash(f"Patient checked in. Queue token: {token}")
    return redirect(url_for("home"))

@app.route("/queue")
def queue():
    with db() as con:
        rows = con.execute("""
          SELECT q.token_number, p.name patient, d.name doctor, q.status
          FROM queue_tokens q JOIN appointments a ON a.id=q.appointment_id
          JOIN patients p ON p.id=a.patient_id JOIN slots s ON s.id=a.slot_id
          JOIN doctors d ON d.id=s.doctor_id
          ORDER BY q.token_number
        """).fetchall()
    return render_template_string(QUEUE_PAGE, rows=rows)

PAGE = """
<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MediQueue</title><style>
body{font-family:Arial;margin:2rem auto;max-width:1050px;padding:0 1rem;color:#17202a}
h1{color:#1f4e79}section{border:1px solid #ccd5df;border-radius:9px;padding:1rem;margin:1rem 0}
input,select,button{padding:.6rem;margin:.25rem}button{background:#1f4e79;color:white;border:0;border-radius:5px;cursor:pointer}
table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccd5df;padding:.5rem;text-align:left}
.notice{background:#edf5ff;padding:.6rem;border-radius:5px}.small{color:#566573;font-size:.9rem}
</style></head><body>
<h1>MediQueue</h1><p>Hospital Appointment and Queue Management – academic prototype</p>
{% with messages=get_flashed_messages() %}{% for m in messages %}<p class="notice">{{m}}</p>{% endfor %}{% endwith %}
<section><h2>Book an appointment</h2>
<form method="post" action="/book">
<input name="name" placeholder="Patient full name" required>
<input name="phone" placeholder="Phone number" required>
<select name="slot_id" required><option value="">Select available slot</option>
{% for s in slots %}<option value="{{s.id}}">{{s.doctor}} – {{s.department}} – {{s.slot_date}} {{s.start_time}}–{{s.end_time}}</option>{% endfor %}
</select><button type="submit">Book</button></form>
<p class="small">Demo data is preloaded for today. In production, authenticate users and validate patient identity.</p></section>
<section><h2>Recent appointments</h2><table><tr><th>ID</th><th>Patient</th><th>Phone</th><th>Doctor</th><th>Date / time</th><th>Status</th><th>Actions</th></tr>
{% for a in appointments %}<tr><td>{{a.id}}</td><td>{{a.patient}}</td><td>{{a.phone}}</td><td>{{a.doctor}}</td>
<td>{{a.slot_date}} {{a.start_time}}</td><td>{{a.status}}</td><td>
{% if a.status=='CONFIRMED' %}
<form style="display:inline" method="post" action="/cancel/{{a.id}}"><button>Cancel</button></form>
<form style="display:inline" method="post" action="/checkin/{{a.id}}"><button>Check in</button></form>
{% endif %}</td></tr>{% endfor %}</table>
<p><a href="/queue">View queue</a></p></section></body></html>
"""
QUEUE_PAGE = """
<!doctype html><html><head><meta charset="utf-8"><title>MediQueue – Queue</title></head>
<body style="font-family:Arial;max-width:800px;margin:2rem auto"><h1>Current Queue</h1>
<table border="1" cellpadding="8"><tr><th>Token</th><th>Patient</th><th>Doctor</th><th>Status</th></tr>
{% for r in rows %}<tr><td>{{r.token_number}}</td><td>{{r.patient}}</td><td>{{r.doctor}}</td><td>{{r.status}}</td></tr>{% endfor %}
</table><p><a href="/">Back to MediQueue</a></p></body></html>
"""

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
