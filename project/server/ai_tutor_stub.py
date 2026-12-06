"""Modular placeholder for the Adaptive AI Orientation Tutor."""

import json
import sqlite3
from typing import Any, Mapping, Optional

from .i18n import msg

# Well-known tech employers per country, so the placeholder insight is not France-centric.
SAMPLE_EMPLOYERS: dict[str, list[str]] = {
    "FR": ["Mistral AI", "Doctolib", "OVHcloud"],
    "DE": ["SAP", "Siemens", "Zalando"],
    "NL": ["ASML", "Adyen", "Booking.com"],
    "BE": ["Proximus", "Barco", "UCB"],
    "ES": ["Telefónica", "Glovo", "Inditex"],
    "PT": ["Farfetch", "OutSystems", "Talkdesk"],
    "IT": ["Leonardo", "Prysmian", "Satispay"],
    "AT": ["Dynatrace", "Bitpanda", "Red Bull"],
    "CH": ["Roche", "Logitech", "ABB"],
    "SE": ["Spotify", "Ericsson", "Klarna"],
    "DK": ["Maersk", "Novo Nordisk", "Lego"],
    "FI": ["Nokia", "Supercell", "Wolt"],
    "NO": ["Equinor", "Telenor", "Cognite"],
    "IE": ["Stripe", "Intercom", "Workhuman"],
    "PL": ["CD Projekt", "Allegro", "InPost"],
    "CZ": ["Avast", "Škoda Auto", "Kiwi.com"],
    "RO": ["UiPath", "Bitdefender", "Emag"],
    "EE": ["Skype", "Bolt", "Wise"],
    "LT": ["Vinted", "Nord Security", "Telesoftas"],
    "LU": ["SES", "Amazon Luxembourg", "Spuerkeess"],
}
DEFAULT_EMPLOYERS = ["ASML", "SAP", "Spotify"]


def generate_tutor_stub_advice(
    conn: sqlite3.Connection,
    user: Optional[Mapping[str, Any]],
    payload: Mapping[str, Any],
    lang: str,
    reason: str = "tutor_stub_msg",
) -> tuple[int, dict[str, Any]]:
    """Return sample guidance; `reason` is the i18n key telling the student why it is not a live answer."""
    prompt_text = str(payload.get("prompt", "")).strip()
    target_career = str(payload.get("target_career", "")).strip()

    response = {
        "status": "stub",
        "message": msg(reason, lang),
        "lang": lang,
        "recommended_criteria_codes": [
            "tuition_annual_eur",
            "graduate_employment_rate_pct",
            "wanted_salary_start_eur",
            "erasmus_bilateral_partners_count",
        ],
        "career_salary_insight": {
            "target_career": target_career or ("Ingénieur logiciel" if lang == "fr" else "Software Engineer"),
            "sector_placeholder": "Tech & AI",
            "sample_companies": SAMPLE_EMPLOYERS.get(
                str((user or {}).get("home_country") or "").upper(), DEFAULT_EMPLOYERS
            ),
            "estimated_start_salary_eur": 44000,
        },
    }
    if user is not None and prompt_text:
        save_session(conn, user["id"], lang, prompt_text, response)
    return 200, response


def save_session(conn: sqlite3.Connection, user_id: int, lang: str, prompt_text: str, response: Mapping[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO ai_tutor_sessions (user_id, lang, prompt_text, response_json)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, lang, prompt_text, json.dumps(response, ensure_ascii=False)),
    )
    conn.commit()

