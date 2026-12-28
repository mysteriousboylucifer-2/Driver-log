import builtins
import flask
import sqlite3
from datetime import datetime
from pathlib import Path

app = flask.Flask(__name__)
app.secret_key = "change-this-local-secret-key"
DB_PATH = Path(__file__).with_name("car_records.db")
FUEL_RATE = 10.0


def get_db():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def now_text():
    return datetime.now().astimezone().strftime("%d-%m-%Y %I:%M:%S %p")


def initialize_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                departure TEXT NOT NULL,
                initial_km REAL NOT NULL,
                arrival TEXT,
                final_km REAL,
                distance REAL,
                fuel_cost REAL,
                toll REAL,
                total_expense REAL
            )
        """)

        # Add columns safely when opening a database made by an older version.
        columns = {
            row["name"] for row in db.execute("PRAGMA table_info(trips)")
        }
        additions = {
            "arrival": "TEXT",
            "final_km": "REAL",
            "distance": "REAL",
            "fuel_cost": "REAL",
            "toll": "REAL",
            "total_expense": "REAL",
        }
        for name, sql_type in additions.items():
            if name not in columns:
                db.execute(f"ALTER TABLE trips ADD COLUMN {name} {sql_type}")

        # Backfill old completed records, preserving their saved toll/fuel values.
        db.execute("""
            UPDATE trips
            SET distance = COALESCE(distance, final_km - initial_km),
                fuel_cost = COALESCE(fuel_cost, (final_km - initial_km) * ?),
                toll = COALESCE(toll, 0)
            WHERE final_km IS NOT NULL AND arrival IS NOT NULL
        """, (FUEL_RATE,))
        db.execute("""
            UPDATE trips
            SET total_expense = fuel_cost + toll
            WHERE total_expense IS NULL
              AND final_km IS NOT NULL
              AND arrival IS NOT NULL
        """)


def get_pending_trip(db):
    # A trip remains pending until its toll and final expense are submitted.
    return db.execute("""
        SELECT * FROM trips
        WHERE total_expense IS NULL
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()


@app.route("/")
def home():
    with get_db() as db:
        pending = get_pending_trip(db)
        records = db.execute(
            "SELECT * FROM trips ORDER BY id DESC"
        ).fetchall()
        summary = db.execute("""
            SELECT COUNT(*) AS total_trips,
                   COALESCE(SUM(distance), 0) AS total_distance,
                   COALESCE(SUM(fuel_cost), 0) AS total_fuel,
                   COALESCE(SUM(toll), 0) AS total_toll,
                   COALESCE(SUM(total_expense), 0) AS total_expense
            FROM trips
            WHERE total_expense IS NOT NULL
        """).fetchone()

    return flask.render_template(
        "index.html",
        pending=pending,
        records=records,
        summary=summary,
        fuel_rate=FUEL_RATE
    )


@app.post("/start")
def start_trip():
    raw = flask.request.form.get("initial_km", "").strip()
    try:
        initial_km = builtins.float(raw)
        if not raw or initial_km < 0:
            raise ValueError
    except ValueError:
        flask.flash("Enter a valid non-negative initial KM reading.", "error")
        return flask.redirect(flask.url_for("home"))

    with get_db() as db:
        if get_pending_trip(db):
            flask.flash("Complete the current trip before starting another.", "error")
            return flask.redirect(flask.url_for("home"))

        cursor = db.execute("""
            INSERT INTO trips (departure, initial_km)
            VALUES (?, ?)
        """, (now_text(), initial_km))
        trip_id = cursor.lastrowid

    flask.flash(f"Trip #{trip_id} started. Complete it on Page 2.", "success")
    return flask.redirect(flask.url_for("home"))


@app.post("/record-final")
def record_final():
    data = flask.request.get_json(silent=True) or {}
    raw = str(data.get("final_km", "")).strip()

    try:
        final_km = builtins.float(raw)
        if not raw or final_km < 0:
            raise ValueError
    except ValueError:
        return flask.jsonify(success=False, message="Enter a valid final KM reading."), 400

    with get_db() as db:
        trip = get_pending_trip(db)
        if trip is None:
            return flask.jsonify(success=False, message="There is no pending trip."), 404

        if final_km < trip["initial_km"]:
            return flask.jsonify(
                success=False,
                message="Final KM cannot be less than initial KM."
            ), 400

        # The first valid final-KM submission fixes the arrival timestamp.
        arrival = trip["arrival"] or now_text()
        db.execute("""
            UPDATE trips
            SET final_km = ?, arrival = ?
            WHERE id = ? AND total_expense IS NULL
        """, (final_km, arrival, trip["id"]))

    return flask.jsonify(success=True, arrival=arrival)


@app.post("/complete")
def complete_trip():
    raw_final = flask.request.form.get("final_km", "").strip()
    raw_toll = flask.request.form.get("toll", "").strip()

    try:
        final_km = builtins.float(raw_final)
        toll = builtins.float(raw_toll)
        if not raw_final or not raw_toll or final_km < 0 or toll < 0:
            raise ValueError
    except ValueError:
        flask.flash("Enter valid final KM and toll amounts (both must be non-negative).", "error")
        return flask.redirect(flask.url_for("home"))

    with get_db() as db:
        trip = get_pending_trip(db)
        if trip is None:
            flask.flash("No unfinished trip was found.", "error")
            return flask.redirect(flask.url_for("home"))

        if final_km < trip["initial_km"]:
            flask.flash("Final KM cannot be less than initial KM.", "error")
            return flask.redirect(flask.url_for("home"))

        # Fallback timestamp if JavaScript was unavailable or the field was not blurred.
        arrival = trip["arrival"] or now_text()
        distance = final_km - trip["initial_km"]
        fuel_cost = round(distance * FUEL_RATE, 2)
        toll = round(toll, 2)
        total_expense = round(fuel_cost + toll, 2)

        db.execute("""
            UPDATE trips
            SET arrival = ?, final_km = ?, distance = ?,
                fuel_cost = ?, toll = ?, total_expense = ?
            WHERE id = ? AND total_expense IS NULL
        """, (
            arrival, final_km, distance,
            fuel_cost, toll, total_expense, trip["id"]
        ))

    flask.flash(
        f"Trip completed: {distance:,.2f} KM · "
        f"Fuel ₹{fuel_cost:,.2f} · Total ₹{total_expense:,.2f}",
        "success"
    )
    return flask.redirect(flask.url_for("home"))


@app.post("/delete/<int:trip_id>")
def delete_trip(trip_id):
    with get_db() as db:
        db.execute("""
            DELETE FROM trips
            WHERE id = ? AND total_expense IS NOT NULL
        """, (trip_id,))
    flask.flash("Completed trip record deleted, if it existed.", "success")
    return flask.redirect(flask.url_for("home"))


if __name__ == "__main__":
    initialize_database()
    app.run(host="127.0.0.1", port=5000, debug=False)
