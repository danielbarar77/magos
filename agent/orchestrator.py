#!/usr/bin/env python3
"""Human-in-the-loop AD lateral-movement assistant (local LLM via Ollama).

Flow:
  you state a goal  ->  the model proposes ONE tool call  ->  you approve [y/N]
  ->  the tool runs against the GOAD lab  ->  the result is fed back  ->  the
  model explains it and proposes the next hop.  Nothing runs without your 'y'.

Run:  python -m agent.orchestrator        (from the project root, venv active)
"""
from __future__ import annotations

import inspect
import json
import re
import sys
from pathlib import Path

try:
    import ollama
except ImportError:
    sys.exit("The 'ollama' python package is missing. Run scripts/setup.sh first.")

from . import config, tools
from .prompts import SYSTEM_PROMPT

# ANSI colours for a readable terminal UI.
C = {"b": "\033[1m", "g": "\033[32m", "y": "\033[33m", "r": "\033[31m",
     "c": "\033[36m", "d": "\033[2m", "x": "\033[0m"}


def _p(txt: str, col: str = "x") -> None:
    print(f"{C.get(col,'')}{txt}{C['x']}")
    try:  # keep a clean (no-ANSI) transcript for --replay
        with open(config.TRANSCRIPT, "a", encoding="utf-8") as fh:
            fh.write(txt + "\n")
    except Exception:  # noqa: BLE001
        pass


def replay(path=None, cps: float = 220.0) -> None:
    """Replay a saved transcript at a readable pace -- a bulletproof fallback
    for a live demo. cps = characters/second (higher = faster)."""
    import time as _t
    src = Path(path) if path else config.TRANSCRIPT
    if not src.exists():
        _p(f"no transcript at {src} -- run a live session first.", "r")
        return
    lines = src.read_text(encoding="utf-8", errors="ignore").splitlines()
    _p(f"\n[replay of {src}  --  Ctrl-C to stop]\n", "d")
    try:
        for ln in lines:
            # colourise the same way a live run looks
            col = ("y" if ln.lstrip().startswith(("proposed action", "[y]run", "you>"))
                   else "g" if ln.startswith(("assistant>", "  -> ok")) or "COMPROMISED" in ln
                   else "r" if "FAILED" in ln or "error" in ln.lower()
                   else "x")
            print(f"{C.get(col,'')}{ln}{C['x']}")
            _t.sleep(min(1.2, max(0.03, len(ln) / cps)))
            if ln.strip().startswith(("proposed action", "assistant>")):
                _t.sleep(0.6)  # small beat before the next block
    except KeyboardInterrupt:
        _p("\n[replay stopped]", "d")


def _flush_stdin() -> None:
    """Discard any buffered/typed-ahead input so a multi-line paste can't
    auto-answer the approval prompt."""
    try:
        import sys as _sys
        import termios
        termios.tcflush(_sys.stdin, termios.TCIFLUSH)
    except Exception:  # noqa: BLE001  (not a TTY, or non-POSIX)
        pass


def _edit_args(args: dict) -> dict:
    _p("    current: " + json.dumps(args, ensure_ascii=False), "c")
    _p("    new JSON, or key=value pairs (blank keeps current):", "d")
    try:
        raw = input("    > ").strip()
    except (EOFError, KeyboardInterrupt):
        return args
    if not raw:
        return args
    try:
        if raw.startswith("{"):
            return json.loads(raw)
        new = dict(args)
        for pair in raw.split():
            if "=" in pair:
                k, v = pair.split("=", 1)
                new[k] = v
        return new
    except Exception as e:  # noqa: BLE001
        _p(f"    (couldn't parse, keeping original: {e})", "r")
        return args


def _approve(name: str, args: dict):
    """Return a decision: ('run', args) | ('skip', note) | ('guide', text)."""
    _p("\n  proposed action:", "y")
    _p(f"    {tools.preview(name, args)}", "c")
    _flush_stdin()
    try:
        ans = input(f"{C['y']}  [y]run  [n]skip  [e]dit  or type guidance: {C['x']}").strip()
    except (EOFError, KeyboardInterrupt):
        return ("skip", "")
    low = ans.lower()
    if low in ("q", "quit", "exit"):
        raise KeyboardInterrupt
    if low in ("y", "yes"):
        return ("run", args)
    if low in ("n", "no", ""):
        try:
            note = input("    note to the agent (optional, Enter to skip): ").strip()
        except (EOFError, KeyboardInterrupt):
            note = ""
        return ("skip", note)
    if low in ("e", "edit"):
        return ("run", _edit_args(args))
    return ("guide", ans)  # anything else = free-text steering


# --- keep the model's context small so it stays fast and on-plan -----------
_KEEP = ("[+]", "[-]", "Pwn3d", "$krb5", "Administrator", "admincount",
         "error", "Error", "Exception", "krbtgt", "Password", "secret",
         "->", "no path", "ok", "FAILED", "trust")


def _compact(result: dict) -> str:
    """A short form of a tool result for the model (full output still shown
    to the human). Keeps only salient lines from noisy output."""
    r = dict(result)
    out = r.get("output")
    if isinstance(out, str) and len(out) > 1000:
        lines = out.splitlines()
        kept = [l for l in lines if any(k in l for k in _KEEP)] or lines[:15]
        r["output"] = "\n".join(kept[:35])[:2000]
    return json.dumps(r, ensure_ascii=False)


def _trim(messages: list, keep: int = 24) -> list:
    """System prompt + the most recent `keep` messages."""
    if len(messages) <= keep + 1:
        return messages
    return [messages[0]] + messages[-keep:]


def _render_result(result: dict) -> None:
    """Print a tool result as readable multi-line text (not escaped JSON)."""
    ok = result.get("ok")
    col = "g" if ok else "r"
    head = "ok" if ok else "FAILED"
    if "returncode" in result:
        head += f" (rc={result['returncode']})"
    _p(f"  -> {head}", col)
    for key in ("error", "verdict", "admin_shell_command", "proof_command",
                "summary", "graph", "trusts", "path", "stats", "hashes_file",
                "note", "hint", "graph_error"):
        val = result.get(key)
        if val in (None, "", [], {}):
            continue
        if isinstance(val, (dict, list)):
            val = json.dumps(val, ensure_ascii=False, indent=2)
        for i, line in enumerate(str(val).splitlines() or [str(val)]):
            prefix = f"     {key}: " if i == 0 else "       "
            _p(prefix + line, col)
    out = result.get("output")
    if out:
        _p("     output:", "d")
        for line in str(out).splitlines():
            print("       " + line)


def _textual_calls(content: str) -> list:
    """Recover a tool call that a weaker model wrote as text/JSON instead of
    using the function-calling interface. Returns at most one call (the first
    valid one) so we never execute a model's *fabricated* extra blocks."""
    texts = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    if not texts:
        idx = content.find("{")
        while idx != -1:
            try:
                obj, end = json.JSONDecoder().raw_decode(content[idx:])
                texts.append(json.dumps(obj))
                idx = content.find("{", idx + end)
            except Exception:  # noqa: BLE001
                idx = content.find("{", idx + 1)
    for t in texts:
        try:
            obj = json.loads(t)
        except Exception:  # noqa: BLE001
            continue
        name = obj.get("name")
        if name in tools.REGISTRY:
            args = obj.get("arguments", obj.get("parameters", {}))
            if isinstance(args, dict):
                return [{"function": {"name": name, "arguments": args}}]
    return []


def _dispatch(name: str, args: dict) -> dict:
    fn = tools.REGISTRY.get(name)
    if fn is None:
        return {"ok": False, "error": f"unknown tool {name!r}"}
    # Drop args the function doesn't accept (unless it takes **kwargs), so a
    # weaker model mis-naming a parameter can't crash the call.
    sig = inspect.signature(fn)
    if not any(p.kind == p.VAR_KEYWORD for p in sig.parameters.values()):
        args = {k: v for k, v in args.items() if k in sig.parameters}
    try:
        return fn(**args)
    except tools.ScopeError as e:
        return {"ok": False, "error": str(e)}
    except TypeError as e:
        return {"ok": False, "error": f"bad arguments for {name}: {e}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def main() -> None:
    try:  # fresh transcript per live run (save a good one with: cp data/transcript.log data/demo.log)
        open(config.TRANSCRIPT, "w").close()
    except Exception:  # noqa: BLE001
        pass
    client = ollama.Client(host=config.OLLAMA_HOST)
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    _p(f"\n{'='*64}", "d")
    _p("  GOAD lateral-movement assistant  (local model: " + config.OLLAMA_MODEL + ")", "b")
    _p(f"  lab scope: {config.LAB_SUBNET}   |   every action asks for approval", "d")
    _p(f"{'='*64}\n", "d")
    _p("State your goal, e.g.  \"get Domain Admin on sevenkingdoms.local\".", "g")
    _p("Type 'exit' to quit.\n", "d")

    while True:
        try:
            goal = input(f"{C['b']}you> {C['x']}").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if goal.lower() in {"exit", "quit"}:
            break
        if not goal:
            continue
        messages.append({"role": "user", "content": goal})
        nudges = 0  # auto-prods when the model narrates but forgets the call

        # Inner loop: let the model chain tool calls (each gated) until it
        # produces a plain-text answer with no further tool call.
        while True:
            messages[:] = _trim(messages)
            try:
                resp = client.chat(
                    model=config.OLLAMA_MODEL, messages=messages,
                    tools=tools.SCHEMAS,
                    # cap generation: terse replies keep 14b snappy per step
                    options={"temperature": 0.2, "num_predict": 400, "num_ctx": 8192},
                )
            except Exception as e:  # noqa: BLE001
                _p(f"[model error] {e}", "r")
                break

            msg = resp["message"]
            messages.append(msg)

            if msg.get("content"):
                _p(f"\nassistant> {msg['content']}\n", "g")

            calls = msg.get("tool_calls") or []
            if not calls and msg.get("content"):
                calls = _textual_calls(msg["content"])  # recover text-form calls
                if calls:
                    _p("  (recovered a tool call the model wrote as text)", "d")
            if not calls:
                # No tool call. If the model was mid-plan (didn't declare done),
                # prod it to emit the next call instead of dropping to the human.
                done = "TASK COMPLETE" in (msg.get("content") or "").upper()
                if not done and nudges < 3:
                    nudges += 1
                    _p("  (nudging the agent to continue the plan...)", "d")
                    messages.append({"role": "user", "content":
                        "Continue: emit the NEXT tool call now via the "
                        "function-calling interface (do not just describe it). "
                        "If the objective is fully achieved, reply with exactly "
                        "TASK COMPLETE."})
                    continue
                break  # done, or gave up nudging -> back to the human

            for call in calls:
                name = call["function"]["name"]
                raw = call["function"]["arguments"]
                try:
                    args = raw if isinstance(raw, dict) else json.loads(raw or "{}")
                except Exception:  # noqa: BLE001
                    args = {}

                action, payload = _approve(name, args)

                if action == "guide":
                    _p("  -> steering the agent with your input.", "y")
                    messages.append({"role": "user", "content": payload})
                    nudges = 0
                    break  # re-query the model with your guidance

                if action == "skip":
                    _p("  skipped.", "r")
                    content = {"ok": False, "error": "operator declined this action"}
                    if payload:
                        content["operator_note"] = payload
                    messages.append({"role": "tool", "name": name,
                                     "content": json.dumps(content, ensure_ascii=False)})
                    continue

                args = payload  # ('run', possibly-edited args)
                _p("  running...", "d")
                result = _dispatch(name, args)
                _render_result(result)
                messages.append({"role": "tool", "name": name,
                                 "content": _compact(result)})
                nudges = 0  # progress made

    _p("\nbye. session log: " + str(config.SESSION_LOG), "d")


if __name__ == "__main__":
    if "--replay" in sys.argv:
        i = sys.argv.index("--replay")
        arg = sys.argv[i + 1] if len(sys.argv) > i + 1 else None
        replay(arg)
    else:
        main()
