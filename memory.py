"""Long-term memory: case_notebook.json. Notes kabhi delete nahi hote, sirf retract hote hain."""
import json
import os
from datetime import datetime

NOTEBOOK_FILE = os.getenv("NOTEBOOK_FILE", "case_notebook.json")
KINDS = ("clue", "suspect_status", "hypothesis")


def _read() -> list:
    # Agar file nahi hai (ya kharab hai) to khaali notebook se shuru, case_file.json ko koi farq nahi
    try:
        with open(NOTEBOOK_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _write(notes: list) -> None:
    with open(NOTEBOOK_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, indent=2, ensure_ascii=False)


def save_note(kind: str, text: str, source: str, confidence: float) -> dict:
    """Save one finding in the case notebook so it survives restarts.
    kind must be one of: clue (a verified piece of evidence), suspect_status (a suspect ruled
    out or still possible, with the reason) or hypothesis (an unconfirmed idea).
    source is where the fact came from (for example the camera or log name).
    confidence is a number from 0 to 1. Call this after every important finding."""
    if kind not in KINDS:
        return {"error": f"Invalid kind '{kind}'.", "valid_kinds": list(KINDS)}
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        return {"error": "confidence must be a number between 0 and 1."}
    if not 0 <= confidence <= 1:
        return {"error": "confidence must be between 0 and 1."}
    if not text or not text.strip():
        return {"error": "text must not be empty."}
    notes = _read()
    for n in notes:
        if n["status"] == "active" and n["kind"] == kind and n["text"].strip().lower() == text.strip().lower():
            return {"saved": False, "message": "This note already exists, nothing duplicated.", "note": n}
    note = {
        "id": max((n["id"] for n in notes), default=0) + 1,
        "kind": kind,
        "text": text.strip(),
        "source": source,
        "confidence": confidence,
        "status": "active",
        "retract_reason": None,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }
    notes.append(note)
    _write(notes)
    return {"saved": True, "note": note}


def save_notes(notes: list) -> dict:
    """Save SEVERAL findings in the case notebook in ONE call, to save time. `notes` is a list of objects,
    each with kind (clue, suspect_status or hypothesis), text, source and confidence (0 to 1),
    following the same rules as save_note. Use it when you have many findings to record at once."""
    if not isinstance(notes, list) or not notes:
        return {"error": "notes must be a non-empty list of objects with kind, text, source and confidence."}
    out = []
    for n in notes:
        if not isinstance(n, dict):
            out.append({"error": "each note must be an object"})
            continue
        r = save_note(n.get("kind", ""), n.get("text", ""), n.get("source", ""), n.get("confidence"))
        out.append({"id": r["note"]["id"], "saved": r.get("saved", False), "text": r["note"]["text"]} if "note" in r else r)
    return {"saved_count": sum(1 for r in out if r.get("saved")), "results": out}


def recall_notes(kind: str = "", keyword: str = "", include_retracted: bool = False) -> dict:
    """Look up notes in the case notebook. Optionally filter by kind (clue, suspect_status,
    hypothesis) and/or a keyword that must appear in the note text or source. Only active notes
    are returned unless include_retracted is true. Use this to check what is already known
    before calling a case tool again."""
    kind = kind or ""          # kuch models khaali parameter ke bajaye null bhej dete hain
    keyword = keyword or ""
    include_retracted = bool(include_retracted)
    notes = _read()
    out = []
    for n in notes:
        if n["status"] != "active" and not include_retracted:
            continue
        if kind and n["kind"] != kind:
            continue
        if keyword and keyword.lower() not in (n["text"] + " " + str(n["source"])).lower():
            continue
        out.append(n)
    if not out:
        return {"count": 0, "notes": [], "message": "No matching notes."}
    return {"count": len(out), "notes": out}


def retract_note(note_id: int, reason: str) -> dict:
    """Retract (never delete) a note whose evidence has changed. Needs the note id and a clear
    reason. The old note stays in the notebook, marked retracted, as an audit trail.
    After retracting, save the corrected finding with save_note."""
    if not reason or not reason.strip():
        return {"error": "A reason is required to retract a note."}
    notes = _read()
    for n in notes:
        if n["id"] == note_id:
            if n["status"] == "retracted":
                return {"error": f"Note {note_id} is already retracted.", "note": n}
            n["status"] = "retracted"
            n["retract_reason"] = reason.strip()
            n["retracted_at"] = datetime.now().isoformat(timespec="seconds")
            _write(notes)
            return {"retracted": True, "note": n}
    return {"error": f"No note with id {note_id}.", "valid_ids": [n["id"] for n in notes]}


def active_notes_text() -> str:
    """Active notes as plain lines, used to load the notebook into the agent's context at startup."""
    active = [n for n in _read() if n["status"] == "active"]
    if not active:
        return "(the notebook is empty: this is a fresh investigation)"
    return "\n".join(
        f"#{n['id']} [{n['kind']}] (confidence {n['confidence']}) {n['text']} [source: {n['source']}]"
        for n in active
    )
