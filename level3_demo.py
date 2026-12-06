"""Level 3 demo: restart test + red herring. Do alag runs (do alag Python processes = asli restart).

  py level3_demo.py run1   -> naya notebook; hypothesis, theft window, 3 suspects ruled out; case_notebook_before.json
  py level3_demo.py run2   -> naya process: 'Where did we leave off?', phir Gardener check + retraction;
                              case_notebook_after.json
Logs: logs/level3_run1.log, logs/level3_run2.log
Har run ke end mein notes ko ground truth se check kiya jata hai (sirf test ke liye)."""
import json
import os
import re
import shutil
import sys

import agent
import memory

CASE_TOOLS = {"search_clue", "decode_message", "check_alibi", "travel_time", "add_minutes", "compare_times"}
CASE = json.load(open(os.getenv("CASE_FILE", "case_file.json"), encoding="utf-8"))


def to_min(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def could_have_done_it(name: str) -> bool:
    c1 = next(c for c in CASE["clues"] if c["id"] == "C1")
    end = to_min(re.findall(r"\d{1,2}:\d{2}", c1["text"])[-1])
    al = CASE["alibis"][name]
    return to_min(al["confirmed_until"]) + CASE["travel_minutes_to_scene"][al["place"]] <= end


def start_log(path: str) -> None:
    agent.LOG_FILE = path
    os.makedirs("logs", exist_ok=True)
    open(path, "w").close()


def read_notes() -> list:
    return json.load(open(memory.NOTEBOOK_FILE, encoding="utf-8"))


def summary() -> None:
    notes = read_notes()
    active = [n for n in notes if n["status"] == "active"]
    retracted = [n for n in notes if n["status"] == "retracted"]
    print(f"\n=== NOTEBOOK: {len(notes)} notes, {len(active)} active, {len(retracted)} retracted ===")
    for n in active:
        print(f"  active    #{n['id']} [{n['kind']}] ({n['confidence']}) {n['text']}")
    for n in retracted:
        print(f"  retracted #{n['id']} [{n['kind']}] {n['text']}\n            reason: {n['retract_reason']}")
    print("\n=== CHECK AGAINST THE CASE FILE (suspect_status notes) ===")
    status = [n for n in active if n["kind"] == "suspect_status"]
    for name in CASE["suspects"]:
        mine = [n for n in status if name.lower() in n["text"].lower()]
        if not mine:
            print(f"  {name}: no active note yet")
            continue
        says_out = "ruled out" in mine[-1]["text"].lower()
        right = says_out == (not could_have_done_it(name))
        print(f"  {name}: note says {'RULED OUT' if says_out else 'POSSIBLE'} -> {'OK' if right else 'WRONG'}")


def run1() -> None:
    if os.path.exists(memory.NOTEBOOK_FILE):  # purana notebook backup, delete nahi
        os.replace(memory.NOTEBOOK_FILE, "case_notebook.previous.json")
    start_log("logs/level3_run1.log")
    agent.load_notebook_context()
    history = []
    agent.ask("Look at the evidence about footprints or soil at the scene. What does it suggest, and about "
              "which suspect? It is not confirmed, so record it appropriately in the notebook.", history)
    agent.ask("Find the time window of the theft and save it in the notebook as a clue.", history)
    for name in ("Prof. Pixel", "Chef Tensor", "Janitor Epoch"):
        agent.ask(f"Could {name} have taken the tray? Work it out with your tools and save your finding "
                  "in the notebook.", history)
    shutil.copy(memory.NOTEBOOK_FILE, "case_notebook_before.json")
    summary()
    ruled = [n for n in read_notes()
             if n["kind"] == "suspect_status" and n["status"] == "active" and "ruled out" in n["text"].lower()]
    print(f"\nRuled-out suspect notes: {len(ruled)} (need at least 3 for the restart test)")
    print("Saved case_notebook_before.json. Ab python process band ho gaya = restart. Ab run2 chalao.")


def run2() -> None:
    start_log("logs/level3_run2.log")
    agent.load_notebook_context()  # fresh process: sirf notebook file se yaad aata hai
    history = []
    start = len(agent.TOOL_LOG)
    agent.ask("Where did we leave off?", history)
    repeated = [name for name, _, _ in agent.TOOL_LOG[start:] if name in CASE_TOOLS]
    print("\nRESTART TEST:", "PASS (no repeated case lookups)" if not repeated else f"FAIL, repeated lookups: {repeated}")
    agent.ask("Could Gardener Gradient have taken the tray? Work it out with your tools and save your "
              "finding in the notebook.", history)
    agent.ask("Does anything you just found contradict an active note in the notebook? If so, retract "
              "that note with a clear reason (never delete) and save the corrected finding.", history)
    shutil.copy(memory.NOTEBOOK_FILE, "case_notebook_after.json")
    summary()
    print("\nSaved case_notebook_after.json")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("run1", "run2"):
        print("Use: py level3_demo.py run1   (phir)   py level3_demo.py run2")
    else:
        run1() if sys.argv[1] == "run1" else run2()
