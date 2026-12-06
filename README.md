# AgentQuest: Agent Byte

Student: Muhammad Ashhad | Roll no: 68669 | Course: Agentic AI | Case: The Vanished Samosa Tray

Agent Byte is a detective agent. An LLM chooses tools through function calling, and my Python code runs them against `case_file.json`. Short-term memory is a message history; long-term memory is `case_notebook.json`.

## How to run

```
py -m pip install -r requirements.txt
```

Create a `.env` file (it is listed in `.gitignore`, never submitted):

```
BASE_URL=<OpenAI-compatible endpoint>
API_KEY=<your key>
MODEL=<model name>
```

| Level | Command |
|---|---|
| Interactive agent | `py agent.py` |
| 1 Tools | `py tools.py` (tools alone), then ask the two checkpoint questions in `py agent.py` |
| 2 Goldfish | `py goldfish_test.py` |
| 2/4 Opportunity check | `py opportunity_test.py` |
| 3 Notebook | `py level3_demo.py run1`, then (new process) `py level3_demo.py run2` |
| 4 Final report | `py level4_demo.py final`, then `py level4_demo.py tip` |
| Bonus board | `py evidence_board.py` |

Case B (no code changes): `set CASE_FILE=case_b.json` (Windows cmd), then run any script above, e.g. `py level4_demo.py final` and `py level4_demo.py tip`. Unset it with `set CASE_FILE=` to return to Case A.

## Files

`tools.py` (tools), `memory.py` (notebook tools), `agent.py` (loop, prompt, retries), the test and demo scripts above, `case_file.json`, `case_b.json`, `logs/` (evidence), `case_notebook_before.json` and `case_notebook_after.json` (red-herring retraction), `Agent_Design_Card.pdf`.

## LLM, IDE and AI assistance

The levels were run on different models because free quotas ran out, and I kept that visible in the logs:

| Work | Provider / model |
|---|---|
| Level 1, Level 2 | OpenRouter, openai/gpt-4o-mini |
| Level 3 run 1 | Google Gemini, gemini-3.6-flash |
| Level 3 run 2 | Groq, openai/gpt-oss-120b |
| Level 4 final report and tip (Case A), Case B | OpenRouter, baidu/ernie-5.5-flash-preview:free |

IDE: VS Code. I used Claude (claude.ai chat) to help write and debug the code and tests. I ran every script myself and I can explain each tool and the loop line by line.

## Tools

The four required tools (`search_clue`, `decode_message`, `check_alibi`, `travel_time`) read `case_file.json` and return a helpful message with the valid names or places on bad input. I added `list_suspects`, `add_minutes`, `compare_times` and `check_opportunity`, plus the memory tools `save_note`, `save_notes`, `recall_notes` and `retract_note`.

Why the descriptions look the way they do: the docstring is all the model sees when choosing a tool, so each one says when to use it and what each argument means. `search_clue` also accepts the keyword `all` so the agent does not need suspect names in its prompt.

Early logs showed the model getting clock arithmetic and comparisons wrong: with gpt-4o-mini only 2 of 10 verdicts were correct. After `add_minutes` and `compare_times` moved that work into code, the same test gave 10 of 10. `check_opportunity` later bundled the steps into one call because the agent was running out of turns.

## Short-term memory

Strategy: keep the last N messages and send them with every call. I use N = 10. In my sweep the smallest N that passed the three goldfish questions was 2, but it passed only because the previous answer still named Prof. Pixel; with five suspects checked it would forget the early ones. Trade-off: a bigger N costs more tokens and time and can distract the model with old turns, a smaller N is cheaper but forgets.

## Long-term memory

Each note has id, kind (clue, suspect_status, hypothesis), text, source, confidence, status, retract_reason and timestamp. Active notes load at startup, the agent calls `recall_notes` before looking something up again, and nothing is ever deleted: `retract_note` marks a note retracted with a reason. The muddy-footprints clue is saved as a hypothesis (confidence 0.3 to 0.4) naming Gardener Gradient, and it was retracted once the sprinkler log and travel time ruled him or her out. If `case_notebook.json` is deleted, the agent starts with an empty notebook and `case_file.json` is untouched.

## Trust policy

1. Sensor logs, cameras and physical evidence (sprinkler log, CCTV, card gate, photos).
2. Eyewitness accounts.
3. Anonymous tips.

A tip is saved as UNVERIFIED with confidence under 0.2. A lower-reliability source never overrides higher-reliability evidence unless it is verified. In my run the anonymous tip (Gardener seen at 13:15) was weighed against the sprinkler log, and the verdict stayed on Librarian Loss.

## Results

Final report: Librarian Loss, earliest arrival 13:18 (left the library at 13:10, 8 minutes' walk), the only suspect who could reach the cafeteria before 13:30. Others: Prof. Pixel 13:55, Chef Tensor 13:37, Gardener Gradient 13:33, Janitor Epoch 13:34.

Known weaknesses I saw in the output: the report says the muddy soil "was likely tracked in earlier", which the case file does not support; and in the tip answer the agent says the Gardener sighting is "irrelevant even in principle", which is weak, because a true 13:15 sighting would contradict the sprinkler alibi rather than leave it untouched. It did rank the sources correctly, so the verdict is right, but these are unsupported claims, so a critic pass is my planned improvement.

## Case B result

I wrote my own `case_b.json` (Missing Projector Remote, new suspects, places, times, cipher shift 7) and ran the agent without touching the code. The agent found the window 10:15 to 10:45 from clue C1, decoded the note ("THE REMOTE IS IN THE FILE ROOM"), and named Clerk Cache (earliest arrival 10:28; everyone else arrives later, Intern Thread only one minute late at 10:46). The anonymous tip about the Intern was saved at confidence 0.2 as UNVERIFIED and the verdict stayed, because the canteen till camera holds the Intern until 10:41. One weakness: the agent saved the medium-reliability chalk footprints as a clue at 0.9 and called them "consistent with" the admin side; they should have been a low-confidence hypothesis, as in Level 3.

## Hallucination and Case B

Where it can hallucinate: arithmetic, comparisons, invented names, and claims that go beyond the evidence. Stops: those jobs are done by tools, tools reject invalid names, repeated identical calls are answered from a cache, and my test scripts check verdicts and suspect notes against the case file.

What must stay unchanged for Case B: all code. Suspects, times, places, travel minutes and the theft window come from the JSON file (the window from clue C1).

## Bonus

1. A gadget of my own: `add_minutes` (and `compare_times`), fixing the clock-arithmetic weakness described above.
2. Evidence board: `evidence_board.py` draws a timeline of the five suspects against the 13:00 to 13:30 window. Images in the zip: `evidence_board_caseA.png` and `evidence_board_caseB.png`.

## What I learned

The biggest surprise was how confidently a small model gets simple things wrong. With gpt-4o-mini, the agent wrote "YES, but she arrives after the window" in the same answer, and only 2 of my 10 verdict tests passed. Once the clock maths and the comparison moved into tools, the same test passed 10 of 10, so now I trust the model to decide what to look up and the code to do the arithmetic.

I also learned to test against the case file instead of reading the answer and thinking "that sounds right". The checks that compared every suspect note with the ground truth caught mistakes that a fluent report would have hidden.

Free quotas ended up shaping the whole project: I ran out of requests on OpenRouter, Gemini and Groq on different days, so I kept every run in the logs and say in this README which model produced what.
