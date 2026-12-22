# QT Specification: AI-Native Quantitative Research Plugin (`qt`)

This specification defines **`qt`**, a reusable Kimi Code plugin that packages the operating system of an **AI-native quantitative trading research company**—specialist agent teams, deterministic Python gates, durable project state, crash-safe recovery, and evaluated self-evolution (`Evo`).

When planning with `grill-me` (Plan mode $\rightarrow$ `task.md`), clarify any material design choices one question at a time, then implement and test directly inside `~/.kimi-code/plugins/managed/qt/`.

---

## 1. Plugin Meta Information & AI-Native Company Model

### 1.1 Purpose and Division of Labor
- **Company-in-a-plugin**: Instead of ad-hoc single-session prompting, `qt` encodes a quantitative research firm's reusable procedures, role contracts, numerical checks, state machine, and audit standards once, and runs them across independent research projects.
- **Human vs. system boundary**:
  - **Humans own**: the research hypothesis and mandate, risk/time/round budgets, acceptance policy, approval of system upgrades (`Evo`), and all real-world capital allocation decisions.
  - **The `qt` system owns**: specialist task decomposition, feature and strategy code generation, deterministic backtest and robustness calculations, independent multi-angle critique, state checkpointing, crash reconciliation, and candidate system improvements.
- **Hard non-trading boundary**: `qt` is a research and audit system. It **never** connects to a broker, places live orders, or authorizes capital deployment. An unfavorable strategy finding (e.g., negative, weak, or fragile net-of-cost performance) is a **valid completed research delivery** whenever all required calculations, stress checks, and Critic reviews pass.

### 1.2 Two-Workspace Operating Model (`Firm Engine` vs. `Client Project`)
`qt` strictly separates **maintaining the firm's reusable engine** from **executing an individual research project**:

| Workspace | Location | Responsibility | Git & Storage Rules |
| :--- | :--- | :--- | :--- |
| **Firm Engine** | `~/.kimi-code` | Build, test, version, and evolve (`Evo`) the reusable `qt` plugin inside `~/.kimi-code/plugins/managed/qt/`. | Track reusable plugin source, tests, skills, and specs; ignore `config.toml`, `mcp.json`, credentials, sessions, and `.qt/`. |
| **Client Project** | Any research project repo | Execute `/qt:start` on a specific strategy mandate, local dataset, and project configuration. | Track raw input manifests, strategy code, and verified deliverables; ignore `.qt/` runtime state, logs, and temporary files. |

### 1.3 Plugin Identity, Registration, Commands, and Directory Layout
- **Managed plugin path & lifecycle**:
  - Live plugin directory: `~/.kimi-code/plugins/managed/qt/`
  - Registry entry in `~/.kimi-code/plugins/installed.json` (`id: "qt"`, `root: "<home>/.kimi-code/plugins/managed/qt"`, `enabled: true`)
  - Update cycle: build/edit in `plugins/managed/qt/` $\rightarrow$ run automated tests $\rightarrow$ run `/reload` (or `/new`) in Kimi $\rightarrow$ verify active version via `/plugins info qt`.
- **Manifest (`kimi.plugin.json`)**:
  ```json
  {
    "name": "qt",
    "version": "0.2.0",
    "description": "Self-evolving quant trading research with Orchestrator, Generator, and Critic teams.",
    "commands": "./commands/",
    "skills": "./skills/",
    "agents": "./agents/",
    "interface": {
      "displayName": "QT: Quant Trading Agents",
      "shortDescription": "Research a strategy with /qt:start; improve the harness with /qt:evo."
    }
  }
  ```
- **Public slash commands** (all commands and skills are namespaced under `qt:`):
  1. **`/qt:start`** (`commands/start.md` $\rightarrow$ `/skill:qt:start`): Initialize a new quantitative research run or reconcile and resume an unfinished run in the **current project workspace**.
  2. **`/qt:evo`** (`commands/evo.md` $\rightarrow$ `/skill:qt:evo`): Run one governed system-evolution round from **`~/.kimi-code`**, ingesting explicit run evidence from specified research project directories plus user feedback.
- **Canonical plugin folder structure**:
  ```text
  ~/.kimi-code/plugins/managed/qt/
  |-- kimi.plugin.json      # Plugin metadata, semantic version, component paths
  |-- README.md             # Scope, commands, architecture, verification commands
  |-- commands/             # Slash-command entry points: start.md, evo.md
  |-- skills/               # Operational playbooks: skills/start/SKILL.md, skills/evo/SKILL.md
  |-- agents/               # Custom subagent role profiles (Generator & Critic teams)
  |-- references/           # Role contracts, review rubrics, schemas, domain checklists
  |-- scripts/              # CLI entry points: qt.py (controller), numerical.py, check.py
  |-- runtime/              # Python state machine, gates, backtest/stress engine, evo, locks
  `-- tests/                # Self-contained unit, controller, and behavioral evaluation tests
  ```

### 1.4 Standard Research Deliverable Package
For any client research project, `/qt:start` works against the project's local data and configuration (preserving raw inputs unchanged and hash-verified) to produce:
1. Reproducible strategy and signal-generation code (with explicit parameter configuration),
2. Deterministic net-of-cost backtest outputs (accounting for position sizing, cash/lot constraints, commissions, taxes/fees, slippage, and in-sample vs. out-of-sample split when configured),
3. Executed robustness and stress tests (parameter sensitivity, transaction-cost multipliers, delayed execution lag, and exact repeatability verification),
4. An evidence-linked `research-report.md` documenting data assumptions, every trial executed, resolved review findings, and scope/data limitations,
5. A controller-validated `delivery-manifest.json`.

---

## 2. Complete System Architecture

`qt` composes five coordination patterns—**Pipeline**, **Parallel**, **Evaluator–Optimizer**, **Supervisor–Workers**, and **Delegation**—over controller-owned durable state inside an outer **`Evo`** improvement loop:

```text
+======================== Evo: evaluated system changes ========================+
|                                                                               |
|  [User idea: task + limits] ---> [ Orchestrator ] <--- [Human policy &        |
|                                  (dispatch+state+       approval ownership]   |
|                                      routing)                                 |
|                                   /          \                                |
|                        dispatch  /            \  after checks                 |
|                                 v              v                              |
|   +----------------------------+   executable   +---------------------------+ |
|   | Generator lead             |   gates via    | Critic lead               | |
|   | (coordinates specialists)  |   controller   | (fresh review each round) | |
|   |  - Generator 1 (Data)      | -------------> |  - Data & Evidence        | |
|   |  - Generator 2 (Features)  |                |  - Robustness             | |
|   |  - Generator 3 (Backtest)  |                |  - Execution              | |
|   |  [ Integrate + test ]      |                |  - Risk & Controls        | |
|   +----------------------------+                |  [ Merge + coverage chk ] | |
|                 ^                               +---------------------------+ |
|                 | repair if                                   |               |
|                 | continuing                                  | findings to   |
|                 +------- [ Orchestrator: repair packet ] <----+ Orchestrator  |
|                          (findings + decision: repeat / end)                  |
|                                                                               |
|  [ Shared state and evidence: request IDs, artifacts, hashes, findings, ver ] |
+===============================================================================+
```

### 2.1 Top-Level Inputs & Human Policy Ownership
- **`User idea (task + limits)`**: Specifies the strategy hypothesis, local data/configuration scope, required outputs, and explicit execution bounds (round cap, time limit, retry cap, raw-input immutability).
- **`Human policy ownership and approval`**: Humans own mandate boundaries, acceptance thresholds, pause/cancellation commands, `Evo` release approval, and any downstream capital decision.

### 2.2 Central `Orchestrator` (`dispatch + state + routing`)
- Kimi's main session serves as the **Orchestrator**, paired with deterministic Python controller commands (`scripts/qt.py`).
- Every transition follows one invariant loop: **read state $\rightarrow$ verify budgets $\rightarrow$ select eligible stage $\rightarrow$ dispatch lead with scoped brief $\rightarrow$ collect structured output $\rightarrow$ enforce Python gates $\rightarrow$ atomically commit state & route next step**.
- Leads and specialists run via native custom subagent delegation (`agents/*.md`) so parent/child task identities and isolated worker contexts are inspectable. Controller state—not unverified chat history—governs progression.

### 2.3 `Generator lead` & Three Build Specialists (`Supervisor + Pipeline + Delegation`)
- **`Generator lead`** (`agents/qt-generator.md`): Receives the active research brief (or a scoped repair packet on rounds $\ge 2$), delegates build work to three isolated specialists, and runs **`Integrate + test`** before submitting a candidate bundle:
  1. **`Generator 1` — Data Specialist (`agents/qt-data.md`)**: Validates dataset schema, timestamps/calendar ordering, missing-data handling, SHA-256 input hashes, and sample split boundaries without modifying raw inputs.
  2. **`Generator 2` — Features / Signal Specialist (`agents/qt-features.md`)**: Implements strictly point-in-time feature and signal construction with explicit lag alignment so future information never leaks into current signals.
  3. **`Generator 3` — Backtest Specialist (`agents/qt-backtest.md`)**: Connects candidate signals to the deterministic Python backtest and stress engine (`scripts/numerical.py` / `runtime/`), producing net-of-cost performance tables, robustness grids, and draft `research-report.md`.
- **`Integrate + test`**: Generator lead checks cross-specialist consistency, runs executable verification scripts, and submits the candidate package to the controller.

### 2.4 Middle Bridge: `Executable gates via controller` (`after checks`)
- Builders **cannot** self-approve or pass unverified outputs directly to Critics (*Evaluator–Optimizer* separation).
- Prior to dispatching `Critic lead`, Python controller gates verify:
  1. All three Generator specialist outputs and required candidate files exist and match the active `request_id`, `candidate_id`, and frozen input hashes;
  2. Strategy backtest and stress scripts execute cleanly and reproduce identical output hashes on repeat execution;
  3. Portfolio accounting and domain invariants hold (cash conservation, position/lot rules, fee/tax/slippage deduction, and sample-split integrity).
- Gate failures block Critic dispatch and route structured error diagnostics back for repair within configured budgets.

### 2.5 `Critic lead` & Four Parallel Review Specialists (`Supervisor + Parallel + Delegation`)
- **`Critic lead`** (`agents/qt-critic.md`): Launched in a **fresh context each round** over the frozen candidate snapshot and controller gate outputs, dispatching **four parallel specialist critics**:
  1. **`Data & Evidence` (`agents/qt-data-evidence.md`)**: Audits point-in-time construction, look-ahead/survivorship bias, input hash provenance, and exact numerical consistency between every claim in `research-report.md` and computed JSON/CSV artifacts (blocking fabricated citations or mismatched numbers).
  2. **`Robustness` (`agents/qt-robustness.md`)**: Audits parameter/window sensitivity, subperiod and out-of-sample stability, full trial-history disclosure, and multiple-testing / data-snooping risk.
  3. **`Execution` (`agents/qt-execution.md`)**: Audits signal-to-trade execution lag (forbidding fills on the same bar close that formed the signal), sizing/liquidity frictions, turnover, cost-multiplier stress, and delayed-execution sensitivity.
  4. **`Risk & Controls` (`agents/qt-risk-controls.md`)**: Audits drawdown, concentration, cash/exposure bounds, mandate compliance, explicit disclosure of data/model limitations, and non-trading governance boundaries.
- **`Merge + coverage check`**: Critic lead enforces **100% specialist coverage**—every required specialist must return a valid structured report bound to the active `request_id` and `candidate_id` (missing reports block advancement). Critic lead merges and deduplicates findings by severity (`BLOCKING`, `MAJOR`, `MINOR`) with concrete artifact/metric references and issues a round verdict (`ACCEPT` or `REVISE`). Because separate LLM contexts do not guarantee independent failure modes or OS-level isolation, deterministic Python gates and Critic reviews operate together.

### 2.6 Bottom Router: `Orchestrator: repair packet` (`findings + decision: repeat / end`)
- Controller evaluates merged Critic findings against acceptance policy and remaining budgets:
  - **`REVISE` + budget available (`repair if continuing`)**: Packages unresolved findings, target artifacts, candidate revision, and remaining budget into a **repair packet** for `Generator lead`, followed by full controller re-gating and a **fresh** full Critic round (ensuring a fix to one flaw never sneaks in a new defect).
  - **`ACCEPT` (`end` $\rightarrow$ Verified Delivery)**: When executable gates pass and required clean-review criteria are satisfied (zero open blocking/major delivery findings on the exact candidate; e.g., two clean full reviews under strict policy, or the configured clean-review threshold), controller seals `delivery-manifest.json` and transitions to `COMPLETED`.
  - **Limits reached (`end` $\rightarrow$ `EXHAUSTED`)**: Terminates cleanly with an honest record of unresolved findings.

### 2.7 Shared Foundation & Outer `Evo` Loop
- **`Shared state and evidence`**: Single per-project source of truth under `.qt/` binding `request IDs, artifacts, hashes, findings, and versions`.
- **`Evo: evaluated system changes`**: Cross-project loop in `~/.kimi-code` that turns captured `.qt/` run evidence and human corrections into tested, reviewed, versioned upgrades to the plugin.

---

## 3. Implementation Details

The `qt` plugin must implement the following twelve operational mechanisms end to end.

### 3.1 Instructions vs. Program Code
- **Core rule**: *Markdown guides models; Python directs workflows, enforces gates, and runs math.*
- **Markdown / JSON (`commands/`, `skills/`, `agents/`, `references/`)**:
  - Command prompts, operational playbooks (`SKILL.md`), specialist role boundaries, output schemas, financial reasoning rubrics, and report prose grounded strictly in computed artifacts.
- **Deterministic Python (`scripts/`, `runtime/`)**:
  - **Workflow control**: state machine, stage eligibility, revision locking, and repair routing (`scripts/qt.py`, `runtime/controller.py`).
  - **Hard gates**: schema checks, `request_id` / `candidate_id` / `package_version` binding, specialist coverage checks, and budget checks (`runtime/gates.py`).
  - **Exact math**: return calculations, signal ranking, position/lot sizing, transaction costs/taxes/slippage, equity curves, Sharpe/drawdown/turnover, stress grids, and SHA-256 hashing (`scripts/numerical.py`, `runtime/backtest.py`).
- **Prohibition**: Never compute performance metrics in LLM prose, edit `.qt/state.json` outside controller code, or bypass a failed Python gate via prompt reasoning.

### 3.2 State, Memory, and Context
Keep working context, project state, episodic artifacts, and reusable procedures distinct:
1. **Working Context (`Active agent` desk)**:
   - Brief each subagent with only its role contract, active `request_id` & `candidate_id`, constraints, artifact paths, and open findings for the current round; keep bulk time series and trial tables on disk for targeted loading.
2. **Durable Project State (`.qt/state.json`)**:
   - Authoritative JSON record tracking: `case_id`, `mandate`, `status` (`IN_PROGRESS`, `PAUSED`, `COMPLETED`, `EXHAUSTED`, `CANCELLED`), `round`, `active_role`, `next_step`, `state_revision` (monotonic integer), `active_request_id`, `candidate_id`, `input_manifest_hash`, `package_version` (immutable semantic version + package content hash), `budgets` (limits + used), `trials`, `open_findings`, `resolved_findings`, and `verified_artifacts`.
3. **Saved Evidence / Episodic Memory (`.qt/artifacts/`, `.qt/trace.jsonl`, `output/`)**:
   - Frozen numerical tables, trial histories, specialist JSON reports, Critic verdicts, and event logs.
4. **Procedural Memory (`skills/`, `agents/`, `references/`)**:
   - Versioned research SOPs, domain checklists, and role contracts shared across projects and updated only through governed releases.

### 3.3 Checks and Controls
Enforce four layered controls on every action:
1. **Instructions (`Role + request`)**: Bind each agent invocation to a role profile and explicit request schema (`request_id`, `round`, `candidate_id`, permitted inputs, required outputs).
2. **Permissions (`Permitted action`)**: Enforce read-only raw inputs (verified via SHA-256 hashes before and after each stage) and role-scoped write paths (Critics write review artifacts only and never modify strategy code or numerical outputs).
3. **Hooks / Event Logging (`Hook logs event`)**: Log every dispatch, tool/gate run, and worker return to `.qt/trace.jsonl` with timestamps and correlation IDs.
4. **Controller Gates (`Controller gate` $\rightarrow$ `Pass: advance` / `Fail: block / repair`)**:
   - Deterministically verify **identity**, **specialist team completeness**, and **numeric invariants** before committing any forward state transition. Unsubmitted files on disk never advance state.

### 3.4 Checkpoints and Audit Records
- **Single-writer atomic checkpoints**:
  - Serialize all state mutations through `.qt/controller.lock`, check `expected_revision == state_revision`, increment `state_revision`, and commit `.qt/state.json` atomically (`write temp` $\rightarrow$ `fsync` $\rightarrow$ `os.replace`). Reject stale or concurrent writers cleanly.
- **Self-verifying audit trail**:
  - Embed verified artifact SHA-256 hashes and authoritative event sequence metadata inside each checkpoint.
  - Record chronological `DISPATCH`, `RETURN`, `GATE_PASS`, `GATE_FAIL`, `DECISION`, `PAUSE`, `RESUME`, and `DELIVER` events in `.qt/trace.jsonl`. If an unexpected exit leaves partial trace lines or unsubmitted files, repair `.qt/trace.jsonl` from the authoritative checkpoint on recovery.

### 3.5 Progress and Budgets
Verify all three budgets at **every controller transition** prior to dispatch:
1. **Time budget (`max_elapsed_seconds`)**: Check elapsed run time against case limits at controller transitions (documenting pause-time accounting and noting that transition checks do not preempt an in-flight model call).
2. **Attempt cap (`max_stage_attempts`)**: Bound retries per stage/task. Separate **operational retries** (e.g., schema formatting retry on the same specification) from **research trials** (every distinct parameter/signal specification must be recorded in `trials` to preserve multiple-testing transparency).
3. **Review rounds (`max_rounds`)**: Bound outer Generator–Critic repair cycles, ensuring configured round budgets align with clean-review requirements.
- **Exhaustion handling**: Reaching any limit before delivery gates pass transitions the run to terminal `status: "EXHAUSTED"` with full state and open findings preserved—never `COMPLETED`.

### 3.6 Finish: Verified Delivery
Transition to `status: "COMPLETED"` **only** after controller validation of **`delivery-manifest.json`**, binding:
1. **Strategy code & candidate configuration** (exact parameters, file paths, and SHA-256 hashes),
2. **Numerical & robustness outputs** (net-of-cost baseline backtest, parameter sensitivity, cost-multiplier stress, delayed-execution stress, and exact repeat-run hash match),
3. **Exact reviewed report** (`research-report.md` matching the exact SHA-256 reviewed and accepted by the Critic team, with all required delivery findings resolved and data/model limitations stated).
- Keep `workflow_status` (`"COMPLETED"`) strictly separate from `research_conclusion` (`"FAVORABLE"`, `"UNFAVORABLE"`, `"INCONCLUSIVE"`), and never attach live order sheets or trade execution instructions.

### 3.7 Stop: Pause or Interruption
Distinguish three non-completion stop modes and their resumability:
1. **Planned pause (`PAUSED` $\rightarrow$ `Resumable`)**: Clean boundary checkpoint storing `status: "PAUSED"` and `next_step`; halts new controller dispatches while the Orchestrator inspects and drains or stops active subagent tasks.
2. **Crash / interruption (`IN_PROGRESS` on disk $\rightarrow$ `Needs recovery`)**: Unexpected process or session exit; never assume a shutdown hook ran—recover strictly from the last durable checkpoint.
3. **Cancelled or exhausted (`CANCELLED` / `EXHAUSTED` $\rightarrow$ `Terminal`)**: Explicit user stop or budget depletion; record terminal state and artifacts and **never** auto-resume on reopen.

### 3.8 Recovery: Reconcile and Resume
When reopening an unfinished project workspace, run a mandatory **Reconciliation Gate** before dispatching work:
- **Cross-check four anchors**: saved `.qt/state.json`, worker task status, on-disk artifacts & SHA-256 hashes, and **bound `package_version` + raw input hashes**.
  - Block automatic continuation if the active `qt` plugin release does not match the run's recorded immutable `package_version` (until the original release is restored or an explicit validated migration is executed) or if raw inputs changed.
- **Five-way pre-action classification**:
  1. **`Verified`** $\rightarrow$ retain and reuse without recomputation;
  2. **`Pending`** $\rightarrow$ validate through controller gates before accepting;
  3. **`Running`** $\rightarrow$ wait or inspect active worker status;
  4. **`Missing`** $\rightarrow$ retry under remaining attempt/round budgets;
  5. **`Inconsistent`** $\rightarrow$ quarantine or block with diagnostic details.
- **Quarantine stale & duplicate deliveries**: Late or duplicate reports referencing superseded `request_id` or `candidate_id` values are moved to `.qt/quarantine/` without mutating active state or consuming the current worker's retry allowance.

### 3.9 Workspace Boundary Between Project Execution and `Evo`
- `/qt:start` executes **inside a client research project**, locking `package_version` at run creation so plugin code and role contracts stay invariant throughout that run.
- `/qt:evo` executes **inside `~/.kimi-code`**, accepting explicit paths to one or more client project workspaces plus user feedback; it never assumes the current working directory is a research project.

### 3.10 Experience to Improvement (`/qt:evo` Capture & Scoped Proposal)
1. **Capture linked evidence**:
   - Parse project `.qt/state.json`, `.qt/trace.jsonl`, findings, and user feedback while respecting any active `.qt/controller.lock`, verifying SHA-256 artifact hashes, and rejecting path traversal or out-of-bounds links.
   - Save an immutable packet under `~/.kimi-code/.qt/evo/captures/<capture_id>/` preserving `project_id`, `run_id`, `package_version`, `state_revision`, and artifact hashes.
2. **Diagnose reusable system weakness**:
   - Filter out one-project data/mandate quirks; isolate systemic gaps in plugin skills, role rubrics, coordination, or Python tools.
3. **Propose one bounded diff**:
   - **Editable surface**: `skills/`, `scripts/` & `runtime/`, and `agents/` & `references/` (at most 3 files per round for clean attribution).
   - **Fixed surface**: core delivery acceptance criteria, held-out evaluation ground truth, permission boundaries, and human approval authority.

### 3.11 Test, Adopt, and Version
1. **Matched baseline-vs-candidate evaluation**:
   - Evaluate the exact candidate diff against the current baseline under identical conditions across:
     - Deterministic unit, gate, state-machine, and numerical regression suites (`tests/`),
     - Development and **reserved (held-out)** behavioral evaluation suites (recording exact commands, logs, hashes, and all attempts).
   - **Evidence discipline**: Unit tests alone never establish improved model/prompt behavior; prompt or role changes require behavioral evaluation evidence. Never tune iteratively against reserved cases or fabricate comparison metrics.
   - Require an independent review verifying that recorded logs support adoption without regressions.
2. **Adopt or retain**:
   - **Supported + human approval**: Archive the current package under `~/.kimi-code/.qt/harness_versions/<version>/`, bump `version` in `kimi.plugin.json`, record the new whole-package hash, and run `/reload` so **new** project runs use the updated release while existing unfinished runs keep their bound version.
   - **Not supported**: Retain the current active version and log the evaluated diff and rejection reason in `.qt/evo/history.jsonl`.

### 3.12 Monitor and Roll Back
- **Post-release monitoring**: Inspect subsequent project runs and user feedback tagged by `package_version` for regressions, gate anomalies, or new failure modes.
- **Three operational routes**:
  1. **`Retain release`**: Keep the active version and continue monitoring when runs remain healthy;
  2. **`Roll back prior version & verify`**: On regression, restore the prior archived package from `~/.kimi-code/.qt/harness_versions/`, execute the regression test suite (`scripts/check.py` / `pytest`), run `/reload`, and confirm `/plugins info qt` matches the restored release while preserving full history;
  3. **`Capture new issue` $\rightarrow$ `Next Evo round`**: Record new linked failure evidence to seed the next `/qt:evo` cycle.

---

## Engineering & Test Verification Requirements

Before marking the plugin build complete in `~/.kimi-code/plugins/managed/qt/`, provide self-contained automated tests (`pytest` / `python3 ~/.kimi-code/plugins/managed/qt/scripts/check.py`) using synthetic unit fixtures inside `tests/` that deterministically verify:
1. Portfolio accounting, transaction costs/taxes/slippage, lot sizing, sample-split boundaries, and exact repeat-run hashes;
2. Prerequisite, identity (`request_id`, `candidate_id`, `package_version`), and 100%-specialist-coverage gates;
3. Time, attempt, and round budget enforcement (`EXHAUSTED` $\neq$ `COMPLETED`) and complete trial logging;
4. Planned `PAUSED` checkpoints, crash recovery & trace repair, 5-bucket reconciliation, stale/duplicate report quarantine, concurrent revision locking, and `package_version` mismatch blocking;
5. `/qt:evo` safe capture, baseline-vs-candidate evaluation gating, adopt-vs-retain versioning, version binding across old vs. new runs, and verified rollback;
6. Plugin registration in `~/.kimi-code/plugins/installed.json`, clean `/reload`, and verified `/plugins info qt` metadata.
