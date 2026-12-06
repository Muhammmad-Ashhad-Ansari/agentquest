"""Level 4: Grand Accusation. Do alag runs (do alag processes):

  py level4_demo.py final  -> naya notebook (purana case_notebook.backup_<time>.json mein backup). Agent ko sirf wahi ek line
                              milti hai. Logs: logs/level4_final.log, logs/final_report.md, case_notebook_level4.json
  py level4_demo.py tip    -> naya process: late clue (case file ke late_clues se). Logs: logs/level4_tip.log,
                              logs/tip_decision.md, case_notebook_after_tip.json
Har run ke end mein jawab ko ground truth se check kiya jata hai (sirf test ke liye)."""
import os
import shutil
import sys
import time

import agent
import memory
from level3_demo import CASE, could_have_done_it, start_log, summary

FINAL_PROMPT = "Agent Byte, who took the samosa tray? Show your evidence."


def expected_culprits() -> list:
    return [n for n in CASE["suspects"] if could_have_done_it(n)]


def final() -> None:
    if os.path.exists(memory.NOTEBOOK_FILE):  # purana notebook backup (timestamp ke saath, kuch overwrite nahi hota)
        os.replace(memory.NOTEBOOK_FILE, f"case_notebook.backup_{time.strftime('%Y%m%d_%H%M%S')}.json")
    start_log("logs/level4_final.log")
    agent.load_notebook_context()
    report = agent.ask(FINAL_PROMPT, [])
    open("logs/final_report.md", "w", encoding="utf-8").write(report)
    shutil.copy(memory.NOTEBOOK_FILE, "case_notebook_level4.json")
    summary()
    exp = expected_culprits()
    print("\n=== CHECK ===")
    print(f"Expected culprit(s) from the case file: {exp}")
    if len(exp) == 1:
        verdict = [ln for ln in report.splitlines() if ln.strip().lower().startswith(("verdict", "**verdict"))]
        print("Verdict line:", verdict[0] if verdict else "(not found)")
        print("Report names the right culprit in the verdict:", bool(verdict) and exp[0].lower() in verdict[0].lower())
    print("Saved logs/final_report.md and case_notebook_level4.json. Ab tip chalao.")


def tip() -> None:
    start_log("logs/level4_tip.log")
    agent.load_notebook_context()
    decision = agent.ask(agent.tip_message(), [])
    open("logs/tip_decision.md", "w", encoding="utf-8").write(decision)
    shutil.copy(memory.NOTEBOOK_FILE, "case_notebook_after_tip.json")
    summary()
    exp = expected_culprits()
    print(f"\n=== CHECK ===\nExpected culprit: {exp}. Agent ka jawab dekho: verdict barqarar rehna chahiye.")
    print("Saved logs/tip_decision.md and case_notebook_after_tip.json")


if __name__ == "__main__":
    commands = {"final": final, "tip": tip}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print("Use: py level4_demo.py final   (phir)   py level4_demo.py tip")
    else:
        commands[sys.argv[1]]()
