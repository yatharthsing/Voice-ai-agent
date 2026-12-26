"""PostgreSQL: customers, visits, technicians, waiting list, responses, schedule."""
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from agent import config

ROOT = Path(__file__).parent.parent.parent

SLOT_COLUMNS = "s.id AS slot_id, s.slot_date, s.time_window, t.name AS technician"


class Postgres:
    def __init__(self, day1: date | None = None, url: str = config.POSTGRES_URL):
        """Pass day1 to start a fresh day. Leave it out to keep working on the saved one."""
        self.url = url
        if day1 is None:
            with self._connect() as db:
                day1 = db.execute("SELECT min(slot_date) AS d FROM technician_slots").fetchone()["d"]
        self.days = {"tomorrow": day1, "day_after": day1 + timedelta(days=1)}

    def _connect(self):
        # "with" commits at the end, or rolls everything back if there is an error.
        return psycopg.connect(self.url, row_factory=dict_row)

    def reset(self):
        """Create empty tables and load the mock data."""
        seed = (ROOT / "data/seed.sql").read_text().format(
            day1=self.days["tomorrow"], day2=self.days["day_after"])
        with self._connect() as db:
            db.execute((ROOT / "agent/db/schema.sql").read_text())
            db.execute(seed)

    # ---- reading ----
    def visits_to_call(self) -> list[int]:
        with self._connect() as db:
            rows = db.execute(
                """SELECT v.id FROM visits v JOIN technician_slots s ON s.id = v.slot_id
                   WHERE s.slot_date = %s AND v.source = 'booking' ORDER BY v.id""",
                [self.days["tomorrow"]]).fetchall()
        return [r["id"] for r in rows]

    def visit(self, visit_id: int) -> dict:
        with self._connect() as db:
            return db.execute(
                f"""SELECT v.id, v.customer_id, c.name, c.do_not_call, v.appliance, v.status,
                           {SLOT_COLUMNS}
                    FROM visits v JOIN customers c ON c.id = v.customer_id
                    LEFT JOIN technician_slots s ON s.id = v.slot_id
                    LEFT JOIN technicians t ON t.id = s.technician_id
                    WHERE v.id = %s""", [visit_id]).fetchone()

    def open_slots(self, appliance: str, day: str | None = None) -> list[dict]:
        """Slots nobody holds, with a technician who can repair this appliance."""
        days = [self.days[day]] if day else list(self.days.values())
        with self._connect() as db:
            return db.execute(
                f"""SELECT {SLOT_COLUMNS}
                    FROM technician_slots s JOIN technicians t ON t.id = s.technician_id
                    LEFT JOIN visits v ON v.slot_id = s.id
                    WHERE v.id IS NULL AND s.slot_date = ANY(%s) AND %s = ANY(t.skills)
                    ORDER BY s.slot_date, s.time_window, t.id""", [days, appliance]).fetchall()

    def responses(self, visit_id: int) -> list[dict]:
        with self._connect() as db:
            return db.execute("SELECT * FROM call_responses WHERE visit_id = %s ORDER BY id",
                              [visit_id]).fetchall()

    # ---- writing ----
    def move_visit(self, visit_id: int, appliance: str, day: str, window: str) -> bool:
        """Give the visit a new slot. Returns False if that window is full.

        One UPDATE releases the old slot and takes the new one together. If another call
        takes the same slot a moment earlier, UNIQUE(slot_id) rejects ours and we try the
        next technician who is free in that window.
        """
        for slot in self.open_slots(appliance, day):
            if slot["time_window"] != window:
                continue
            try:
                with self._connect() as db:
                    db.execute("UPDATE visits SET slot_id = %s WHERE id = %s",
                               [slot["slot_id"], visit_id])
                return True
            except psycopg.errors.UniqueViolation:
                continue
        return False

    def save_response(self, visit_id, attempt, question, response_type, raw_input):
        with self._connect() as db:
            db.execute(
                """INSERT INTO call_responses (visit_id, attempt, question, response_type, raw_input)
                   VALUES (%s, %s, %s, %s, %s)""",
                [visit_id, attempt, question, response_type, raw_input])

    def save_details(self, visit_id, problem, landmark):
        with self._connect() as db:
            db.execute("UPDATE visits SET problem = %s, landmark = %s WHERE id = %s",
                       [problem, landmark, visit_id])

    def set_do_not_call(self, customer_id):
        with self._connect() as db:
            db.execute("UPDATE customers SET do_not_call = TRUE WHERE id = %s", [customer_id])

    def set_status(self, visit_id, status, release_slot=False):
        with self._connect() as db:
            db.execute(
                """UPDATE visits SET status = %s,
                          slot_id = CASE WHEN %s THEN NULL ELSE slot_id END WHERE id = %s""",
                [status, release_slot, visit_id])

    # ---- waiting list and schedule ----
    def waiting_customers(self) -> list[dict]:
        """High priority first, then whoever has waited longest."""
        with self._connect() as db:
            return db.execute(
                """SELECT w.*, c.name FROM waiting_list w JOIN customers c ON c.id = w.customer_id
                   WHERE w.visit_id IS NULL AND NOT c.do_not_call
                   ORDER BY w.priority, w.waiting_since""").fetchall()

    def book_from_waiting_list(self, entry: dict, slot_id: int) -> int:
        """Create the visit and tick off the waiting list entry in one transaction."""
        with self._connect() as db:
            visit_id = db.execute(
                """INSERT INTO visits (customer_id, appliance, slot_id, status, problem, source)
                   VALUES (%s, %s, %s, 'tentative', %s, 'waiting_list') RETURNING id""",
                [entry["customer_id"], entry["appliance"], slot_id, entry["problem"]]).fetchone()["id"]
            db.execute("UPDATE waiting_list SET visit_id = %s WHERE id = %s", [visit_id, entry["id"]])
        return visit_id

    def publish_schedule(self, reasons: dict[int, str]):
        """Copy every filled slot of tomorrow into final_schedule."""
        with self._connect() as db:
            db.execute("DELETE FROM final_schedule")
            rows = db.execute(
                """SELECT v.id, v.slot_id, v.status FROM visits v
                   JOIN technician_slots s ON s.id = v.slot_id WHERE s.slot_date = %s""",
                [self.days["tomorrow"]]).fetchall()
            for r in rows:
                db.execute(
                    "INSERT INTO final_schedule (slot_id, visit_id, status, reason) VALUES (%s,%s,%s,%s)",
                    [r["slot_id"], r["id"], r["status"], reasons.get(r["id"], "booked before the calls")])

    def schedule(self) -> list[dict]:
        """The query the brief asks for: tomorrow's schedule by technician."""
        with self._connect() as db:
            return db.execute((ROOT / "agent/db/schedule_query.sql").read_text(),
                              [self.days["tomorrow"]]).fetchall()
