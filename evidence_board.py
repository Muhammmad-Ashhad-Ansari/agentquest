"""Bonus: Evidence board. Har suspect ka alibi, safar aur earliest arrival, theft window ke saath ek timeline chart.
Case file se data aata hai (kuch hard-coded nahi), to Case B par bhi chalta hai.
Chalao: py evidence_board.py   (ya Case B ke liye: set CASE_FILE=case_b.json phir py evidence_board.py)
Output: evidence_board.png"""
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import tools


def to_min(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def fmt(minutes: float) -> str:
    return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"


def main() -> None:
    case = tools._load()
    # Theft window: clue C1 ke text ke pehle aur aakhri HH:MM
    c1 = next(c for c in case["clues"] if c["id"] == "C1")
    times = re.findall(r"\d{1,2}:\d{2}", c1["text"])
    w_start, w_end = to_min(times[0]), to_min(times[-1])

    rows = []
    for name in case["suspects"]:
        r = tools.check_opportunity(name, fmt(w_end))
        rows.append((name, r))

    lo = min(min(to_min(r["confirmed_from"]) for _, r in rows), w_start) - 10
    hi = max(max(to_min(r["earliest_arrival"]) for _, r in rows), w_end) + 10

    fig, ax = plt.subplots(figsize=(11, 0.9 * len(rows) + 2.2))
    ax.axvspan(w_start, w_end, color="#f4c542", alpha=0.35, label=f"Theft window {fmt(w_start)} to {fmt(w_end)}")
    for i, (name, r) in enumerate(rows):
        y = len(rows) - 1 - i
        f, u, a = to_min(r["confirmed_from"]), to_min(r["confirmed_until"]), to_min(r["earliest_arrival"])
        ax.barh(y, u - f, left=f, height=0.45, color="#4c78a8", label="Confirmed alibi" if i == 0 else None)
        ax.barh(y, a - u, left=u, height=0.45, color="#f58518", hatch="//", edgecolor="white",
                label="Walking to the scene" if i == 0 else None)
        color = "#d62728" if r["could_do_it"] else "#2ca02c"
        ax.plot(a, y, marker="v", markersize=12, color=color)
        note = "COULD DO IT" if r["could_do_it"] else "ruled out"
        ax.text(max(a, u) + 3, y + 0.32, f"{fmt(a)} {note}", color=color, fontsize=9, fontweight="bold")
        ax.text(f, y - 0.42, f"{r['place']} ({r['alibi_source']})", fontsize=7.5, color="#333333")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([n for n, _ in reversed(rows)])
    ax.set_xlim(lo, hi)
    ticks = list(range(int(lo) // 10 * 10, int(hi) + 10, 10))
    ax.set_xticks(ticks)
    ax.set_xticklabels([fmt(t) for t in ticks], rotation=45, fontsize=8)
    ax.set_title(f"Evidence board: {case.get('case_title', 'case')}")
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.2), ncol=3, fontsize=8, frameon=False)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig("evidence_board.png", dpi=150)
    print("Saved evidence_board.png")


if __name__ == "__main__":
    main()
