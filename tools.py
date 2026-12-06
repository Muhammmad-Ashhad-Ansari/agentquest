"""Agent Byte ke 4 gadgets. Sab data case_file.json se aata hai, kuch hard-coded nahi."""
import json
import os

# Case B ke liye: sirf file ka naam badlo (ya CASE_FILE env variable set karo)
CASE_FILE = os.getenv("CASE_FILE", "case_file.json")


def _load() -> dict:
    # Har call par file dobara khulti hai, taake file swap karne par naya case chale
    with open(CASE_FILE, encoding="utf-8") as f:
        return json.load(f)


def search_clue(keyword: str) -> dict:
    """Search the case file for clues matching a keyword.
    Use this when you need evidence: footprints, notes, cameras, crumbs, logs, or a suspect's name.
    Matches the keyword (ignoring upper/lower case) against each clue's keyword list and its text.
    Use the keyword 'all' to list every clue in the case file.
    Returns every matching clue with id, text, source and reliability, or a friendly message
    if nothing matches."""
    case = _load()
    kw = keyword.strip().lower()
    show_all = kw in ("", "all", "*")
    matches = []
    for clue in case.get("clues", []):
        in_keywords = any(kw in k.lower() or k.lower() in kw for k in clue["keywords"])
        in_text = kw in clue["text"].lower()
        if show_all or in_keywords or in_text:
            matches.append({
                "id": clue["id"],
                "text": clue["text"],
                "source": clue["source"],
                "reliability": clue["reliability"],
            })
    if not matches:
        return {"matches": [], "message": f"Nothing found for '{keyword}'. Try another keyword or 'all'."}
    return {"matches": matches}


def list_suspects() -> dict:
    """List every suspect in the case file, plus the scene of the crime and the case title.
    Use this first whenever you must investigate everyone, because suspect names must never be guessed."""
    case = _load()
    return {"case_title": case.get("case_title"), "scene": case.get("scene"), "suspects": case.get("suspects", [])}


def check_opportunity(suspect: str, window_end: str) -> dict:
    """Work out in ONE step whether `suspect` could have reached the scene before the theft window ended.
    It looks up the suspect's last confirmed place and time, the walking time from there to the scene,
    adds them to get the earliest arrival, and compares that with `window_end` (HH:MM, the END of the
    theft window, which you must read from the clues first). Returns place, confirmed_until, travel_minutes,
    earliest_arrival, relation (BEFORE, SAME or AFTER the window end) and could_do_it (true or false).
    Use it to check many suspects quickly; use check_alibi, travel_time, add_minutes and compare_times
    when you need to show each step separately."""
    a = check_alibi(suspect)
    if "error" in a:
        return a
    tr = travel_time(a["place"])
    if "error" in tr:
        return tr
    arrival = add_minutes(a["confirmed_until"], tr["minutes_to_scene"])
    if "error" in arrival:
        return arrival
    cmp = compare_times(arrival["result"], window_end)
    if "error" in cmp:
        return cmp
    return {
        "suspect": a["suspect"], "place": a["place"],
        "confirmed_from": a["confirmed_from"], "confirmed_until": a["confirmed_until"],
        "alibi_source": a["source"], "travel_minutes": tr["minutes_to_scene"],
        "earliest_arrival": arrival["result"], "window_end": window_end.strip(),
        "relation": cmp["relation"], "could_do_it": cmp["relation"] in ("BEFORE", "SAME"),
    }


def get_late_clues() -> list:
    """(Not an LLM tool.) Late clues that arrive after the verdict, used by the --tip option."""
    return _load().get("late_clues", [])


def decode_message(text: str, shift: int) -> dict:
    """Decode a Caesar-cipher message by moving every letter BACK by `shift` places.
    Use this whenever a clue contains a coded note. Do not decode by yourself,
    because language models make mistakes on letter-level ciphers. Spaces and
    punctuation are kept as they are."""
    out = []
    for ch in text:
        if ch.isalpha() and ch.isascii():
            base = ord("A") if ch.isupper() else ord("a")
            out.append(chr((ord(ch) - base - shift) % 26 + base))
        else:
            out.append(ch)
    return {"decoded": "".join(out), "shift_used": shift}


def check_alibi(suspect: str) -> dict:
    """Return where `suspect` was confirmed to be, and until when.
    Use this when you need to know if a suspect could have been at the scene.
    Returns place, confirmed_from, confirmed_until and source. Valid names come
    from the case file; a wrong name returns the list of valid names."""
    case = _load()
    alibis = case["alibis"]
    for name, record in alibis.items():
        if name.lower() == suspect.strip().lower():
            return {"suspect": name, **record}
    return {"error": f"Unknown suspect '{suspect}'.", "valid_suspects": list(alibis.keys())}


def travel_time(place: str) -> dict:
    """Return how many minutes it takes to walk from `place` to the scene of the crime.
    Use this together with check_alibi: pass the exact place returned by check_alibi for
    that suspect (for example the suspect's alibi place), never the scene itself.
    A wrong place name returns the list of valid places."""
    case = _load()
    times = case["travel_minutes_to_scene"]
    if place.strip().lower() == case["scene"].lower():
        return {"place": case["scene"], "minutes_to_scene": 0,
                "note": "This is the scene itself. Pass a suspect's alibi place instead."}
    for name, minutes in times.items():
        if name.lower() == place.strip().lower():
            return {"place": name, "minutes_to_scene": minutes, "scene": case["scene"]}
    return {"error": f"Unknown place '{place}'.", "valid_places": list(times.keys())}


def add_minutes(time: str, minutes: int) -> dict:
    """Add `minutes` to a 24-hour clock time written as HH:MM and return the new time as HH:MM.
    Always use this for clock arithmetic (for example confirmed_until + travel minutes)
    instead of calculating in your head. Negative minutes subtract."""
    try:
        hh, mm = time.strip().split(":")
        total = int(hh) * 60 + int(mm)
        if not (0 <= int(hh) < 24 and 0 <= int(mm) < 60):
            raise ValueError
    except ValueError:
        return {"error": f"'{time}' is not a valid HH:MM time (24-hour clock), e.g. 13:45."}
    total += int(minutes)
    day_shift, total = divmod(total, 24 * 60)
    out = f"{total // 60:02d}:{total % 60:02d}"
    result = {"time": time.strip(), "minutes_added": int(minutes), "result": out}
    if day_shift:
        result["day_shift"] = day_shift
    return result


def compare_times(time_a: str, time_b: str) -> dict:
    """Compare two 24-hour clock times written as HH:MM and say whether time_a is BEFORE,
    AFTER or the SAME as time_b. Always use this to compare times (for example the earliest
    arrival against the end of the theft window) instead of judging by yourself."""
    try:
        a_h, a_m = time_a.strip().split(":")
        b_h, b_m = time_b.strip().split(":")
        a = int(a_h) * 60 + int(a_m)
        b = int(b_h) * 60 + int(b_m)
        if not all(0 <= x < 24 * 60 for x in (a, b)) or int(a_m) > 59 or int(b_m) > 59:
            raise ValueError
    except ValueError:
        return {"error": "Both times must be valid HH:MM on a 24-hour clock, e.g. 13:45."}
    if a < b:
        relation = "BEFORE"
    elif a > b:
        relation = "AFTER"
    else:
        relation = "SAME"
    return {"time_a": time_a.strip(), "time_b": time_b.strip(), "relation": relation,
            "summary": f"{time_a.strip()} is {relation} {time_b.strip()}" if relation != "SAME"
            else f"{time_a.strip()} is the SAME as {time_b.strip()}"}


if __name__ == "__main__":
    # Quick self-test: python tools.py
    print(search_clue("footprints"))
    print(search_clue("CCTV"))
    print(search_clue("xyz"))
    print(len(search_clue("all")["matches"]), "clues via all")
    print(search_clue("Prof. Pixel"))
    print(list_suspects())
    print(get_late_clues())
    print(check_opportunity("Librarian Loss", "13:30"))
    print(check_opportunity("Bob", "13:30"))
    print(decode_message("FUXPEV OHDG WR D TXLHW SODFH", 3))
    print(check_alibi("prof. pixel"))
    print(check_alibi("Bob"))
    print(travel_time("Library"))
    print(travel_time("Moon"))
    print(travel_time("Cafeteria"))
    print(add_minutes("13:45", 10))
    print(add_minutes("13:10", 8))
    print(add_minutes("25:99", 5))
    print(compare_times("13:55", "13:30"))
    print(compare_times("13:18", "13:30"))
    print(compare_times("13:30", "13:30"))
    print(compare_times("abc", "13:30"))
