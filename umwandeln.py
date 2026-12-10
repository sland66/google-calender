"""Liest  kalender.ics (vom Workflow heruntergeladen) und schreibt events.json.
Nur KOMMENDE Termine. Serien, Ausnahmen, ganztägige Termine und Zeitzonen werden berücksichtigt.
"""
TAGE_VORAUS = 180            # so viele Tage in die Zukunft
MAX_TERMINE = 50             # höchstens so viele Termine (0 = alle)
BESCHREIBUNG_ZEIGEN = True   # False = Beschreibungen nicht veröffentlichen
ZEITZONE = "Europe/Berlin"

import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events


def reiner_text(wert) -> str:
    text = str(wert or "")
    text = re.sub(r"<br\s*/?>|</p>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def main():
    roh = Path("kalender.ics").read_bytes() if Path("kalender.ics").exists() else b""
    if b"BEGIN:VCALENDAR" not in roh:
        sys.exit("Fehler: kalender.ics ist kein Kalender. Ist das Secret ICAL_URL richtig eingetragen?")

    tz = ZoneInfo(ZEITZONE)
    jetzt = dt.datetime.now(tz)
    heute = jetzt.date()
    bis = jetzt + dt.timedelta(days=TAGE_VORAUS)

    kalender = icalendar.Calendar.from_ical(roh)
    termine = []
    for ev in recurring_ical_events.of(kalender).between(jetzt - dt.timedelta(days=1), bis):
        if str(ev.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start = ev["DTSTART"].dt
        ganztags = not isinstance(start, dt.datetime)
        if ev.get("DTEND"):
            ende = ev["DTEND"].dt
        elif ev.get("DURATION"):
            ende = start + ev["DURATION"].dt
        else:
            ende = start + dt.timedelta(days=1) if ganztags else start

        if ganztags:
            if ende <= heute:
                continue
        else:
            if start.tzinfo is None:
                start, ende = start.replace(tzinfo=tz), ende.replace(tzinfo=tz)
            start, ende = start.astimezone(tz), ende.astimezone(tz)
            if max(start, ende) <= jetzt:
                continue

        t = {
            "title": str(ev.get("SUMMARY", "")).strip() or "(ohne Titel)",
            "start": start.isoformat(),
            "end": ende.isoformat(),
            "allDay": ganztags,
            "location": str(ev.get("LOCATION", "")).strip(),
        }
        if BESCHREIBUNG_ZEIGEN:
            t["description"] = reiner_text(ev.get("DESCRIPTION"))
        termine.append(t)

    termine.sort(key=lambda t: (t["start"][:10], not t["allDay"], t["start"]))
    if MAX_TERMINE > 0:
        termine = termine[:MAX_TERMINE]

    Path("events.json").write_text(
        json.dumps({"events": termine}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"{len(termine)} Termine in events.json geschrieben.")


if __name__ == "__main__":
    main()
