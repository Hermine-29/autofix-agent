# Architecture

![diagram](architecture.png)

```mermaid
flowchart LR
  U[User goal] --> O[1 Observe: list files] --> P[2 Plan: visible trace] --> D[3 Decide next action]
  D <--> L[LLM client: retries + JSON self-repair]
  D -->|action| T[Toolbox: list/read/write/run_python]
  T -->|observation or error| D
  F[Fault injector] -.-> T
  D -->|finish| G{4 Guard: verified by passing run?}
  G -- no --> D
  G -- yes --> R[Report: json + md + diff]
```

**Control flow.** The agent observes the sandbox, asks the LLM for a plan (printed before any
action), then loops: the LLM returns one JSON action, the Toolbox executes it, and the result
(including errors) goes back to the LLM. A guard refuses `finish` unless the code was run
successfully after the last edit. Everything is logged to `transcript.txt`.
