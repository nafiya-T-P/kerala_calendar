"""Kerala Panchangam: a Flask app. Python builds the pages, Jinja fills the HTML. No JavaScript."""
import calendar
from datetime import date
import pandas as pd
import unicodedata
from flask import Flask, render_template, request

app = Flask(__name__)
YEAR = 2027
MONTHS = list(calendar.month_name)[1:]

# English search words -> Malayalam festival names in the CSV
ALIASES = {
    "onam": ["തിരുവോണം"], "thiruvonam": ["തിരുവോണം"], "vishu": ["വിഷു"],
    "christmas": ["ക്രിസ്മസ്", "ക്രിസ്തുമസ്", "ക്രിസ്തുമസ്സ്"],
    "easter": ["ഈസ്റ്റർ"], "good friday": ["ദുഃഖവെള്ളി"],
    "eid": ["ഈദ്", "ഈദുൽ", "ബക്രീദ്"],
    "ramzan": ["ഈദുൽ ഫിത്ർ", "റംസാൻ"],
    "bakrid": ["ബക്രീദ്", "ഈദുൽ അദ്ഹ"],
    "muharram": ["മുഹറം"], "diwali": ["ദീപാവലി"], "pooram": ["പൂരം"],
    "shivaratri": ["ശിവരാത്രി"], "pongala": ["പൊങ്കാല"], "navami": ["നവമി"],
    "vijayadashami": ["വിജയദശമി"], "independence": ["സ്വാതന്ത്ര്യ"],
    "republic": ["റിപ്പബ്ലിക്"], "gandhi": ["ഗാന്ധി"],
}

def _clean(text):
    """Remove duplicate parts such as 'Sunday; Sunday'."""
    parts = []
    for p in str(text).split(";"):
        p = p.strip()
        if p and p not in parts:
            parts.append(p)
    return "; ".join(parts)


def load_days():
    df = pd.read_csv("calendar_2027.csv", encoding="utf-8-sig").fillna("")
    days = {}
    for r in df.itertuples():
        d = date.fromisoformat(r.English_Date)
        days[d] = {
            "date": d,
            "weekday": r.English_Day,
            "ml_day": r.Malayalam_Day,
            "ml_month": r.Malayalam_Month,
            "ml_date": int(r.Malayalam_Date),
            "kollavarsham": int(r.Kollavarsham_Year),
            "festival": r.Festival_or_Event.split(";")[0].strip(),
            "festival_full": _clean(r.Festival_or_Event),
            "holiday": r.Is_Holiday == "Yes",
            "type": _clean(r.Holiday_or_Event_Type),
            "sunday": r.English_Day == "Sunday",
        }
    return days


DAYS = load_days()
ORDERED = sorted(DAYS)


def month_weeks(month):
    """Return the month as a list of weeks. Each week has 7 items (a day dict or None)."""
    cal = calendar.Calendar(firstweekday=6)  # week starts on Sunday
    weeks = []
    for week in cal.monthdatescalendar(YEAR, month):
        weeks.append([DAYS.get(d) if d.month == month else None for d in week])
    return weeks


def pretty(d):
    return f"{d['weekday']}, {d['date'].day} {MONTHS[d['date'].month - 1]} {YEAR}"


app.jinja_env.globals.update(pretty=pretty, MONTHS=MONTHS)


def _norm(text):
    """Normalise Malayalam text so invisible characters don't break matching."""
    return (unicodedata.normalize("NFC", str(text))
            .replace("\u200d", "").replace("\u200c", "").lower())


def search(q):
    q = _norm(q).strip()
    if not q:
        return []
    keys = [q]
    for en, mls in ALIASES.items():
        if q in en or en in q:
            keys += [_norm(m) for m in mls]
    hits = []
    for d in ORDERED:
        info = DAYS[d]
        name = _norm(info["festival_full"])
        if name and any(k in name for k in keys):
            hits.append(info)
        elif MONTHS[d.month - 1].lower() == q and d.day == 1:
            hits.append(info)
    return hits


@app.route("/")
def home():
    month = request.args.get("month", type=int, default=1)
    month = min(max(month, 1), 12)
    day = request.args.get("day", type=int, default=1)
    day = min(max(day, 1), calendar.monthrange(YEAR, month)[1])
    selected = DAYS[date(YEAR, month, day)]
    q = request.args.get("q", "")
    results = search(q)
    banner = None
    if q and results:
        first = results[0]
        banner = f"{first['festival'] or first['ml_month']} falls on {pretty(first)}"
        selected = first
        month = first["date"].month
    elif q:
        banner = "No match found. Try another festival or month name."
    weeks = month_weeks(month)
    in_month = [d for w in weeks for d in w if d]
    months_ml = [in_month[0]["ml_month"]]
    if in_month[-1]["ml_month"] != months_ml[0]:
        months_ml.append(in_month[-1]["ml_month"])
    upcoming = [DAYS[d] for d in ORDERED if d > selected["date"] and DAYS[d]["festival"]][:5]
    return render_template(
        "calendar.html", weeks=weeks, month=month, selected=selected, q=q,
        results=results[:12], banner=banner, upcoming=upcoming,
        ml_range=" – ".join(months_ml), page="calendar",
    )


def listing(holidays_only):
    month = request.args.get("month", default="all")
    items = []
    for d in ORDERED:
        info = DAYS[d]
        if holidays_only and not (info["holiday"] and not info["sunday"]):
            continue
        if not holidays_only and not info["festival"]:
            continue
        if month != "all" and d.month != int(month):
            continue
        items.append(info)
    return render_template(
        "list.html", items=items, month=month,
        title="Holidays in 2027" if holidays_only else "Festivals in 2027",
        page="holidays" if holidays_only else "festivals",
    )


@app.route("/festivals")
def festivals():
    return listing(False)


@app.route("/holidays")
def holidays():
    return listing(True)


if __name__ == "__main__":
    app.run(debug=True)