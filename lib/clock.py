from datetime import date, datetime
from zoneinfo import ZoneInfo
import streamlit as st

TZ = ZoneInfo("Europe/Berlin")

def now_berlin() -> datetime:
    return datetime.now(TZ)

def debug_on() -> bool:
    """DEBUG = true in secrets: debug panel, and lib/db serves local_db/ instead of Supabase. Never on the deployed app."""
    try:
        return st.secrets.get("DEBUG", False) is True
    except Exception:   # no secrets file: scripts and tests
        return False

def debug_today() -> date | None:
    """Simulated date: the debug panel's (local DEBUG mode), or the test kid's test_today set in Admin > Pruebas.
    None for real kids, so their calendar always runs on the real date."""
    if debug_on():
        return st.session_state.get("debug_today")
    kid = st.session_state.get("kid") or {}
    return date.fromisoformat(kid["test_today"]) if kid.get("is_test") and kid.get("test_today") else None

def today_berlin() -> date:
    return debug_today() or now_berlin().date()
