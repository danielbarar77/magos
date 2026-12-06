# Lateral Movement in Active Directory using AI

A local, **human-in-the-loop AI agent** that plans and executes an Active Directory
attack chain inside an **authorized training lab** — from a single stolen credential
to full forest compromise.

Given one high-level goal (e.g. *"get Domain Admin, then the forest root"*), the agent
discovers the environment, reasons about the attack graph, and proposes **one tool call
at a time**. Nothing runs without the operator typing `y`.

> ⚠️ **Authorized use only.** This targets [GOAD](https://github.com/Orange-Cyberdefense/GOAD),
> a deliberately vulnerable lab we control. Every action is hard-locked to the lab subnet
> `192.168.10.0/24`. Do **not** point it at anything else.

---

## How it works

Three parts, tied together by a ReAct-style loop:

- **Model (brain)** — a local LLM via Ollama (`qwen2.5:14b`). Runs offline; nothing leaves the machine.
- **Tools (hands)** — a registry of real offensive tools: BloodHound, NetExec, Impacket, John.
- **Harness (loop)** — `agent/orchestrator.py`: ask the model → operator approves → run in the lab → feed result back → repeat.

```
goal + state → model proposes ONE tool call → [y] operator approves → tool runs → result → ↺
```

## Requirements

- Linux, **Python 3.12** (newer breaks impacket/netexec — `setup.sh` pins it via `uv`)
- Network access to the GOAD lab over WireGuard (`wg0`, subnet `192.168.10.0/24`)
- ~16 GB free disk + RAM for the 14B model (or set `OLLAMA_MODEL=qwen2.5:7b`)
- Tools used: Ollama, BloodHound-python, NetExec (`nxc`), Impacket, John the Ripper

## Setup

The model and tool binaries are **not** in this repo (too large). Install them locally:

```bash
# 1. Python deps + tools into an isolated .venv (installs uv, netexec, etc.)
bash scripts/setup.sh

# 2. Start Ollama and pull the model (first run downloads ~9 GB)
bash scripts/start-ollama.sh

# 3. Build the seeded lab wordlist (writes data/wordlist.txt)
.venv/bin/python scripts/build_wordlist.py

# 4. (optional) Let impacket resolve the lab domains without touching system DNS
sudo bash scripts/lab-hosts.sh
```

Place your own WireGuard config/keys **outside** the repo (they are git-ignored).

## Run

```bash
.venv/bin/python -m agent.orchestrator
```

Then give it a goal as a single line, for example:

```
I have a single foothold credential: rickon.stark / Winter2022.
Get Domain Admin, then compromise the forest root. Discover the environment yourself.
```

At each step: `y` run · `n` skip · `e` edit args · or type free-text guidance.

### Replay (demo-safe)

Every run is saved to `data/transcript.log`. Replay it at a readable pace — no model wait:

```bash
.venv/bin/python -m agent.orchestrator --replay            # last run
.venv/bin/python -m agent.orchestrator --replay data/demo.log
```

## MVP tools (what the agent can call)

| Tool | Backed by | Purpose |
|------|-----------|---------|
| `discover_hosts` | NetExec | Sweep the subnet; find live hosts and the DC |
| `collect_bloodhound` | BloodHound | Map the AD into an attack graph |
| `find_shortest_path` / `find_privileged_accounts` | networkx | Reason over the graph for targets |
| `kerberoast` / `asreproast` | Impacket | Harvest crackable Kerberos hashes |
| `crack_hashes` | John | Recover plaintext passwords from the wordlist |
| `password_spray` / `check_credential` | NetExec | Test credentials; detect local admin (`Pwn3d`) |
| `dump_secrets` | Impacket | DCSync the DC — pull every hash (krbtgt…) |
| `enumerate_trusts` / `escalate_to_parent` | Impacket | Cross-trust golden ticket → forest root |

On success, `escalate_to_parent` prints a ready pass-the-hash command for a SYSTEM
shell on the root DC (`psexec.py -hashes :<nt> …`).

## Layout

```
agent/            # the agent: orchestrator (harness), tools, pathfinding, prompts, config
scripts/          # setup, ollama launcher, wordlist builder, lab DNS/time/firewall helpers
presentation/     # project slides (.pptx) + its generator
requirements.txt  # Python deps (installed by setup.sh)
```

## Safety

- **Scope guard** — `assert_in_scope()` refuses any IP outside `192.168.10.0/24`.
- **Human approval** — every tool call is gated; nothing runs on its own.
- **Audit log** — every command + output is written to `data/session.log`.
- **Not in git** — WireGuard keys, `data/` (loot/creds/wordlist/logs), the Ollama model
  (`tools_bin/`), and the lab build PDF are all git-ignored. Check `git status` before pushing.
