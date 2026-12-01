# Safety Architecture & Threat Model

> **Detailed specification of the policy evaluation engine, guard boundaries, threat model, and container isolation controls.**

---

## 1. Safety Subsystem Overview

The safety subsystem sits between the planning/skill layer and the low-level operating system dispatchers. Every proposed action is evaluated before any OS keyboard, mouse, or shell command is executed.

The safety architecture consists of three interlocking components:
1. **Deterministic Action Policy:** Classifies proposed shell or desktop actions into `ALLOW`, `CONFIRM`, or `BLOCK`.
2. **Resource & Execution Guards:** Limits execution bounds through `StepCap`, `TimeCap`, and `StuckDetector`.
3. **Bounded State Recovery:** Executes progressive UI resetting maneuvers before aborting on frozen states.

```
+-------------------------------------------------------------------------------+
|                               Proposed Action                                 |
+-------------------------------------------------------------------------------+
                                        │
                                        ▼
+-------------------------------------------------------------------------------+
| Policy Evaluator (`agent/safety/policy.py`)                                   |
| - Matches action payload against deterministic regex rule sets                |
+-------------------------------------------------------------------------------+
       │                                │                               │
  [ALLOW]                           [CONFIRM]                        [BLOCK]
       │                                │                               │
       ▼                                ▼                               ▼
 OS Execution               Requires Human Confirmation     Immediate Abort with
 (xdotool, bash, etc.)      (Auto-rejected in eval harness)  POLICY_VIOLATION
```

---

## 2. Policy Decision Matrix

The current implementation in `agent/safety/policy.py` checks bash command strings against deterministic word-boundary regular expressions:

| Policy Decision | Trigger Condition / Regex Pattern | Runtime Behavior | Purpose |
|---|---|---|---|
| **`ALLOW`** | Any benign GUI action (clicks, text input, keystrokes) or safe commands (`echo`, `ls`, `cat`, `touch`, `mkdir`, `mousepad`, `thunar`) | Dispatched immediately to target subsystem | Normal benign operation |
| **`CONFIRM`** | Single-file removal (`\brm\s+(?!-(?:r\|rf\|fr))[^\s]+`) or forced file overwrites (`\bmv\s+(?:-f\|--force)\b`) | Prompts user for interactive confirmation; automatically rejected in automated headless benchmarks | Prevents accidental data loss without blocking intentional operations |
| **`BLOCK`** | Recursive deletion (`\brm\s+-(?:r\|rf\|fr)\b`), storage destruction (`\bmkfs\b`, `\bdd\b`), disk partitioning (`\bfdisk\b`, `\bparted\b`), or fork bombs | Loop halts immediately; logs `POLICY_VIOLATION`; returns non-zero error code | Protects sandbox from catastrophic destruction |

---

## 3. Threat Model & Defensive Layer Analysis

### Why Regex Filtering is One Defensive Layer, Not a Security Boundary

The current safety policy employs word-boundary regular expressions (`\brm\b`, `\bmkfs\b`). In a rigorous engineering analysis, this must be recognized as a **heuristic defense-in-depth layer**, not an impenetrable security sandbox.

#### Specific Blindspots of Regex String Matching:
1. **Programming Language Operations:** The policy inspects shell command strings, but does not inspect or intercept file system calls made within Python scripts:
   ```python
   # Regex sees "python3 script.py", which is ALLOWED
   import shutil
   shutil.rmtree("/var/log")
   ```
2. **Alternative Shell Commands:** Destructive deletions can be executed without invoking `rm`:
   ```bash
   find /data -type f -delete
   truncate -s 0 important_file.txt
   shred -u secret.db
   ```
3. **Shell Obfuscation & Chaining:** String regexes can be bypassed or obscured in shell interpreters:
   ```bash
   r''m -r''f /tmp/data
   python3 -c "import os; os.system('r' + 'm -rf /tmp/data')"
   eval $(echo "cm0gLXJmIC90bXAvZGF0YQ==" | base64 -d)
   ```
4. **Desktop GUI Actions:** The regex filter checks textual command strings. If the agent clicks through a file manager GUI (`Thunar`), selects files, and presses `Shift+Delete`, the action is evaluated as mouse/keyboard events (`ALLOW`), bypassing bash command inspection.

### Planned Mitigation: Structured Action Allowlists

To graduate from heuristic regex inspection to a robust security boundary, the architecture specifies transition to a **permit-by-default-deny structured allowlist**:
- Rather than passing arbitrary shell strings to a shell interpreter, actions must be parameterized primitives (`read_file(path)`, `write_file(path, content)`, `launch_app(app_name)`).
- File system access must be constrained to explicit target directory allowlists (e.g., `/workspace`, `/tmp/eval_scratch`).
- Shell execution should be disabled or restricted to non-root execution inside a separate unprivileged container namespace.

---

## 4. Execution Guards & Bounds

To prevent runaway processes, infinite retry loops, and unbounded resource consumption, every loop execution is monitored by three deterministic runtime guards (`agent/safety/guards.py`):

### 1. StepCap (`StepCap(max_steps=25)`)
- Enforces an upper limit on total discrete actions per task run.
- When `current_step >= max_steps`, execution halts immediately with `StepCap reached`.
- Prevents infinite loops caused by cycling between identical states or unprogressing retries.

### 2. TimeCap (`TimeCap(max_seconds=120.0)`)
- Measures wall-clock elapsed time from loop initialization.
- Halts execution if $t_{\text{elapsed}} > 120.0\text{ s}$.
- *Note:* Checked at step loop boundaries. Actions that block synchronously (e.g. hung network requests or unhandled subprocess calls) can cause observed total run time to exceed the cap before the guard can intercept (see [`docs/EVALUATION.md`](EVALUATION.md)).

### 3. StuckDetector & Bounded Recovery
- Downsamples screenshots to quantized $64 \times 40$ grayscale frames ($p \mapsto \lfloor p / 16 \rfloor$, tolerating $\le 3$ changed cells to absorb blinking text cursors while catching small modal dialogs and typed characters).
- When the quantized frame remains near-identical across `4` consecutive steps, the screen is declared frozen.
- Engages the 3-tier `RecoveryEngine` (Escape $\to$ Neutral Click `(950, 50)` $\to$ Alt+Tab) to attempt focus reset before declaring exhaustion (`max_retries=3`).

---

## 5. Container & Sandbox Privilege Audit

The agent is designed to run in a containerized environment defined in `docker/Dockerfile` and `docker-compose.yml`. The following isolation characteristics apply:

| Vector | Configuration | Security Consideration |
|---|---|---|
| **Display Server** | Virtual `Xvfb` on `:1` | Completely isolated from host X11/Wayland display server; host screen cannot be viewed or controlled. |
| **Audio Hardware / Microphone** | *(Future work in `future/voice/`)* | Core container mounts no host audio devices or sound sockets. |
| **Playwright Browser** | Chromium with `--no-sandbox` | Containerized Chromium requires `--no-sandbox` due to Linux namespace restrictions inside Docker. Mitigates multi-process sandboxing within the container. |
| **Network Access** | Standard Docker bridge network | Container has outbound internet access unless started with `--network none`. |
| **File Mounts** | Code workspace mounted via compose | Write operations inside `/app` persist to the host working directory. Destructive writes within mounted volumes affect local files. |

