"""Opportunity test: kya agent har suspect ke liye sahi YES/NO deta hai, aur add_minutes ko sahi inputs deta hai?
Chalao: py opportunity_test.py
Sahi jawab (ground truth) yahan Python se nikalta hai: earliest arrival = confirmed_until + travel,
YES agar wo theft window ke end se pehle ya barabar ho. Ye sirf test ke liye hai, agent ke code mein nahi."""
import json
import os
import re

import agent

agent.NOTEBOOK_ENABLED = False  # ye test notebook ke bina chalta hai

RUNS = int(os.getenv("RUNS", "2"))  # quota bachani ho to: set RUNS=1
CASE = json.load(open(os.getenv("CASE_FILE", "case_file.json"), encoding="utf-8"))


def to_min(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def window_end() -> int:
    # Window ka end C1 clue ke text ka aakhri HH:MM hai (sirf test ke liye)
    c1 = next(c for c in CASE["clues"] if c["id"] == "C1")
    return to_min(re.findall(r"\d{1,2}:\d{2}", c1["text"])[-1])


def truth(name: str) -> tuple[bool, str, int]:
    al = CASE["alibis"][name]
    travel = CASE["travel_minutes_to_scene"][al["place"]]
    arrival = to_min(al["confirmed_until"]) + travel
    return arrival <= window_end(), al["confirmed_until"], travel


if __name__ == "__main__":
    agent.LOG_FILE = "logs/opportunity_test.log"
    os.makedirs("logs", exist_ok=True)
    open(agent.LOG_FILE, "w").close()
    total = ok_verdict = ok_inputs = 0
    for name in CASE["suspects"]:
        could, until, travel = truth(name)
        for _ in range(RUNS):
            start = len(agent.TOOL_LOG)
            reply = agent.ask(f"Could {name} have taken the tray? Use your tools to work it out, then finish with a last line that says exactly VERDICT: YES or VERDICT: NO.")
            calls = agent.TOOL_LOG[start:]
            found = re.findall(r"VERDICT:\s*(YES|NO)", reply.upper())
            verdict = bool(found) and (found[-1] == "YES") == could
            inputs = any(n == "add_minutes" and a.get("time") == until and a.get("minutes") == travel
                         for n, a, _ in calls)
            total += 1
            ok_verdict += verdict
            ok_inputs += inputs
            agent.log(f"  -> expected {'YES' if could else 'NO'} | verdict ok: {verdict} | add_minutes inputs ok: {inputs}")
    print(f"\n=== SUMMARY ===\nVerdict correct: {ok_verdict}/{total}\nadd_minutes got the right inputs: {ok_inputs}/{total}")
