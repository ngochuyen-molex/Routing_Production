# ROUTING - SAP routing automation (`routing` command)

Python tool for plant **1901**, driven by one Excel request file:

- **creates / inactivates routings** (CA01 / CA02), **assigns BOM components** (CA02) and
  **creates / deletes production versions** (MM02) - replacing the UiPath routing robot;
- **changes capacity / cavity / ME / MU** on existing routings (change requests);
- **checks** routing data in Snowflake and **generates OpCenter upload files** (Tool Plan Matrix,
  workflows).

Sister tool: [`SAP_automation\bom`](../SAP_automation/bom/README.md) (`bom` command: create /
change BOMs). Both are set up the same way.

## Setup (once per PC)

### Portable Windows delivery (release candidate)

For laptops where installing Python separately is undesirable, see
[Portable setup](docs/Portable_Setup.md). The build creates a ZIP containing `routing.exe`
and its support folder; copying the existing Python console launcher is not sufficient.
Recipient-laptop validation and IT approval are still required. The business-only operator/IE
reference is [Routing User Guide](docs/Routing_User_Guide.docx), marked draft for IE review.
The Python installation options below remain supported.

### 1. What the PC needs

| Needed | For | How to check |
|---|---|---|
| Python 3.11+ from python.org, with "Add python.exe to PATH" ticked | everything | `py --version` |
| Git | getting the code | `git --version` |
| SAP Logon entry `M04 [SSO]`, **SAP GUI scripting enabled** | every real SAP run (not `--dry-run`) | SAP: Options -> Accessibility & Scripting -> Scripting |
| Snowflake `connections.toml` with a `default` connection | reading SAP data (`MLX_DATALAKE.MLX_SAP_ECC`) | a browser login window may open on first use - normal |
| ODBC Driver 17 or 18 for SQL Server + OpCenter values in `.env` | `routing opc ...`, OpCenter cycle-time columns | ODBC Data Sources (64-bit) -> Drivers |

### 2. Install - pick ONE of the two ways

| | **A. Users: normal Python (recommended)** | **B. Developers: virtual environment (venv)** |
|---|---|---|
| For | running `routing ...` on SAP requests | changing the code, testing new package versions |
| Activate per terminal | **no** - works in every new terminal | **yes**, every new terminal |
| Packages | shared with other tools in the same Python (e.g. `bom`) | own copy, so `routing` and `bom` can't break each other's dependencies |

Both can exist on one PC: with the venv activated, `routing` is the venv's copy; otherwise it is
the normal Python's.

#### A. Users: install into the normal Python

Open **Command Prompt**:

```cmd
git clone https://github.com/ngochuyen-molex/Production_Routing.git C:\Users\%USERNAME%\Downloads\ROUTING
cd C:\Users\%USERNAME%\Downloads\ROUTING
py -m pip install -e ".[sap,dev]"
```

Global range-> works in every **new** terminal, from any folder.

What the install line means:
- `-e` (editable): Python uses the code in this folder directly, so code changes (`git pull`) work
  at once. Install again only when `pyproject.toml` changes or on a new Python version.
- `[sap,dev]`: also install `pywin32` (SAP GUI scripting) and `pytest` (tests).

#### B. Developers: virtual environment

A venv is a private Python with its own packages, so dependency versions of `routing` cannot clash
with `bom` or other tools. Create it **outside `Downloads`** - in `ROUTING\.venv`, security software
deleted `python.exe`.

```cmd
git clone https://github.com/ngochuyen-molex/Production_Routing.git C:\Users\%USERNAME%\Downloads\ROUTING
py -m venv C:\Users\%USERNAME%\venvs\routing
C:\Users\%USERNAME%\venvs\routing\Scripts\activate.bat
pip install -e "C:\Users\%USERNAME%\Downloads\ROUTING[sap,dev]"
```

Then in **every new terminal**, activate before `routing ...` (active = prompt starts with
`(routing)`; leave with `deactivate`). The activate script depends on the terminal:

| Terminal | Activate |
|---|---|
| Command Prompt | `C:\Users\%USERNAME%\venvs\routing\Scripts\activate.bat` |
| PowerShell | `& "$env:USERPROFILE\venvs\routing\Scripts\Activate.ps1"` |

`Activate.ps1` is a PowerShell script: Command Prompt can't run it. If PowerShell blocks it
("running scripts is disabled"), run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 3. Settings file `.env`

```cmd
cd C:\Users\%USERNAME%\Downloads\ROUTING
copy .env.example .env
```

Open `.env` and fill in the OpCenter SQL Server values (`SQL_SERVER`, `SQL_DATABASE`,
`SQL_USERNAME`, `SQL_PASSWORD`, `SQL_DRIVER`). Plant, Snowflake connection name, SAP Logon entry and
output folder have defaults; override them there only if needed. The Snowflake login itself is
**not** in `.env`: see step 4. `.env` is read from the ROUTING
folder, wherever you run the command from. **Never commit `.env`** (it is in `.gitignore`).

### 4. Snowflake connection `connections.toml`

The tool reads SAP data from Snowflake with the connection named `default` in Snowflake's own
`connections.toml` (not in `.env`). The same file is used by the Snowflake CLI, SnowSQL and the
Snowflake VS Code extension, so it may exist already: check first.

| | |
|---|---|
| Path | `C:\Users\%USERNAME%\.snowflake\connections.toml` |
| Create the folder / file | `mkdir %USERPROFILE%\.snowflake` then `notepad %USERPROFILE%\.snowflake\connections.toml` |
| Entry name | `[default]` - another name works if you set `SNOWFLAKE_CONNECTION=<name>` in `.env` |

```toml
[default]
account = "<account identifier, e.g. orgname-accountname>"
user = "<your Snowflake login, e.g. your company email>"
authenticator = "externalbrowser"      # company SSO: a browser window opens to log in
warehouse = "<warehouse>"
database = "MLX_DATALAKE"
schema = "MLX_SAP_ECC"
role = "<your role>"
```

Get the account, warehouse and role from a colleague who already uses the tool, or from your
Snowflake admin. No password is stored: `externalbrowser` logs in through the browser on first use of a
run (a login window opening is normal). The account also needs read access to
`MLX_DATALAKE.MLX_SAP_ECC`. **Never commit this file** (it lives in your user folder, not the repo).

To test the connection alone, with the venv activated if you use one (way B):

```cmd
python -c "import snowflake.connector as s; c = s.connect(connection_name='default'); print(c.cursor().execute('select current_user()').fetchone())"
```

### 5. Check

Open a **new** terminal (B: activate first), then:

```cmd
routing list
```

If you get `'routing' is not recognized`: A - the terminal was opened before the install (open a
new one), or Python's `Scripts` folder is not on PATH (re-run the Python installer -> Modify ->
"Add Python to environment variables"); B - the venv is not activated in this terminal.

## Before every run

1. **SAP GUI open and logged in** (not needed for `--dry-run`).
2. **Request Excel file closed** - results are saved into it after every row; if it is open the
   run stops with "close it in Excel".
3. B (developers) only: activate the venv in this terminal.

**Stop a run:** `Ctrl + C` (answer `Y` if asked "Terminate batch job"). Rows already finished keep
their result; the row in progress may be half done in SAP - check it, then rerun (Done rows are not
redone).

## Routing requests in SAP (in progress)

Built: routing (create in CA01, inactivate in CA02), components (CA02) and production versions
(MM02). OpCenter phase not built yet.

### Run all phases or one phase

`routing run` has three SAP phases. Without `--phase` all three run, in this order, each one for
all rows before the next starts:

| Phase | `--phase` | Add rows | Delete rows | Assign components rows |
|---|---|---|---|---|
| 1. Routing | `routing` | create routing in CA01 (copy from source) | inactivate routing in CA02 | - |
| 2. Components (BOM assignment) | `components` | assign components in CA02 | - | assign components in CA02 |
| 3. Production version | `pv` | create production version in MM02 | delete production version in MM02 | - |

```powershell
# all phases (routing -> components -> production version)
routing run "C:\path\requests.xlsx"

# one phase
routing run "C:\path\requests.xlsx" --phase routing       # 1. create / inactivate routing only
routing run "C:\path\requests.xlsx" --phase components    # 2. BOM component assignment only
routing run "C:\path\requests.xlsx" --phase pv            # 3. production version only

# several phases
routing run "C:\path\requests.xlsx" --phase components --phase pv

# combine with Action / rows
routing run "C:\path\requests.xlsx" --only add --phase pv     # production versions of Add rows only
routing run "C:\path\requests.xlsx" --rows 5-12 --phase routing
```

A later phase needs the earlier one done: components and pv use the group / group counter that
the routing phase writes into the row. Running `--phase pv` alone works for rows whose routing is
already `Done` (or whose `group` / `group counter` is filled). If an earlier phase `Failed` for a
row, its later phases are not run for that row - except a failed component allocation, which
does not stop the `pv` phase (the routing exists either way). On a rerun `Done` steps are final,
`Skipped` steps are planned again and `Failed` steps are retried (see [Output](#output-written-into-the-same-file)).
OpCenter is not a phase: run `routing opc ...` afterwards (see [All commands](#all-commands));
`--phase opc` is accepted but has no steps yet.

Every `routing run` (also `--dry-run`) writes **`IdealCycleTime`** on each Create row of the request
sheet: the mlxIdealCycleTime for OpCenter, same formula, work center efficiency lookup and excluded resources as
`routing opc add-tpm` (`opc/cycle_time.py`; Capacity = Shot/H, so x Tool Cavity). Rounded to a whole
number; `excluded resource` for C_RFE / C_RE / C_FE; blank when it cannot be calculated. Information
only: OpCenter is not updated.

### First test run, step by step

```powershell
routing run "C:\path\requests.xlsx" --dry-run          # 1. plan only, SAP untouched -> check the Plan sheet
routing run "C:\path\requests.xlsx" --rows 2 --slow    # 2. one row, slow, while watching SAP
routing run "C:\path\requests.xlsx"                    # 3. all rows
```

### Copy from another material (`refer_material`, `refer_group`, `refer_gc`)

Fill the `refer_*` columns by hand on an Add row to copy a routing of another material (columns:
"Copy source for Add" in [Request file](#request-file-columns-and-how-to-fill-them)); pick the source
from the "Copy source layouts" sheet of `Routing_template.xlsx`. Rules, checks and the new group:
[`docs/architecture.md` section 9](docs/architecture.md#copy-from-another-material).

| Option | Meaning |
|---|---|
| `--dry-run` | plan only: writes the **Plan** sheet (steps, layout, copy source, target routing, alt BOMs, skip reasons, warnings, errors); SAP is not touched |
| `--rows 5-12` / `--rows 5,7,9` | only these **Excel row numbers** (row 2 = first data row) |
| `--only add` / `delete` / `"assign components"` / `change` | only rows with this `Action` (`change` rows normally run with `routing run-change`) |
| `--phase routing` / `components` / `pv` | only this phase (repeat for several); default all, in that order; `--phase opc` is accepted but has no steps |
| `--slow` | wait after every SAP action, to watch / debug |
| `--sheet NAME` | request sheet (default: first sheet) |

If FILE is left out you are asked for it (drag & drop works).

### Request file: columns and how to fill them

One sheet (the first, or `--sheet NAME`), **one row per request**, column names in row 1 exactly as
below (case and spaces matter). Extra columns are ignored. A row that cannot be read gets
`RESULT_INPUT = Failed: <reason>` and nothing runs for it; the other rows go on.

**Always needed**

| Column | Meaning | Values |
|---|---|---|
| `Action` | what to do | `Add` (also `Create`), `Delete`, `Assign Components`, `Change` (change template, see below) |
| `Dept` | department: decides the operation layout, the routing name and the production version text | `MD` (molding), `STP` (stamping), `AS` (assembly), `PLT` (plating) |
| `Material` | the material the request is for (the routing is created / deleted for it) | material number, e.g. `5051096089` |
| `Resource` | machine / work center at operation 0020 | e.g. `MN15-09`, `PM2-A`; `MDTRIAL` etc. = trial routing |

How an existing routing is found (Add: "already exists"; Delete / Assign Components: which routing),
when `group` / `group counter` are blank: `Resource`, `Tool` and `Sorting/ Lubricant` must each be a
**work center in the routing's operation view** (any row, incl. the 0020/0010 die row); the routing
name is not used. On Add, Delete and Assign Components a **blank `Sorting/ Lubricant` = only
routings without a sorting step**, so fill it for a routing that has one (Delete of such a routing
with it blank = `Skipped: routing not found`). Details: `docs/verification.md` H.

**Add rows**

| Column | Meaning | Blank |
|---|---|---|
| `Tool` | mold / die (the 0020/0010 work center), part of the routing name | needed for MD and STP (else `Skipped: missing Tool for layout MD`); AS / PLT usually blank |
| `Capacity` | base quantity at 0020, **Shot/H** | row invalid: `Capacity missing` |
| `Tool Cavity` | cavities: final step = Capacity x Tool Cavity | needed for MD and STP |
| `Efficiency` | ME at 0020, e.g. `0.97` | not typed: the value copied from the source routing stays |
| `Utilization` | MU at 0020, e.g. `0.88` | same as Efficiency |
| `Sorting/ Lubricant` | YMHI work center after 0020 (molding with sorting / lubricant); also on **Delete** / Assign rows to find a routing that has this step | no sorting step (layout `MD`); filled = layout `MD_SORTING` |
| `Sorting/ Lubricant Capacity` | base quantity of that step | needed when `Sorting/ Lubricant` is filled (else row invalid) |
| `Alt Bom` | alternative BOM for components and production version: a number, `B2`, or `ALL BOM` (every active one) | `1` |
| `Assign Components` | allocate the BOM components after creating (CA02) | yes; `No` = skip (PLT never allocates) |

**Point at a routing (optional)**

| Column | Meaning |
|---|---|
| `group`, `group counter` | the exact routing (e.g. `M0510960` / `12`). For Delete / Assign Components when several routings match the Resource + Tool. The tool also writes them after creating a routing, so later phases find it |

**Copy source for Add (optional, filled by hand)**

| Column | Meaning |
|---|---|
| `refer_material` | material whose routing CA01 copies (another material, or the row's own); alone = the planner picks one of its routings |
| `refer_group`, `refer_gc` | the exact routing of `refer_material` to copy; fill both or neither (one alone = row invalid) |

Blank = the tool picks a routing of the row's own material (the older `COPY_FROM_GROUP` /
`COPY_FROM_GC`, same material, still work). A material **without a task list** needs them, else the
whole row is skipped. The source gets the same checks as the planner's pick. Rules:
[`docs/architecture.md` section 9](docs/architecture.md#copy-from-another-material).

**Change rows** (change template): `Unit`, `Before ...` / `After ...` values, `After Resource`,
`After Tool` - see [Change requests](#change-requests-new-capacity--cavity--me--mu).

**Only for the OpCenter commands:** `Priority` (read by `routing opc add-tpm`, not by `routing run`).

**Written by the tool - do not type here**

| Column / sheet | What it shows |
|---|---|
| `RESULT_ROUTING`, `RESULT_COMPALLOC`, `RESULT_MM02` | result per step: `Done` / `Done: ...`, `Skipped: <reason>`, `Failed: <reason>` (see Output) |
| `RESULT_INPUT` | the row could not be read, and why |
| `COPY_FROM_PLANNED` | the routing the planner chose to copy (information) |
| `ACTIVE_ALT_BOMS` | active alt BOM numbers of the material, e.g. `1, 3` or `none` (information) |
| `IdealCycleTime` | mlxIdealCycleTime for OpCenter, Add rows (information) |
| sheets **Plan**, **Run log** | the plan of the last run; one line per step run |

**Not used by `routing run`:** `SPM`, `MM Ratio`, and the columns of the removed checks `SKIP`,
`SKIP_REASON`, `ALT_BOM_COUNT` (can be removed from the template). Note: a second column with the same
name (e.g. two `Priority` columns) is ignored - only the first one is read.

**Typical workflow**
1. Fill one row per request (always-needed columns + the ones for the Action).
2. `routing run FILE --dry-run`: check the **Plan** sheet and the `Skipped` / `RESULT_INPUT` cells -
   e.g. `no task list - fill refer_material / refer_group / refer_gc`, `routing already exists ...`,
   `material status E3 ...` (any status starting with E), `missing Tool ...`, `same request as row N`.
3. Fix those rows (fill `refer_*`, correct a value, or leave the skip if it is right).
4. First time: one row with `--rows N --slow`, watching SAP. Then all rows.
5. Run the same command again after fixing: `Done` steps are final, `Skipped` steps are planned
   again, `Failed` steps are retried.

`Same Info` and Change Resource are backlog ([`docs/architecture.md` section 9, Backlog](docs/architecture.md#backlog-side-requests-on-top-of-the-backbone-decided-2026-11-18)).

### Output (written into the same file)

| Where | What |
|---|---|
| `RESULT_ROUTING` | CA01 create (Add) / CA02 deletion flag + status 1 (Delete) / CA02 new capacity (Change): just `Done` when SAP confirms the save, else `Done: save not confirmed (...)`; the full text is in the Run log |
| `RESULT_COMPALLOC` | component allocation (CA02), e.g. `Done: B1, B3` (counts per operation in the Run log) |
| `RESULT_MM02` | MM02 production versions created (Add) / deleted (Delete) |
| `RESULT_INPUT` | row not valid (reason) |
| `group`, `group counter` | routing key, filled when known |
| sheet **Plan** | the plan of the last run (replaced each run) |
| sheet **Run log** | one line per step: time, row, material, step, status, message |

Each result cell is `Done` / `Done: ...`, `Skipped: ...` or `Failed: ...`. **Re-running is safe**:
`Done` is final; `Skipped` steps are planned again (fixed input, e.g. filled `refer_*`, -> runs);
`Failed` steps are retried. The old UiPath `progress` column is not read. Full rules:
[`docs/architecture.md` 7.1](docs/architecture.md#71-progress-and-resume-replaces-uipaths-progress-column).

Re-using an Add row for Delete: clear `RESULT_ROUTING` / `RESULT_MM02` first, see
[`docs/verification.md` H.5](docs/verification.md#h-which-routing-a-row-means-delete-assign-components-already-exists-on-add).
Design and status: [`docs/architecture.md`](docs/architecture.md); what is checked / still open:
[`docs/verification.md`](docs/verification.md).

### Change requests (new capacity / cavity / ME / MU)

Change requests come on the form `4-OE-0001-04` (Before / After columns). The form is not run
directly: it is imported into a flat change template first (`templates/change_routing.xlsx`).

```powershell
# 1. form -> '<form> - change.xlsx' next to the form (the form itself is not changed)
routing import-change "C:\path\form.xlsx" --dept MD              # --sheet 20261126 when several sheets have rows

# 2. plan only, SAP untouched -> check the Plan sheet and RESULT_ROUTING
routing run-change "C:\path\form - change.xlsx" --dry-run

# 3. one row slowly, then all rows
routing run-change "C:\path\form - change.xlsx" --rows 2 --slow
routing run-change "C:\path\form - change.xlsx"

# empty template to fill by hand
routing change-template "C:\path\change.xlsx"
```

Without `--dept` the Dept column stays blank: fill it before `run-change`. Packing, Print Queue,
MM Ratio, Length of Break, Maintenance, Expected Completion Date and Changed Reason are dropped.

A row is **skipped** (reason in `RESULT_ROUTING`) when the routing is not found or several match,
Before and After Resource / Tool differ (not supported yet), the routing's whole operation overview
is not its layout's template ([`docs/operation_layouts.md`](docs/operation_layouts.md)) or its
machine / tool is not the row's Resource / Tool,
SAP does not have the Before values (e.g. `before capacity 900 ≠ SAP 837`), After = Before, or SAP
already has the After values. Otherwise CA02 types only base quantities and capacity / cavity /
ME / MU in Operation Details, then saves; work centers, texts and setup are never touched.

`run-change` also writes, OpCenter is not updated: `OPC_AFTER_CYCLE_TIME` (the value to enter,
same formula as `opc add-tpm`, from the After values) and `OPC_CURRENT_CYCLE_TIME` (what OpCenter
has today, for reference; `not found` / `several values` / `OpCenter not read` when there is no
single value).

## All commands

```powershell
routing list
routing run FILE [--dry-run] [--phase routing] [--only add] [--rows 5-12] [--slow] [--sheet S]
routing import-change FORM [--sheet 20261126] [--dept MD] [-o OUT]
routing run-change FILE [--dry-run] [--rows 5-12] [--slow] [--sheet S]
routing change-template OUT
routing check delete-status FILE [-o OUT]
routing check operation-values FILE [-o OUT] [--sheet Sheet1]   # aliases: operation-capacity, util-eff
routing check routings-by-tool FILE [-o OUT]
routing check tpm-exist FILE [-o OUT] [--sheet Sheet1]
routing check pv-count | pv-by-group | pv-by-attributes | pv-fallback FILE [-o OUT] [--sheet Sheet1]
routing check pv-exist FILE [-o OUT] [--sheet Sheet1]
routing opc add-tpm | add-workflow | compare-workflow | delete-tpm |
            update-tpm-priority  [-i INPUT] [-o OUTPUT]
```

If FILE is left out you are asked for it (drag & drop works). `-o` works on every check (default
depends on the check); `--sheet` is used only by the checks that read one sheet.

`pv-exist` checks whether the production version for each row's routing (`group` + `group counter`,
filled by `routing run`) and `Alt Bom` already exists. It adds `PV_FOUND` and
`PV_CHECK` (`Exists` / `Missing`; `ALL BOM` rows are not checked yet, only listed) and writes back
into FILE unless `-o` is given. Production version commands and rules:
[`docs/production_version.md`](docs/production_version.md).

`operation-values` checks the routing operations in one pass: base quantity at production /
sorting / final step, the standard values (setup, machine, labor must be `1.000 H` at 0020) and
efficiency / utilization. Rules, documented exceptions and known gaps:
[`docs/operation_values.md`](docs/operation_values.md). It replaces the former
`operation-capacity` and `util-eff` commands, which still work as aliases.

## Layout

| Folder | Contains |
|---|---|
| `src/routing/core/` | config (plant, connection name, paths), DB connections, cleaning, Excel I/O |
| `src/routing/data/` | SQL queries only, one file per topic, return DataFrames |
| `src/routing/model/` | plain data: enums, entities (routing, operation, production version + shared rules), requests, results |
| `src/routing/resolve/` | Snowflake rows -> entities |
| `src/routing/layouts/` | operation layouts per workflow type (AS, PLT, STP, MD, MD_SORTING) |
| `src/routing/sap/` | SAP GUI scripting: session, element ids, tables, screens (CA01, CA02, components, MM02) |
| `src/routing/steps/` | one class per SAP action (`CreateRouting`, `InactivateRouting`, `ChangeRouting`, `AllocateComponents`, production versions) |
| `src/routing/checks/` | stand-alone checks (business logic) |
| `src/routing/opc/` | OpCenter upload-file generators, see `docs/opc.md` |
| `src/routing/pipelines/` | `routing run`: plan, phases, recipes, Excel results; `change_import.py`: import-change (form -> template); `change.py`: run-change |
| `templates/` | empty change template (`change_routing.xlsx`) |
| `src/routing/cli.py` | the `routing` command |
| `sql/`, `docs/` | ad-hoc SQL / notebooks, notes |
| `archive/` | retired code kept for reference (`pre_uipath.py`, `pre_uipath_launcher.py`), not importable |
| `tests/` | `pytest` (no Snowflake needed) |
| `output/` | generated Excel files (git-ignored) |

Rules: imports only go downward (`cli -> pipelines -> steps -> (sap, layouts, resolve, opc) ->
(data, model) -> core`; checks use `resolve` / `data` / `model` / `core`; `docs/architecture.md`
section 5); queries use bound
parameters, never values pasted into SQL; plant / connection / paths come from `core/config.py`
or `.env` (`ROUTING_PLANT`, `SNOWFLAKE_CONNECTION`, `ROUTING_OUTPUT_DIR`).

### Use from other code

```python
from routing.checks.delete_status import check_routing_deleted_status

df = check_routing_deleted_status(df)   # DataFrame in, DataFrame out
```

Every check has a `run(path, ...)` wrapper that reads and writes Excel, and a DataFrame-in /
DataFrame-out function: `check_routing_deleted_status`, `check_routing_values`, `check_pv_exists`,
`find_work_centers` (routings-by-tool), `count_production_versions` / `lookup_by_group` /
`lookup_by_attributes` / `lookup_with_fallback` (pv checks), all `(df, conn=None, plant=PLANT)`; pass
`conn` to reuse one Snowflake connection. `check_tpm_exists(df)` reads OpCenter, no `conn`.

## Tests

```powershell
pytest
```

## Background: replacing UiPath

**Goal**: one Python tool runs the whole routing lifecycle (SAP + OpCenter files). UiPath is no
longer used for routing: `routing run` replaces it.

| Lifecycle | Steps (phases of `routing run`) |
|---|---|
| Create | CA01 copy a routing of the same material -> component allocation (CA02, all or one alt BOM) -> production versions (MM02) -> OpCenter TPM + workflow files |
| Delete | CA02 deletion flag + status 1 -> delete the production versions (MM02) -> OpCenter delete TPM / workflow |
| Assign Components | component allocation (CA02) on an existing routing |
| Later | change work center, rename routings / versions (design in `docs/architecture.md`); change capacity is built (`run-change`) |

**Docs**

| File | What |
|---|---|
| [`docs/architecture.md`](docs/architecture.md) | design, status, scope, backlog |
| [`docs/verification.md`](docs/verification.md) | what is checked / still open (the only checklist) |
| [`docs/uipath_flows.md`](docs/uipath_flows.md) | how the UiPath project worked (no longer used for routing; reference) |
| `docs/uipath/ui_elements.md`, `.csv` | SAP element ids taken from UiPath (regenerate: `tools/uipath_dump.py`, `tools/uipath_catalog.py`) |

**Decisions**

| Topic | Decision |
|---|---|
| SAP access | SAP GUI scripting from Python (as `SAP_automation`), not RFC / BAPI; SAP Logon connection `M04 [SSO]` |
| Input | one Excel file, one row per request, `Action` column; deletes run before creates |
| Copy source | a routing of the **same material**, chosen before the run from Snowflake (rules: `docs/verification.md` C), overridable per row; another material's routing with `refer_material` / `refer_group` / `refer_gc` (keyed in by hand) |
| Routing status | create: **4** = production / released (UiPath's label "status 1" is outdated); delete: deletion flag + **1** = inactive |
| Snowflake lag (~15 min) | existing data comes from Snowflake; anything created in the same run (new group / counter) is read from the SAP screen |

**SAP facts** (plant 1901, Snowflake `MLX_DATALAKE.MLX_SAP_ECC`)
- Delete fields: `PLKO.DELKZ = 'X'` = deletion flag, still in SAP and reactivatable;
  `DW_SOFT_DELETE_FLAG = 1` = gone from SAP (history only); `MAPL.LOEKZ` / `PLKO.LOEKZ = 'X'` =
  deleted. Example: 522690630 GC 15 flagged, still in SAP; GC 16 permanently deleted.
- Operation roles: production = 0020 (`PP01`, a few at 0030); sorting / lubricant = work center
  `YMHI*` after 0020 (`PP96`); final step = `PP94` only (last, 0030-0060); `ZP04` = trial routing.
  YMHI at 0020 is production (hi-coat, regrinding). Details: `docs/operation_values.md`.
- Standard values (`PLPO`): setup / machine / labor = `VGW01-03`, units `VGE01-03`, activity types
  `LAR01-03`; unit conversion `UMREZ` / `UMREN`.
- Production versions (`MKAL`): `VERID`, routing `PLNNR` + `ALNAL`, alt BOM `STLAL`, lock `MKSP`,
  valid `ADATU`-`BDATU`, text like `MF50-09 - L501330A B1`.
- Active alt BOM = `MAST.STLAN = 1` + `STKO.STLST = 01`, not soft-deleted. A **count** is not the
  numbers: active alt BOMs 1 and 3 give count 2.
