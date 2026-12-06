"""Agent Byte: 6 case tools + 3 memory tools.
Short-term memory = history list. Long-term memory = case_notebook.json (memory.py)."""
import json
import os
import re
import time

import openai
from dotenv import load_dotenv
from openai import OpenAI

import memory
import tools

load_dotenv()
# Provider badalna ho to sirf .env badlo: BASE_URL aur API_KEY (default OpenRouter)
client = OpenAI(
    base_url=os.getenv("BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("API_KEY") or os.getenv("OPENROUTER_API_KEY"),
    timeout=float(os.getenv("TIMEOUT", "90")),  # atka hua call 90s ke baad error de, phir retry ho
)
MODEL = os.getenv("MODEL", "openai/gpt-4o-mini")
LOG_FILE = os.getenv("LOG_FILE", "logs/level1.log")
REASONING_EFFORT = os.getenv("REASONING_EFFORT", "")  # optional: low / medium / high (Gemini 3 ko tez karta hai)
TEMPERATURE = float(os.getenv("TEMPERATURE", "0"))  # Gemini 3 ke saath masla ho to .env mein TEMPERATURE=1
MAX_STEPS = 40            # ek sawal par model ke zyada se zyada turns (infinite loop se bachao)
NOTEBOOK_ENABLED = True   # Level 2 aur opportunity tests ise False karte hain
NOTEBOOK_CONTEXT = ""     # startup par notebook ke active notes yahan aate hain

BASE_PROMPT = (
    "You are Agent Byte, a detective robot investigating a theft. "
    "For any fact about the case (clues, alibis, travel times, coded notes) you MUST "
    "use your tools and never guess or invent facts. "
    "For general knowledge questions that have nothing to do with the case file, "
    "answer directly without calling any tool. "
    "To decide whether a suspect could have done it, follow these steps exactly: "
    "(1) find the theft time window with search_clue (try keywords like time, window, camera) "
    "and note its START and END (one or two searches are enough; stop searching once you have the window); "
    "(2) call check_alibi for the suspect to get their place and confirmed_until; "
    "(3) call travel_time with that exact place; "
    "(4) call add_minutes with time = the suspect's confirmed_until and minutes = the travel minutes "
    "(do NOT add to the window times); this gives the earliest arrival at the scene; "
    "(5) call compare_times with time_a = the earliest arrival and time_b = the END of the window, "
    "and trust its answer: if the relation is AFTER, the suspect is ruled out; if it is BEFORE or SAME, "
    "the suspect COULD have done it and is NOT ruled out. "
    "Use only numbers returned by tools. Never ask the user for the theft time or the scene; look them up. "
    "To save requests, when several tool calls do not depend on each other, make them in the SAME turn "
    "(for example check_alibi for every suspect at once, then travel_time for all their places at once). "
    "When the user says he, she or they, use the earlier conversation to know who is meant. "
    "Never calculate or compare clock times yourself; use add_minutes and compare_times. Show your working."
)

NOTEBOOK_PROMPT = (
    "You also keep a case notebook that survives restarts. Each note has a kind: clue (a verified "
    "piece of evidence), suspect_status (a suspect ruled out or still possible, with the reason) or "
    "hypothesis (an unconfirmed idea). Your habits: "
    "(1) The active notes loaded at startup are listed below; use recall_notes for the current state "
    "or to filter notes. "
    "(2) Before calling a case tool, check the notebook: if the fact is already known there, do NOT "
    "look it up again. "
    "(3) After every important finding, call save_note with its source and a confidence from 0 to 1. "
    "Facts from cameras, logs and physical records get 0.9 or more; the theft time window is a clue worth saving. "
    "Write suspect_status notes as '<Name> ruled out: <reason>' or '<Name> still possible: <reason>'. "
    "Circumstantial evidence, hints, rumours and tips are saved as kind hypothesis with confidence 0.4 or less, "
    "never as facts, and the note text must name the suspect it points to, if any. "
    "(4) Never delete. If new evidence contradicts an active note, call retract_note with its id and "
    "a clear reason, then save the corrected finding. "
    "When asked where the investigation stands, answer from the notebook."
)

REPORT_PROMPT = (
    "When asked to name the culprit and show your evidence, run a full investigation with tools, then write a FINAL REPORT. "
    "Investigation, in as few turns as possible: "
    "(a) first turn: call list_suspects and search_clue with keyword all together, and read the theft window END from the clues; "
    "(b) second turn, all together: check_opportunity for EVERY suspect (pass the window END), search_clue with each "
    "suspect's name (to find clue ids), and decode_message for any coded note (take the shift from the clue); "
    "treat traces and hints as hypotheses, never as facts; "
    "(c) third turn: call save_notes ONCE with all the notes: the theft window as a clue, one suspect_status note per suspect "
    "('<name> ruled out: ...' or '<name> still possible: ...'), and 'VERDICT: <name> took it, confidence <n>%'; "
    "retract any hypothesis the evidence contradicts, with a reason; "
    "(d) then write the report. Never repeat a tool call you already made. "
    "Final report format: a markdown table with the columns Suspect | Last confirmed place and time | Travel (min) | "
    "Earliest arrival | Could do it? (yes/no) | Evidence (clue ids), one row for every suspect; then a line starting "
    "'Verdict:' with exactly one culprit and a confidence percentage; then 'Trail:' with the clues in the order that "
    "led to the verdict; then 'Doubts:' with what could change the verdict. If exactly one suspect could do it, that is the "
    "culprit; support it with the other clues and explain how each red herring was ruled out. "
    "A late clue that arrives after the verdict: save it as kind hypothesis with confidence 0.2 or lower and the word "
    "UNVERIFIED at the start of the text. Weigh each source by this trust policy: sensor logs, cameras and physical records "
    "outrank eyewitnesses, who outrank anonymous tips. Compare the tip with the evidence on file, say whether the verdict "
    "stays or changes and why; a low-reliability tip never overrides high-reliability evidence."
)

MEMORY_TOOLS = {"save_note", "save_notes", "recall_notes", "retract_note"}

# Tool ka naam -> asli Python function
TOOL_FUNCS = {
    "search_clue": tools.search_clue,
    "list_suspects": tools.list_suspects,
    "check_opportunity": tools.check_opportunity,
    "decode_message": tools.decode_message,
    "check_alibi": tools.check_alibi,
    "travel_time": tools.travel_time,
    "add_minutes": tools.add_minutes,
    "compare_times": tools.compare_times,
    "save_note": memory.save_note,
    "save_notes": memory.save_notes,
    "recall_notes": memory.recall_notes,
    "retract_note": memory.retract_note,
}


def _schema(name, props, required):
    # Description function ke docstring se aati hai, taake ek hi jagah likhna pade
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": " ".join(TOOL_FUNCS[name].__doc__.split()),
            "parameters": {"type": "object", "properties": props, "required": required},
        },
    }


TOOL_SCHEMAS = [
    _schema("search_clue", {"keyword": {"type": "string", "description": "One keyword, e.g. footprints, cctv, note"}}, ["keyword"]),
    _schema("list_suspects", {}, []),
    _schema("check_opportunity", {
        "suspect": {"type": "string", "description": "Full suspect name"},
        "window_end": {"type": "string", "description": "END of the theft window as HH:MM, read from the clues"},
    }, ["suspect", "window_end"]),
    _schema("decode_message", {
        "text": {"type": "string", "description": "The coded text to decode"},
        "shift": {"type": "integer", "description": "Caesar shift, e.g. 3"},
    }, ["text", "shift"]),
    _schema("check_alibi", {"suspect": {"type": "string", "description": "Full suspect name"}}, ["suspect"]),
    _schema("travel_time", {"place": {"type": "string", "description": "A suspect's alibi place, e.g. Library"}}, ["place"]),
    _schema("add_minutes", {
        "time": {"type": "string", "description": "24-hour time HH:MM, e.g. 13:45"},
        "minutes": {"type": "integer", "description": "Minutes to add"},
    }, ["time", "minutes"]),
    _schema("compare_times", {
        "time_a": {"type": "string", "description": "First time HH:MM, e.g. the earliest arrival"},
        "time_b": {"type": "string", "description": "Second time HH:MM, e.g. the end of the theft window"},
    }, ["time_a", "time_b"]),
    _schema("save_note", {
        "kind": {"type": "string", "enum": list(memory.KINDS), "description": "clue, suspect_status or hypothesis"},
        "text": {"type": "string", "description": "The finding, in one clear sentence"},
        "source": {"type": "string", "description": "Where it came from, e.g. Steam-room camera"},
        "confidence": {"type": "number", "description": "0 to 1"},
    }, ["kind", "text", "source", "confidence"]),
    _schema("save_notes", {
        "notes": {"type": "array", "description": "All the notes to save at once", "items": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": list(memory.KINDS)},
                "text": {"type": "string", "description": "The finding, in one clear sentence"},
                "source": {"type": "string", "description": "Where it came from"},
                "confidence": {"type": "number", "description": "0 to 1"},
            },
            "required": ["kind", "text", "source", "confidence"],
        }},
    }, ["notes"]),
    _schema("recall_notes", {
        "kind": {"type": "string", "description": "Filter: clue, suspect_status or hypothesis. Use an empty string for no filter"},
        "keyword": {"type": "string", "description": "Word to look for in note text or source. Use an empty string for no filter"},
        "include_retracted": {"type": "boolean", "description": "true to also show retracted notes, otherwise false"},
    }, ["kind", "keyword", "include_retracted"]),
    _schema("retract_note", {
        "note_id": {"type": "integer", "description": "Id of the note to retract"},
        "reason": {"type": "string", "description": "Why the note is no longer valid"},
    }, ["note_id", "reason"]),
]

TOOL_LOG: list = []  # (name, args, result), testing ke liye


def load_notebook_context() -> None:
    """Startup par: notebook ke ACTIVE notes context mein load karo."""
    global NOTEBOOK_CONTEXT
    NOTEBOOK_CONTEXT = memory.active_notes_text()


def build_system_prompt() -> str:
    if not NOTEBOOK_ENABLED:
        return BASE_PROMPT
    return (BASE_PROMPT + " " + NOTEBOOK_PROMPT + " " + REPORT_PROMPT
            + "\n\nCASE NOTEBOOK (active notes loaded at startup):\n" + NOTEBOOK_CONTEXT)


def _active_schemas() -> list:
    if NOTEBOOK_ENABLED:
        return TOOL_SCHEMAS
    return [s for s in TOOL_SCHEMAS if s["function"]["name"] not in MEMORY_TOOLS]


def log(text: str) -> None:
    print(text)
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")


RETRIES = 6


def _retry_seconds(text: str):
    """Error message mein 'try again in 7m12.4s' jaisa hint ho to seconds mein wapas karo, warna None."""
    m = re.search(r"(?:try again|retry) in (\S+)", text)
    if not m:
        return None
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|h|m|s)", m.group(1))
    if not parts:
        return None
    unit = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
    return sum(float(v) * unit[u] for v, u in parts)


def _chat(messages: list):
    """OpenRouter call. Free models par rate limit (429) aam hai, to ruk ke dobara koshish karte hain."""
    bad_calls = 0
    for attempt in range(1, RETRIES + 1):
        try:
            extra = {"reasoning_effort": REASONING_EFFORT} if REASONING_EFFORT else {}
            return client.chat.completions.create(
                model=MODEL, messages=messages, tools=_active_schemas(), temperature=TEMPERATURE, **extra
            )
        except openai.BadRequestError as e:
            # Provider ne model ki tool call reject ki (jaise null parameter): ek hint dekar dobara poochho
            if ("tool_use_failed" in str(e) or "validation failed" in str(e)) and bad_calls < 2:
                bad_calls += 1
                log(f"  [retry] tool call rejected by provider, asking the model to fix it ({bad_calls}/2)")
                messages.append({"role": "user", "content": "Your last tool call was rejected because a parameter had "
                                 "the wrong type. Call the tool again. Never pass null: use an empty string for "
                                 "text parameters you do not need and false for booleans."})
                continue
            raise
        except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError) as e:
            hint = _retry_seconds(str(e))
            low = str(e).lower().replace("-", "").replace("_", "").replace(" ", "")
            if (hint is not None and hint > 900) or (hint is None and "perday" in low):
                # lambi roz ki hadd: intezaar bekaar hai
                raise RuntimeError("Daily limit reached (the provider asks for a very long wait). Switch provider "
                                   "or model in .env, or wait for the reset.") from e
            if attempt == RETRIES:
                raise
            wait = (hint + 2) if hint is not None else 15 * attempt
            log(f"  [retry] {type(e).__name__}, waiting {wait:.0f}s (attempt {attempt}/{RETRIES})")
            log(f"          detail: {str(e)[:300]}")
            time.sleep(wait)


def _assistant_dict(msg) -> dict:
    """Model ka jawab history ke liye saaf dict mein (sirf zaroori fields, thought signatures sameet)."""
    d = {"role": "assistant", "content": msg.content}
    if msg.tool_calls:
        calls = []
        for c in msg.tool_calls:
            if hasattr(c, "model_dump"):
                raw = c.model_dump(exclude_none=True)
            else:
                raw = {"id": c.id, "type": "function",
                       "function": {"name": c.function.name, "arguments": c.function.arguments}}
            calls.append({k: raw[k] for k in ("id", "type", "function", "extra_content") if k in raw})
        d["tool_calls"] = calls
    return d


def run_tool(name: str, args: dict) -> dict:
    func = TOOL_FUNCS.get(name)
    if func is None or (name in MEMORY_TOOLS and not NOTEBOOK_ENABLED):
        return {"error": f"No such tool '{name}'. Valid tools: {[s['function']['name'] for s in _active_schemas()]}"}
    try:
        return func(**args)
    except Exception as e:  # tool crash agent ko nahi girana chahiye
        return {"error": f"Tool failed: {e}"}


def ask(question: str, history: list | None = None, n: int = 10) -> str:
    """history=None  -> goldfish: sirf naya sawal jata hai.
    history=[...]  -> short-term memory: pichle n messages (user/assistant) saath jate hain.
    History mein sirf user aur assistant ka final text rakhte hain, tool messages nahi,
    taake last-N kaatne par tool-call ke jode na tootein."""
    log(f"\nYOU: {question}")
    past = history[-n:] if history is not None else []
    messages = [{"role": "system", "content": build_system_prompt()}] + past + [
        {"role": "user", "content": question}
    ]
    already = {}  # is sawal mein ho chuki case-tool calls, taake model wahi call baar baar na kare
    for _ in range(MAX_STEPS):
        resp = _chat(messages)
        msg = resp.choices[0].message
        messages.append(_assistant_dict(msg))
        if not msg.tool_calls:
            log(f"AGENT BYTE: {msg.content}")
            if history is not None:
                history.append({"role": "user", "content": question})
                history.append({"role": "assistant", "content": msg.content})
            return msg.content
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            key = (call.function.name, json.dumps(args, sort_keys=True))
            if call.function.name not in MEMORY_TOOLS and key in already:
                result = {"duplicate_call": True, "message": "You already made this exact call. Reuse the earlier "
                          "result and move on to the next step.", "earlier_result": already[key]}
            else:
                result = run_tool(call.function.name, args)
                if call.function.name not in MEMORY_TOOLS:
                    already[key] = result
            TOOL_LOG.append((call.function.name, args, result))
            log(f"  [tool] {call.function.name}({args}) -> {result}")
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result),
            })
    stop = "Agent stopped: too many tool steps without a final answer."
    log(f"AGENT BYTE: {stop}")
    return stop


def tip_message() -> str:
    """Late clue (--tip): data case_file.json ke late_clues se aata hai."""
    late = tools.get_late_clues()
    if not late:
        return "No late clue exists in the case file."
    c = late[0]
    return (f"A late clue has just arrived. Clue {c['id']}: {c['text']} (source: {c['source']}, "
            f"reliability: {c['reliability']}). Save it in the notebook as low-confidence and unverified, compare it "
            "with the evidence already on file, weigh the reliability of each source, and tell me whether your verdict "
            "stays or changes, and why.")


if __name__ == "__main__":
    # py agent.py --tip      -> late clue ko agent ke saamne rakho (notebook se verdict yaad aata hai)
    # py agent.py            -> short-term memory ON + notebook ON
    # py agent.py --goldfish -> history OFF (notebook phir bhi ON)
    import sys

    history = None if "--goldfish" in sys.argv else []
    load_notebook_context()
    if "--tip" in sys.argv:
        ask(tip_message(), [])
        sys.exit(0)
    print(f"Agent Byte ready (model: {MODEL}, history: {'OFF' if history is None else 'ON'}). Type quit to exit.")
    print("Notebook at startup:\n" + NOTEBOOK_CONTEXT)
    while True:
        q = input("\nAsk Agent Byte: ").strip()
        if q.lower() in ("quit", "exit", ""):
            break
        ask(q, history)
