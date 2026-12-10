# Architecture and safety boundaries

`SKILL.md → kicadctl/Python → IPC, CLI, native pcbnew, AST, GUI → inspect/verify`.
Python modules live in `scripts/kicad_engineering` rather than directly alongside
launchers, avoiding standard-library module name collisions and enabling imports.

`state.py` provides project boundaries, advisory locks, file hashes, candidate
validation, atomic replacement, backups and JSONL history. Internal agent state
(locks, checkpoints, backups, request-id cache, logs, `.json`/`.xml`/`.rpt`/`.dsn`
intermediates) is stored outside the user's project directory in conversation/OS
temp space (`KICAD_AGENT_SCRATCH_DIR` or `/tmp/kicad-engineering-<uid>/`) so the
project folder only receives KiCad design files and user-facing deliverables (PNG,
PDF, Gerbers, BOM). `recovery.py` snapshots closed projects and restores
checkpoint members without deleting later files.
Multi-file project operations retain checkpoints; they are not filesystem-wide
atomic transactions. A crash during rename needs inspection and checkpoint recovery.

CLI idempotency records are written before dispatch. Reusing an operation key
does not repeat a failed or interrupted mutation. Different arguments under the
same key are rejected. Individual wires/tracks/vias also reject or reuse exact
duplicates; a repeated component reference/unit is an error.

Native C++ DRC and DSN jobs run in subprocesses with deadlines. `runtime.run`
uses argument arrays, captures output, and kills child process groups on timeout.
No shell command is assembled from design strings.

The safety model is conservative: a KiCad lock in a project directory blocks
offline edits even if it belongs to another file. Process visibility varies by
agent sandbox, so locks and explicit GUI save/close are essential. A crash does
not authorize deleting locks or force-killing another user's editor.

Live IPC commits group undo where supported. Legacy in-process pcbnew uses
snapshots and coordinate readback; it has no promised native undo transaction.
GUI workflows have a separate per-user/per-display advisory lock. Other desktop
applications and humans do not honor that lock: focus checks still matter.

`run-script` confines writes to the chosen project using bubblewrap and disables
network. It is not a Python-language sandbox. It permits filesystem reads and
project writes; host agent permissions remain authoritative. Some Ubuntu/agent
sandboxes prohibit user namespaces; no fallback bypass is performed.
