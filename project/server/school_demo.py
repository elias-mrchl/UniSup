"""Sample applicants for a demo of the school space.

    python3 -m project.server.school_demo --university tu-munich

School accounts are never created here: they only come from the admin console (School accounts tab).
This fills a university that already has one with sample applicants and a few messages.
"""

import argparse
import json
import secrets
import sqlite3
import sys
from typing import Optional

from . import auth, db

_BSC_INFORMATICS = "B.Sc. Informatics"

DEMO_STUDENTS = [
    # name, country, city, grade /20, budget, fields, diplomas, status, program
    ("Lena Hoffmann", "DE", "Köln", 16.5, 1500, ["cs_ai", "engineering"], ["Licence"], "applied", _BSC_INFORMATICS),
    ("Marta Kowalska", "PL", "Kraków", 17.2, 800, ["cs_ai"], ["Licence"], "accepted", _BSC_INFORMATICS),
    ("Mateo García", "ES", "Sevilla", 14.1, 2500, ["engineering"], ["Ecole d'Ingénieur"], "applied", "B.Sc. Mechanical Engineering"),
    ("Chloé Martin", "FR", "Lille", 15.3, 3000, ["sciences", "cs_ai"], ["Licence"], "applied", _BSC_INFORMATICS),
    ("Giulia Rossi", "IT", "Milano", 12.8, 1200, ["business"], ["Licence"], "rejected", "B.Sc. Management"),
    ("Jonas Virtanen", "FI", "Tampere", 18.0, 500, ["cs_ai", "sciences"], ["Licence"], "accepted", _BSC_INFORMATICS),
]
DEMO_PREFS = (
    ("tuition_annual_eur", {"target_num": 1000.0, "weight": 2.0}),
    ("instruction_language", {"target_text": "english_taught", "weight": 1.8}),
    ("erasmus_bilateral_partners_count", {"weight": 1.5}),
)


def _university_id(conn: sqlite3.Connection, slug: str) -> Optional[int]:
    row = conn.execute("SELECT id FROM universities WHERE slug = ?", (slug,)).fetchone()
    return row["id"] if row else None


def _demo_student(conn: sqlite3.Connection, uni_id: int, row: tuple, password: str, tag: str) -> None:
    name, country, city, grade, budget, fields, diplomas, status, program = row
    email = f"{name.split()[0].lower()}.{tag}@demo.example.org".replace("é", "e").replace("í", "i")
    salt, pw_hash = auth.new_password_record(password)
    answers = {"fields": fields, "diplomas": diplomas, "sector": "public", "distance_pref": "europe"}
    cur = conn.execute(
        """
        INSERT INTO users (email, password_hash, password_salt, full_name, home_country, home_city,
                           grade_avg, budget_max_eur, onboarding_answers_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (email, pw_hash, salt, name, country, city, grade, budget, json.dumps(answers)),
    )
    student_id = cur.lastrowid
    for code, pref in DEMO_PREFS:
        crit = conn.execute("SELECT id FROM criteria_definitions WHERE code = ?", (code,)).fetchone()
        if crit:
            conn.execute(
                """
                INSERT INTO user_preferences (user_id, criterion_id, target_num, target_text, weight)
                VALUES (?, ?, ?, ?, ?)
                """,
                (student_id, crit["id"], pref.get("target_num"), pref.get("target_text"), pref["weight"]),
            )
    conn.execute(
        "INSERT INTO applications (student_id, university_id, program, status) VALUES (?, ?, ?, ?)",
        (student_id, uni_id, program, status),
    )
    if status == "applied":
        thread = conn.execute(
            "INSERT INTO message_threads (university_id, student_id) VALUES (?, ?)", (uni_id, student_id)
        )
        conn.execute(
            "INSERT INTO messages (thread_id, sender_id, body) VALUES (?, ?, ?)",
            (thread.lastrowid, student_id, f"Hello, I applied to {program}. Is a motivation letter required?"),
        )


def demo(conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    uni_id = _university_id(conn, args.university)
    if uni_id is None:
        print(f"unknown university slug: {args.university}", file=sys.stderr)
        return 1
    has_school = conn.execute(
        "SELECT 1 FROM users WHERE role = 'school' AND university_id = ? LIMIT 1", (uni_id,)
    ).fetchone()
    if not has_school:
        print(
            f"{args.university} has no school account yet: create one in the admin console "
            "(/admin, School accounts tab) first.",
            file=sys.stderr,
        )
        return 1
    tag = secrets.token_hex(2)
    for row in DEMO_STUDENTS:
        _demo_student(conn, uni_id, row, secrets.token_urlsafe(12), tag)
    conn.commit()
    print(f"added {len(DEMO_STUDENTS)} sample applicants to {args.university}; sign in with its school account")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--university", default="tu-munich", help="university slug (default: tu-munich)")
    args = parser.parse_args(argv)
    db.init_db(seed_universities=True)
    with db.get_connection() as conn:
        return demo(conn, args)


if __name__ == "__main__":
    raise SystemExit(main())
