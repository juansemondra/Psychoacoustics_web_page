"""Listening test. Run with: python app.py"""

from __future__ import annotations

import csv
import io
import os
import random
import threading
import webbrowser
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, send_file, session, url_for

from listening.assign import assign_trials, with_ref_score
from listening.db import (
    create_participant,
    database_path,
    export_rows,
    init_db,
    insert_plan,
    mark_comprehension,
    participant,
    save_response,
    storage_warning,
    trial,
)
from listening.library import file_token, folder_for, resolve_token, scan

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DB_PATH = DATA / "listening.db"
TRIAL_COUNT = 5


class _NeedRedirect(Exception):
    def __init__(self, location: str) -> None:
        self.location = location

JAZZ_CHOICES = (
    ("never", "Never"),
    ("yearly", "A few times a year"),
    ("monthly", "Monthly"),
    ("weekly", "Weekly"),
    ("daily", "Daily"),
)
HEARING_CHOICES = (
    ("no_loss", "I know of no hearing loss"),
    ("known_loss", "I have a known hearing loss"),
    ("undisclosed", "Prefer not to say"),
)
PLAYBACK_CHOICES = (
    ("speakers", "Loudspeakers"),
    ("headphones", "Headphones"),
)
ATTRIBUTIONS = {
    "ensemble": "Part of the ensemble's own timbre",
    "production": "A production change made after the performance",
    "none": "I hear no clear difference",
}
SCALE_FIELDS = (
    "similarity_overall",
    "similarity_tonal",
    "similarity_dynamics",
    "similarity_space",
)


def create_app() -> Flask:
    global DB_PATH
    DB_PATH = database_path(DATA / "listening.db")
    app = Flask(__name__)
    app.secret_key = _secret_key()
    init_db(DB_PATH)

    @app.context_processor
    def _storage_banner():
        return {"storage_warning": storage_warning()}

    @app.errorhandler(_NeedRedirect)
    def _redirect(exc: _NeedRedirect):
        return redirect(exc.location)

    @app.get("/")
    def index():
        person = _current_participant()
        if person is None:
            return render_template(
                "consent.html",
                jazz_choices=JAZZ_CHOICES,
                hearing_choices=HEARING_CHOICES,
                playback_choices=PLAYBACK_CHOICES,
                error="",
                form={},
            )
        if not person["comprehension_passed"]:
            return redirect(url_for("instructions"))
        return redirect(url_for("next_trial"))

    @app.post("/consent")
    def consent():
        form = {
            "age": request.form.get("age", "").strip(),
            "music_years": request.form.get("music_years", "").strip(),
            "mixing_years": request.form.get("mixing_years", "").strip(),
            "jazz_listening": request.form.get("jazz_listening", ""),
            "hearing": request.form.get("hearing", ""),
            "playback": request.form.get("playback", ""),
            "participant_code": request.form.get("participant_code", "").strip()[:40],
        }
        error = _validate_consent(form, request.form.get("adult"), request.form.get("agree"))
        if error:
            return render_template(
                "consent.html",
                jazz_choices=JAZZ_CHOICES,
                hearing_choices=HEARING_CHOICES,
                playback_choices=PLAYBACK_CHOICES,
                error=error,
                form=form,
            ), 400
        participant_id = create_participant(
            DB_PATH,
            {
                "age": int(form["age"]),
                "music_years": float(form["music_years"]),
                "mixing_years": float(form["mixing_years"]),
                "jazz_listening": form["jazz_listening"],
                "hearing": form["hearing"],
                "playback": form["playback"],
                "participant_code": form["participant_code"],
            },
        )
        session["participant_id"] = participant_id
        return redirect(url_for("instructions"))

    @app.get("/instructions")
    def instructions():
        person = _require_participant()
        library = scan(ROOT)
        return render_template(
            "instructions.html",
            passed=bool(person["comprehension_passed"]),
            error="",
            answers={},
            library=library,
            placeholder=_placeholders(),
            repeats=_will_repeat(library),
        )

    @app.post("/instructions")
    def instructions_submit():
        person = _require_participant()
        if person["comprehension_passed"]:
            return redirect(url_for("next_trial"))
        answers = {
            "heard": request.form.get("heard", ""),
            "scale": request.form.get("scale", ""),
        }
        if answers["heard"] != "three" or answers["scale"] != "x":
            library = scan(ROOT)
            return render_template(
                "instructions.html",
                passed=False,
                error="Check the two answers against the instructions above, then submit them again.",
                answers=answers,
                library=library,
                placeholder=_placeholders(),
                repeats=_will_repeat(library),
            ), 400
        mark_comprehension(DB_PATH, person["id"])
        _ensure_plan(person["id"])
        return redirect(url_for("next_trial"))

    @app.get("/trial")
    def next_trial():
        person = _require_ready()
        first = trial(DB_PATH, person["id"], 1)
        if first is None:
            library = scan(ROOT)
            return render_template("need_audio.html", library=library, placeholder=_placeholders()), 409
        for index in range(1, TRIAL_COUNT + 1):
            row = trial(DB_PATH, person["id"], index)
            if row["submitted_at"] is None:
                return redirect(url_for("show_trial", number=index))
        return redirect(url_for("done"))

    @app.get("/trial/<int:number>")
    def show_trial(number: int):
        person = _require_ready()
        if number < 1 or number > TRIAL_COUNT:
            abort(404)
        row = trial(DB_PATH, person["id"], number)
        if row is None:
            library = scan(ROOT)
            return render_template("need_audio.html", library=library, placeholder=_placeholders()), 409
        for earlier_index in range(1, number):
            earlier = trial(DB_PATH, person["id"], earlier_index)
            if earlier is None or earlier["submitted_at"] is None:
                return redirect(url_for("next_trial"))
        if row["submitted_at"] is not None:
            return render_template("saved.html", number=number, last=number == TRIAL_COUNT)
        media, upcoming = _page_media(person["id"], number, row)
        return render_template(
            "trial.html",
            trial=row,
            media=media,
            next_media=upcoming,
            number=number,
            total=TRIAL_COUNT,
            error="",
            placeholder=_placeholders(),
            repeats=_will_repeat(scan(ROOT)),
        )

    @app.post("/trial/<int:number>")
    def submit_trial(number: int):
        person = _require_ready()
        row = trial(DB_PATH, person["id"], number)
        if row is None:
            abort(404)
        if row["submitted_at"] is not None:
            return redirect(url_for("next_trial"))
        parsed, error = _parse_trial(request.form)
        if error:
            media, upcoming = _page_media(person["id"], number, row)
            return render_template(
                "trial.html",
                trial=row,
                media=media,
                next_media=upcoming,
                number=number,
                total=TRIAL_COUNT,
                error=error,
                placeholder=_placeholders(),
                repeats=_will_repeat(scan(ROOT)),
            ), 400
        save_response(DB_PATH, person["id"], number, parsed)
        if number == TRIAL_COUNT:
            return redirect(url_for("done"))
        return redirect(url_for("show_trial", number=number + 1))

    @app.get("/done")
    def done():
        person = _require_ready()
        return render_template("done.html", finished=bool(person["finished"]))

    @app.get("/media/<token>")
    def media(token: str):
        path = resolve_token(ROOT, token, app.secret_key)
        if path is None:
            abort(404)
        response = send_file(path, conditional=True, max_age=31_536_000)
        # The address already identifies this exact file, so the browser can keep it
        # and skip the download on the next question.
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    @app.get("/export.csv")
    def export_csv():
        rows = export_rows(DB_PATH)
        fieldnames = [
            "participant_id",
            "created_at",
            "age",
            "music_years",
            "mixing_years",
            "jazz_listening",
            "hearing",
            "playback",
            "participant_code",
            "finished",
            "trial_index",
            "sum_file",
            "x_file",
            "x_condition",
            "y_file",
            "y_condition",
            "similarity_overall",
            "similarity_tonal",
            "similarity_dynamics",
            "similarity_space",
            "with_ref_similarity_overall",
            "with_ref_similarity_tonal",
            "with_ref_similarity_dynamics",
            "with_ref_similarity_space",
            "attribution",
            "comment",
            "submitted_at",
        ]
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            record = {key: row[key] for key in row.keys()}
            for source, target in (
                ("similarity_overall", "with_ref_similarity_overall"),
                ("similarity_tonal", "with_ref_similarity_tonal"),
                ("similarity_dynamics", "with_ref_similarity_dynamics"),
                ("similarity_space", "with_ref_similarity_space"),
            ):
                rating = record.get(source)
                record[target] = "" if rating is None else with_ref_score(int(rating), record["x_condition"])
            writer.writerow({key: record.get(key, "") for key in fieldnames})
        return buffer.getvalue(), 200, {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": "attachment; filename=listening_responses.csv",
        }

    return app


def _validate_consent(form: dict[str, str], adult: str | None, agree: str | None) -> str:
    if adult != "yes" or agree != "yes":
        return "Confirm that you are 18 or older and that you agree to take part."
    try:
        age = int(form["age"])
    except ValueError:
        return "Enter your age as a whole number."
    if age < 18 or age > 100:
        return "Enter an age from 18 to 100."
    for key, label in (("music_years", "years of musical experience"), ("mixing_years", "years of mixing experience")):
        try:
            value = float(form[key])
        except ValueError:
            return f"Enter {label} as a number. Use 0 if none."
        if value < 0 or value > 80:
            return f"Enter {label} between 0 and 80."
    if form["jazz_listening"] not in {key for key, _label in JAZZ_CHOICES}:
        return "Choose how often you listen to jazz."
    if form["hearing"] not in {key for key, _label in HEARING_CHOICES}:
        return "Choose a hearing answer."
    if form["playback"] not in {key for key, _label in PLAYBACK_CHOICES}:
        return "Choose headphones or loudspeakers."
    return ""


def _parse_trial(form) -> tuple[dict[str, object], str]:
    if form.get("played_ref") != "1" or form.get("played_x") != "1" or form.get("played_y") != "1":
        return {}, "Play the reference and both mixes before you answer."
    parsed: dict[str, object] = {}
    for field in SCALE_FIELDS:
        raw = form.get(field, "")
        if raw not in {str(number) for number in range(1, 11)}:
            return {}, "Choose a rating from 1 to 10 on every scale."
        parsed[field] = int(raw)
    attribution = form.get("attribution", "")
    if attribution not in ATTRIBUTIONS:
        return {}, "Choose where the remaining difference seems to belong."
    parsed["attribution"] = attribution
    parsed["comment"] = form.get("comment", "").strip()[:2000]
    return parsed, ""


def _current_participant():
    participant_id = session.get("participant_id")
    if not participant_id:
        return None
    return participant(DB_PATH, int(participant_id))


def _require_participant():
    person = _current_participant()
    if person is None:
        raise _NeedRedirect(url_for("index"))
    return person


def _require_ready():
    person = _require_participant()
    if not person["comprehension_passed"]:
        raise _NeedRedirect(url_for("instructions"))
    _ensure_plan(person["id"])
    return person


def _ensure_plan(participant_id: int) -> None:
    library = scan(ROOT)
    if not library.ready:
        return
    insert_plan(DB_PATH, participant_id, assign_trials(library, random.Random(), TRIAL_COUNT))


def _will_repeat(library) -> bool:
    if not library.ready:
        return False
    return len(library.no_ref) < TRIAL_COUNT or len(library.with_ref) < TRIAL_COUNT


def _issue(kind: str, filename: str) -> str:
    path = ROOT / folder_for(kind) / filename
    return url_for("media", token=file_token(kind, path, app.secret_key))


def _media_urls(row) -> dict[str, str]:
    """Same file always gets the same address, so the browser downloads it once."""
    return {
        "ref": _issue("sum", row["sum_file"]),
        "x": _issue(row["x_condition"], row["x_file"]),
        "y": _issue(row["y_condition"], row["y_file"]),
    }


def _page_media(participant_id: int, number: int, row) -> tuple[dict[str, str], list[str]]:
    media = _media_urls(row)
    upcoming: list[str] = []
    if number < TRIAL_COUNT:
        following = trial(DB_PATH, participant_id, number + 1)
        if following is not None:
            current = set(media.values())
            upcoming = [url for url in _media_urls(following).values() if url not in current]
    return media, upcoming


def _placeholders() -> bool:
    return (ROOT / "PLACEHOLDERS.txt").is_file()


def _secret_key() -> str:
    configured = os.environ.get("SECRET_KEY", "").strip()
    if configured:
        return configured
    if os.environ.get("VERCEL"):
        return "set-SECRET_KEY-in-the-vercel-project-settings"
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "secret_key"
    if path.is_file():
        return path.read_text(encoding="utf-8")
    key = os.urandom(24).hex()
    path.write_text(key, encoding="utf-8")
    return key


app = create_app()


def main() -> None:
    url = "http://127.0.0.1:8742"
    if os.environ.get("OPEN_BROWSER", "1") != "0":
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=8742, debug=False, threaded=True)


if __name__ == "__main__":
    main()
