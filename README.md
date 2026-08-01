# EAGV3 Session 8 — Student Scaffolding

Multi-agent growing-graph orchestrator built on the Session 7 cognitive
architecture. The graph itself is the agent loop: each node is a typed
skill (Planner, Researcher, Distiller, Critic, Formatter, …), edges
carry the predecessor's `AgentResult`, and the runtime executes ready
nodes in parallel via `asyncio.gather`.

---

## Layout

```
S8SharedCode/
├── README.md          ← you are here
├── ASSIGNMENT.md      ← what you implement, how it gets graded
├── .env.example       ← copy to .env, fill in keys you have
├── .gitignore
│
├── code/              ← the agent. Run from here.
│   ├── flow.py        ← orchestrator (Graph + Executor + CLI). Read this first.
│   ├── skills.py      ← skill registry, prompt rendering, run_skill
│   ├── recovery.py    ← failure classification + critic-fail splice
│   ├── persistence.py ← session writes (graph.json + per-node JSON)
│   ├── mcp_runner.py  ← multi-turn tool-use loop wrapper
│   ├── sandbox.py     ← subprocess Python runner (usability boundary; NOT security)
│   ├── replay.py      ← stdin-driven trace viewer
│   ├── schemas.py     ← AgentResult, NodeSpec, NodeState, MemoryItem, …
│   ├── agent_config.yaml  ← skills catalogue (this is where you confirm Coder wiring)
│   ├── prompts/       ← one .md per skill. You edit coder.md.
│   ├── tests/         ← starts with test_recovery.py; you add yours.
│   ├── mcp_server.py  ← MCP tools: web_search, fetch_url, search_knowledge, …
│   ├── memory.py / vector_index.py / artifacts.py  ← S7 carryover (don't touch)
│   ├── perception.py / decision.py / action.py     ← S7 carryover (don't touch)
│   └── sandbox/papers/  ← five arxiv abstracts for indexed-corpus queries
│
└── gateway/           ← LLM Gateway V8 (FastAPI). Runs on :8108.
    ├── main.py
    ├── client.py      ← the SDK code/gateway.py imports from
    ├── providers.py / router.py / embedders.py / db.py / cache.py
    ├── agent_routing.yaml  ← agent → preferred provider mapping
    ├── pyproject.toml
    └── run.sh
```

---

## Quickstart

You need: Python 3.11+, [uv](https://docs.astral.sh/uv/), Ollama
(`brew install ollama` then `ollama pull nomic-embed-text`), and at least
one provider API key from `.env.example`.

```bash
# 1. Secrets
cp .env.example .env
$EDITOR .env                  # add the keys you have

# 2. Install
cd gateway && uv sync && cd ..
cd code    && uv sync && cd ..

# 3. Start the gateway (one terminal)
cd gateway && uv run main.py
# (or: ./run.sh)
# It boots on http://localhost:8108; /v1/routers should answer.

# 4. Run the agent (another terminal)
cd code
uv run python flow.py "hello"
```

A successful first run prints two node lines (planner, formatter) and a
greeting. Sessions land in `code/state/sessions/<sid>/`. Walk one with:

```bash
uv run python replay.py <sid>
```

---

## How to think about the architecture

The Planner reads the user query and emits a small DAG of skill nodes
to run. Each ready node fires through the gateway in parallel with its
ready siblings. When a skill's yaml entry has `internal_successors`,
the orchestrator appends those automatically — that's how **Coder →
SandboxExecutor** chains without the Planner having to ask for it.

Critic nodes get auto-inserted on edges out of skills tagged
`critic: true` in `agent_config.yaml` (currently Distiller). A
verdict=fail from a Critic splices a recovery Planner into the graph,
capped at one re-plan per branch.

Failure handling is in `recovery.py`. Transient gateway errors don't
re-plan (the gateway already retries); validation errors don't re-plan
(it's a prompt bug); upstream-failures do. `tests/test_recovery.py`
pins the classifier against the actual gateway error strings.

Read `flow.py`'s 300 lines top-to-bottom before you write a single
line of your Coder prompt. The orchestrator is small enough to fit in
your head.

---

## How a query flows through the agent

```mermaid
graph LR
    A[User query] --> B[Planner]
    B --> C{DAG ready?}
    C -->|yes| D[Run ready nodes in parallel]
    C -->|no| E[Wait / grow graph]
    D --> F[Skills execute]
    F --> G{Critic?}
    G -->|pass| H[Formatter]
    G -->|fail| I[Recovery planner]
    I --> B
    H --> J[Final answer]
```

1. **Planner** reads the query and emits the first set of skill nodes as a small DAG.
2. The **Executor** looks for ready nodes and runs them in parallel with `asyncio.gather`.
3. Each **skill** returns an `AgentResult`. If it has dynamic successors, the graph grows.
4. If a **Critic** is inserted and returns `pass`, the child node proceeds.
5. If the Critic returns `fail`, a **recovery Planner** is spliced in to re-plan that branch.
6. The **Formatter** renders the final answer from the successful branch outputs.

The graph is not fixed ahead of time. It grows node-by-node until no ready nodes remain and nothing is still running.

---

## When things go wrong

| symptom | first place to look |
|---|---|
| `[gateway] launching … failed to start within 45s` | `cd gateway && uv run main.py` in another terminal; read its stderr. Probably a missing API key or port :8108 already taken. |
| `httpx.HTTPStatusError: '503 Service Unavailable'` | All worker providers in cooldown / unconfigured. Add another key to `.env` or wait a minute. |
| coder ran but `sandbox_executor` reports `no code in upstream coder output` | Your prompt isn't emitting the JSON shape the orchestrator expects. See ASSIGNMENT.md §"Output contract". |
| The final answer is short / wrong | Run `replay.py <sid>` and inspect what each node actually saw (the `prompt_sent` field captures the exact bytes sent to the gateway). |

---

## What NOT to touch

- `agent7_s7_carryover.py` (if present) — the Session 7 single-loop agent kept for reference. Out of scope.
- `perception.py`, `decision.py`, `action.py`, `memory.py`,
  `vector_index.py`, `artifacts.py`, `mcp_server.py` — carry over
  byte-identical from Session 7. The tool-blindness contract on
  Perception depends on these staying as-is.
- `gateway/` — treat as a service you call. If you find a real bug,
  open an issue; do not patch it inside your assignment.

---

## Provenance and version

This package is the Session 8 build that passes the round-3 review.
22 unit tests cover the failure-recovery + critic-splice mechanics.
Five validation queries (hello, S7 carryover Shannon, parallel fan-out
populations, graceful-fail nonexistent path, SIGKILL+resume) have been
verified end-to-end on the same code you have here.

If your `uv run python flow.py "hello"` produces a final answer, the
build runs cleanly on your machine. The next step is ASSIGNMENT.md.

---

## Session Audit

Distinct queries executed against the agent, their skill chains, final answers, and timing data extracted directly from `code/state/sessions/<sid>/`. Duration is wall-clock span across all nodes in the session (`max(completed_at) - min(started_at)`); sessions with `running` nodes show partial durations.

| # | Query | Session(s) | End Time (IST) | Wall Duration | Skill Chain | Answer / Outcome |
|---|-------|-----------|----------------|---------------|-------------|------------------|
| 1 | Say hello. | s8-840968f6 | 16:13:18 | 7.9s | planner → formatter | Hello! How can I help you today? |
| 2 | Read /nonexistent/path.txt | s8-5458ede1 | 16:13:55 | 8.2s | planner → formatter | I am unable to read the file at /nonexistent/path.txt because it does not exist. |
| 3 | Fetch Claude Shannon Wikipedia → birthdate, death date, 3 contributions | s8-bd23d22a | 16:15:36 | 1m 2s | planner → researcher → distiller → formatter → critic | Born April 30, 1916; died February 24, 2001. Contributions: 1) Mathematical model for communication, 2) The bit, 3) ... |
| 4 | Lagos/Cairo/Kinshasa populations + growth → fastest growth | s8-76bb7068, s8-61672d91, s8-e7c59d7b | 16:17–16:22 | 59s–1m 8s | planner → researcher×3 → formatter / retriever×3 → formatter / researcher + running | Partial table (76bb); KB miss (61672); in-progress (e7c59). |
| 5 | What is 2**6? | s8-dfea06b7 | 16:23:30 | 12.0s | planner → coder → formatter → sandbox_executor | 2 raised to the power of 6 is 64. |
| 6 | Translate "hello" into French | s8-8a5dab83 | 16:24:42 | 11.5s | planner → translator → formatter | bonjour |
| 7a | Haiku 4-6-4 on quantum entanglement — critic passed | s8-a5fcd0d7 | 16:32–16:53 | ~4–7s | planner → coder → critic → formatter → sandbox_executor | Critic passed on the first attempt. Final haiku: "Two states are linked, / Spooky bond across space, / Same fate for both." |
| 7b | Haiku 4-6-4 on quantum entanglement — critic failed, recovery planner ran, then critic passed | s8-891593c1 | 16:32–16:53 | ~4–7s | planner → coder → critic → formatter → sandbox_executor → planner → coder → critic → formatter → sandbox_executor | First critic failed because the coder emitted a 5-7-5 haiku instead of 4-6-4. The orchestrator spliced in a recovery planner, which re-planned the branch. The second critic passed. Final haiku: "Linked states, one soul / Distant parts dance in sync / Spooky bond stays" |

### Observations

- **Lagos/Cairo/Kinshasa** (Query 4) shows three different failure modes: a partial web table, a KB miss, and an in-progress multi-researcher fan-out.
- **Haiku** is documented in 7a/7b. 7a shows the clean path: coder writes code, critic validates, formatter renders. 7b shows the recovery path: critic fails → recovery planner re-plans → second coder attempt → second critic passes → formatter renders.
- Simple text/code tasks complete in 7–23 s. Web-research tasks (Shannon, populations) take ~1 m.
