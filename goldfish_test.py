"""Level 2: Goldfish Test. Chalao: py goldfish_test.py
Pehle bina memory (before), phir memory (after, N=10), phir har N (2, 4, 6) 3 baar,
kyunke LLM ka jawab har run mein thoda badal sakta hai.
Logs: logs/level2_before.log, level2_after.log, level2_N2_run1.log ... Aakhir mein summary table."""
import os

import agent

agent.NOTEBOOK_ENABLED = False  # ye test notebook ke bina chalta hai

QUESTIONS = [
    "Check Prof. Pixel's alibi.",
    "So, is he still a suspect?",
    "Who have we ruled out so far?",
]
RUNS = 3


def run(label: str, memory: bool, n: int = 10) -> tuple[list[str], bool]:
    agent.LOG_FILE = f"logs/level2_{label}.log"
    os.makedirs("logs", exist_ok=True)
    open(agent.LOG_FILE, "w").close()  # purana log saaf
    agent.log(f"=== {label} | memory={memory} | N={n if memory else '-'} ===")
    history = [] if memory else None
    replies, lost = [], False
    for i, q in enumerate(QUESTIONS):
        start = len(agent.TOOL_LOG)
        replies.append(agent.ask(q, history, n))
        # Follow-up par agar tool ko galat suspect naam mila (jaise 'he'), to wo bhool gaya tha
        if i > 0 and any("valid_suspects" in str(r) for _, _, r in agent.TOOL_LOG[start:]):
            lost = True
    return replies, lost


def passed(result: tuple[list[str], bool]) -> bool:
    # Pass = Q2 aur Q3 dono mein Pixel ka zikr AUR follow-up par kisi tool ko galat naam ('he') na gaya
    replies, lost = result
    return "pixel" in replies[1].lower() and "pixel" in replies[2].lower() and not lost


if __name__ == "__main__":
    summary = {}
    summary["no memory"] = [passed(run("before", memory=False))]
    summary["N=10"] = [passed(run("after", memory=True, n=10))]
    for n in (2, 4, 6):
        summary[f"N={n}"] = [passed(run(f"N{n}_run{i}", memory=True, n=n)) for i in range(1, RUNS + 1)]
    print("\n=== SUMMARY (Pixel yaad raha?) ===")
    for name, results in summary.items():
        print(f"{name}: {sum(results)}/{len(results)} runs passed")
    print("\nDone. logs/ folder dekho.")
