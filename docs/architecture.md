# Routing automation in Python - architecture (draft for review)

Status: **routing, components and pv phases built and run against SAP on test rows** (2026-11-19); opc phase not built. Open items: `docs/verification.md`.
Background, decisions and SAP facts: `README.md` (Background: replacing UiPath). UiPath behaviour being replaced: `docs/uipath_flows.md`.

## 0. Implementation status

| Part | Files | State |
|---|---|---|
| model | `model/` (enums, entities, requests, result, row_state) | built, tested |
| pipeline | `pipelines/run.py`, `recipes.py`, `workbook.py` (in the existing `pipelines/` folder, not a new `pipeline/`) | built, tested; `routing run FILE --dry-run` checked against Snowflake |
| SAP core | `sap/session.py`, `elements.py`, `table.py` | built, **not run against SAP** |
| routing phase | `sap/screens/ca01.py`, `ca02.py`, `operations.py`, `layouts/`, `resolve/routings.py`, `steps/routing.py` (`CreateRouting`, `InactivateRouting`, `ChangeRouting`) | built, fake-SAP tests; open element ids: `docs/verification.md` |
| components phase | `sap/screens/components.py`, `steps/components.py` (`AllocateComponents`) | built (screen code + 0030 / 0020 rule copied from `SAP_automation`), plan tested, **not run against SAP** |
| pv phase | `sap/screens/mm02.py`, `steps/production_version.py` (`CreateProductionVersion`, `DeleteProductionVersion`), `data/bom.alt_bom_numbers` | built (MM02 create copied from `SAP_automation`; delete button confirmed in 4 UiPath flows), plan tested + dry run on Snowflake |
| opc phase | - | not built |

Scope = the UiPath files the user runs (`docs/uipath_flows.md` 1.1) and what they invoke:

| UiPath | Python | State |
|---|---|---|
| `create_routing_as` / `_plt` / `_stamping` / `_mold` + `nested_find_copy_routing`, `find_valid_routing_tocopy` | Action `Add`, layouts AS / PLT / STP / MD / MD_SORTING, `CreateRouting` | built |
| `create_routing_sameinfo` | - | **backlog**: not in the code (removed 2026-11-18), design in section 9 |
| `assign_bom_activity` (inside create) | `AllocateComponents` | built |
| `bom_assign/main_bom_assignment` + `choose_routing_allocate_bom` | Action **`Assign Components`** -> `AllocateComponents` on an existing routing | built (2026-11-18) |
| `change_routing/inactive_routing` | Action `Delete` -> `InactivateRouting` | built |
| `production_version_main`: Add (`add_pd`, `add_production_detail`), DELETE (`delete_production_version`) | `CreateProductionVersion`, `DeleteProductionVersion` | built |
| `change_resource` | - | **backlog**: planned as Delete old + Create new (section 9) |
| `change_capacity`, `change_capacity_molding` | Action **`Change`** -> `ChangeRouting` (change template, `routing import-change` / `run-change`) | built (2026-12-02), fake-SAP tests + dry run on Snowflake / OpCenter; **not run against SAP** |
| `delete_pd_textdesc`, `delete_all_pd`, `delete_product_version`, `delete_routing`, `change_wc_sap`, `change_routing/choose_routing` | - | **out of scope** (not run / not invoked by the files above) |

Change (request form `4-OE-0001-04`, Before / After): `routing import-change FORM [--dept MD]` writes a
flat change template next to the form (the form is never changed; packing / print queue / MM ratio /
break / maintenance / completion date / reason columns are dropped). `routing run-change FILE` plans and runs only the routing
phase: the routing is found like Delete; skipped when Before Resource / Tool != After (not supported yet,
verification.md), when its whole operation overview is not the layout's template (`check_layout_fit`,
docs/operation_layouts.md; molding sorting shape taken from the routing) or its machine / tool is not
the row's Resource / Tool, when SAP (PLPO via `data/operation_values`) does not have the Before capacity / cavity /
ME / MU / final qty, when After = Before or when SAP already has the After values. CA02 types only base
quantities and the capacity Operation Details (base qty, cavity, ME, MU), never work centers, texts or
setup. Afterwards `OPC_AFTER_CYCLE_TIME` (add-tpm formula on the After values, `opc/cycle_time.py`)
and `OPC_CURRENT_CYCLE_TIME` (OpCenter today, reference only, no comparison) are written to the same
sheet; OpCenter itself is not updated. Create rows get the same calculation on their own values:
`IdealCycleTime` on the request sheet, written by every `routing run` after planning (also dry run;
`pipelines/cycle_time_columns.py`, shared with the Change output).

Assign Components (UiPath `main_bom_assignment`): the routing is found like Delete (group / group
counter, else resource + tool + sorting; several matches -> skip, never guess; flagged -> skip);
alt BOM from `Alt Bom` (number or ALL BOM). UiPath only ran rows with `ALT_BOM_COUNT = 2` and always
alt BOM 2; that filter is dropped.

**Verification checklist** (what is checked, what is still open, popup branching, element ids,
copy source rules, blank values, final step): **[docs/verification.md](verification.md)** - the only place.

Production versions (pv phase):
- **Create**: one version per wanted alt BOM **that has none yet** on the routing. `ALL BOM` =
  the material's **real active alt BOM numbers** (`data/bom.alt_bom_numbers`, not the count), minus
  the ones that already have a version -> a partly done routing is completed, never duplicated
  (solves the ALL BOM concern of `docs/production_version.md`; example: M5013300/34 has B1 + B2 ->
  only B3 planned). Text = routing description + ` B<n>` (STP / stamping: no ` B<n>`, just the
  description; the alt BOM is still set in the version), shortened like `SAP_automation` (drop
  ` - <material>` when over 40). Next number = highest below 5000 + 1. Trial routings: no version.
- **Delete**: the versions of the routing found by the routing phase, **by version number from
  Snowflake** (UiPath matched text). Order inside a Delete row follows the phases: the routing is
  inactivated first, then its versions are deleted (earlier assumption "versions first" dropped).
- A routing created in this run is not in Snowflake yet: components / pv use the in-memory routing
  from `CreateRouting`; on a rerun within ~15 min it is rebuilt from the row's layout description.

Components phase:
- Only Create rows whose layout allocates components (not PLT) and `Assign Components` not "No";
  one CA02 pass per alt BOM (one alt BOM, or every active one for ALL BOM), alt BOM picked by value.
- Rule copied as is: packaging -> 0030, lubricant -> 0030 when the 0030 work center is YMHI /
  YMHI-1, else 0020; only unassigned rows are touched (safe to rerun).
- Only the visible page of the component table is read (as `SAP_automation`); a warning is written
  when the table has more rows.

Choices made while building:
- **Planning reads all routings of the input materials once** (`data/routing.routing_operations`:
  status, deletion flag, operations), then decides per row with the entity methods (section 5.5):
  existing routing (matching rule on the operation view's work centers, active before flagged), copy source (status 4, not
  flagged, not TRIAL, layout-compatible first, then same resource, then newest counter), group size.
- **Create skips** when the routing already exists (`routing already exists G/C`) or is
  deletion-flagged (`routing inactive G/C, untick the deletion flag`); the key is still kept for
  later phases.
- **Delete never guesses**: the routing is found by the matching rule (Resource, Tool and
  Sorting / Lubricant are work centers in the routing's operation view, since 2026-12-15; blank
  sorting = a routing without a sorting step, `docs/verification.md` H.2), or by `group` / `group counter` when
  filled. `Dept` stays required on Delete rows.
  Some departments (e.g. **PLT**) have no tool or lubricant to tell routings apart, so when more
  than one active routing matches, the row is skipped with `N routings match (G/C, ...), fill
  group / group counter` instead of deleting the first match.
- **Copy source**: rules in `docs/verification.md` C (a source with the wrong sorting shape or
  whose whole operation overview is not the layout's template is never copied, docs/operation_layouts.md).
- **Copy source override**: the planner writes its pick to `COPY_FROM_PLANNED` (information only).
  To copy from another routing, fill `refer_material` / `refer_group` / `refer_gc` (the older
  `COPY_FROM_GROUP` / `COPY_FROM_GC` still work for the same material); only the user fills these,
  so the planner's own pick never becomes a fixed override. An override must still be a valid
  source (status 4, not flagged, not TRIAL, sorting shape, layout fit), else the row is skipped.
  Since 2026-12-15 the source may be a routing of **another material** (section 9, "Copy from
  another material"; columns in README "Request file").
- **TRIAL** (decided 2026-11-17): a TRIAL / MDTRIAL routing is **never a copy source**
  (`Routing.can_be_copied`). Since 2026-11-18 a normal resource only matches normal routings and a
  trial resource only trial ones (`MaterialRoutings.matching`, `docs/verification.md` H.3).
- **Request params** (renamed from "spec" 2026-11-17, to avoid confusion with the OpCenter / TPM
  `Spec` column): `Request` = common columns, `request.params` = what one action needs
  (`CreateParams`: capacity, cavity, eff, util, sorting, alt BOM; `DeleteParams`: nothing yet).
- **CA01 saves without component allocation**: components are their own phase (section 4.1).
- **A failed step** resets SAP (`/n`, no save), is written as `Failed: ...` and blocks the later
  phases of that row; the file is saved after every row and the run stops if it cannot be saved
  (Excel open), so no SAP work goes unrecorded.

### 0.1 Why the copy source is chosen before the run (not in the SAP popup)

CA01 "Copy from" needs one existing routing of the **same material** to copy. UiPath picks it
**inside the SAP popups** while the run is going: first row with status 4, not `TRIAL`, `YMHI` in
the text when the request has sorting (`uipath_flows.md` 3.2). Python picks it **in the planner,
from Snowflake, before SAP is touched**, with the same conditions, and CA01 then selects exactly
that group + counter in the popup. Reasons:

| | UiPath (pick in the popup) | Python (pick in the planner) |
|---|---|---|
| visible before it happens | no - known only after the routing is created | yes - Plan sheet and `COPY_FROM_*` columns, also in `--dry-run` |
| can be changed by the user | no | yes - type another group / counter |
| checks the copied operations fit the layout | no - wrong source = values typed on the wrong rows | yes - `check_layout_fit`: whole overview incl. sub-operations = layout template (docs/operation_layouts.md) |
| how the row is picked | by position: first matching row on the visible page | by value: group + counter, through all pages |
| nothing matches | clicks row -1, the run stops | row skipped / warned with a reason, other rows go on |
| choice between several valid sources | always the first one | only sources that fit the layout; ranked: same resource, newest counter |

What stays the same: status 4, no TRIAL / MDTRIAL, YMHI when sorting. Normally the source is a
routing of the same material; with `refer_material` it is another material's, chosen by the user
and checked the same way (section 9).
Risk: Snowflake is ~15 min behind SAP, so a routing changed in the last minutes can be chosen
wrongly; CA01 fails safely in that case (source not in the popup -> step `Failed`, nothing saved).

### 0.2 Overlap with existing checks (review 2026-11-17)

"Which routing does this Excel row mean?" was implemented six times, with different rules
(`checks/routing_condition.py` removed 2026-12-15, the run does this check while planning):

| Where | Resource matched on | Tool / sorting | TRIAL excluded | Deletion flag |
|---|---|---|---|---|
| `checks/routing_condition.py` (removed) | **work center of an operation** (`CRHD.ARBPL`), exact | description contains Tool, WorkCenter, Sorting | no | active wins (SKIP 3) |
| `checks/operation_values.py` | work center, exact | description contains Tool | no | not read |
| `checks/delete_status.py` | work center at 0020, exact | - | no | reported |
| `checks/routings_by_tool.py` | - | description contains Tool | no | - |
| `checks/production_version.py` (by attributes) | work center set of the version | **PRT** (tool / lubricant assigned to the operation) | no | - |
| `resolve/routings.py` (first version) | description contains resource | description contains tool / sorting | yes | active wins |

The first version of the resolver was a seventh variant; it now uses the routing condition rule
(resource = real work center) through the shared entity methods below.

**Progress (2026-11-17):** section 5.5 is built for the first part:
- the rule now lives once on the entities: `Routing.matches` (= the routing condition rule; since
  2026-12-15 it matches Resource, Tool and Sorting / Lubricant as work centers of the operation
  view instead of the description, `docs/verification.md` H.2),
  `Routing.operation(role)`, `Routing.can_be_copied`, `MaterialRoutings.matching / copy_source /
  group_size`, `MaterialVersions.on / has / missing / next_number`, `ProductionVersion.text_for`;
- switched to it: `checks/routing_condition.py` (removed 2026-12-15), `checks/pv_exist.py` (also uses `AltBomChoice`),
  the planner (`steps/routing.py`), `layouts/select.check_layout_fit`;
- **before / after on real data**: both checks gave identical output for the same input
  (8 routing condition rows incl. inactive / not at plant, 4 pv rows incl. ALL BOM / blank group);
- still own logic, to switch next (each with a before / after run): `checks/operation_values.py`
(matching + roles: final = PP94 only in both, ZP04 = trial routing, see `docs/operation_values.md` gap 3), `checks/delete_status.py`,
  `checks/routings_by_tool.py`, `checks/production_version.py` lookups.

Other overlaps:
- `data/routing.routing_operations` (new) returns a superset of `deleted_status_0020`
  (`routings_with_resource` is kept as reference only since `checks/routing_condition` was removed, 2026-12-15).
- `checks/pv_exist` Alt Bom parsing: **done**, uses `AltBomChoice.parse`.
- Operation roles: `checks/operation_values.pick_operations` (0020 / YMHI / PP94) and
  `layouts/select.check_layout_fit` (YMHI / PP94) define the same roles in two places (same rules now).
- Future pv phase must reuse `data/production_version.by_routing` and `data/bom` (not new queries).

---

## 1. The idea in plain words

You give the tool **one Excel file**. Each row is one request: "create this routing", "delete that
routing", later "change capacity", and so on.

The tool works in **phases**, always in the same order:

| # | Phase | What happens | SAP transaction |
|---|---|---|---|
| 1 | `routing` | create, change or inactivate the routing | CA01 / CA02 |
| 2 | `components` | allocate BOM components to operations (optional) | CA02 |
| 3 | `pv` | add or delete production versions | MM02 |
| 4 | `opc` | build the Tool Plan Matrix and workflow upload files | none (Excel) |

You can run **all phases**, or **only some** of them. Every phase reads what earlier phases wrote
in the same Excel file, so phases can also run on different days.

For every row the tool **first plans, then acts**:

1. **Plan**: read the row, look up SAP data in Snowflake (does the routing exist, which routing to
   copy from, which alt BOMs, which production versions already exist) and decide which steps it
   will do. The plan is written to a **Plan** sheet. With `--dry-run` it stops here, so you can
   check the plan before SAP is touched.
2. **Act**: run the planned steps in SAP, write the result of each step to the row, and save the
   file after every row, so a crash or a rerun never repeats work that already succeeded.

### Create (Add row), step by step (as built 2026-12-15)

Planning (Snowflake only, `CreateRouting.plan`; the first matching line decides):

| # | Check | Outcome |
|---|---|---|
| 1 | material status starts with E | whole row skipped (`material status E3 ...`) |
| 2 | a routing of the material already matches Resource + Tool (+ sorting) | `routing already exists G/C` (or `inactive ..., untick the deletion flag`); components / pv go on with it |
| 3 | the material has **no task list** and `refer_*` is blank | whole row skipped: `no task list - fill refer_material / refer_group / refer_gc` |
| 4 | layout inputs (Tool, Tool Cavity, sorting capacity, name length) | skipped with the missing value |
| 5 | copy source: `refer_group` / `refer_gc` given -> that routing; `refer_material` only -> best routing of that material; all blank -> best routing of the row's material | the source must be status 4, not flagged, trial rule, sorting shape, `check_layout_fit`; else skipped with the reason |
| 6 | group of the new routing: same material -> the source's group; another material -> the row material's group (several -> skipped); no task list -> new group = Dept letter + first 7 characters | written to the plan (`target_group` / `new_group`), the new group also as a Plan warning |

Then in SAP (`CreateRouting.run`, CA01): initial screen with the row's material + plant (+ the new
group in `ctxt[5]` when there is no task list) -> Copy from -> "Entry Option: Group" (the target
group, only when the material has task lists) -> "Select Object to be Copied" (the source material)
-> copy list (source group + counter) -> BOM popup (the row's alt BOM) -> header (description,
status 4; the new group / counter are read here) -> work centers, base quantities, details -> save.
Afterwards `AllocateComponents` (CA02) and `CreateProductionVersion` (MM02) use the new group /
counter. Field-by-field: section 9 "Copy from another material"; skip reasons: section 4.

## 2. How you run it

```powershell
routing run FILE                                  # all phases
routing run FILE --dry-run                        # plan only, nothing written to SAP
routing run FILE --phase routing                  # only create / change / inactivate routings
routing run FILE --phase components               # only component allocation
routing run FILE --phase pv                       # only production versions
routing run FILE --phase routing --phase pv       # several phases
routing run FILE --only add                       # only rows with Action = Add (also: delete, "assign components")
routing run FILE --rows 5-12                      # only these Excel rows (for tests)
```

Rules:
- Phases always run in the order of section 1, whatever order you type them in.
- A row only gets the phases that **apply** to it, e.g. PLT has no component allocation and a
  Delete row has no `components` phase (section 4).
- A step that already succeeded (its result column says `Done`) is skipped on a rerun.

## 3. How data passes between phases

Everything a phase needs about "which routing" is the **routing key**:
`Material + group + group counter` (e.g. `5013300800 / M5013300 / 34`).

```
          Excel row (input)                    Plan sheet / row columns (written)
          â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€                    â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
          Action, Material, Resource,   â”€â”€â–º    plan:    COPY_FROM_GROUP, COPY_FROM_GC, ALT_BOMS, STEPS
          Tool, Dept, Capacity, Alt Bom,       results: group, group counter      (routing phase)
          Tool Cavity, Sorting, ...                     RESULT_ROUTING            (routing phase)
                                                        RESULT_COMPALLOC          (components phase)
                                                        RESULT_MM02               (pv phase)
                                                        RESULT_OPC                (opc phase)
```

Where a phase gets the routing key:

| Situation | Routing key comes from |
|---|---|
| `routing` phase creates the routing in this run | the SAP screen (CA01 shows the new group / counter), written to `group`, `group counter` |
| a later phase runs in the same run | the row (just written by the routing phase) |
| a later phase runs on its own, another day | the `group` / `group counter` columns in the file; if blank, looked up in Snowflake by the planner |
| Delete rows | looked up in Snowflake before SAP is touched (the routing has existed long enough) |

So phases never talk to each other directly. They share **one row object**, and the row is saved
to Excel after each step.

## 4. Which steps a row gets

Steps per phase and action (âœ“ = the step applies; conditions in brackets):

| Phase | Create | Delete | Change capacity (later) | Change work center (later) |
|---|---|---|---|---|
| routing | `CreateRouting` (CA01, copy from the same material, or `refer_material`) | `InactivateRouting` (deletion flag + status 1) | `ChangeCapacity` | `ChangeWorkCenter` |
| components | `AllocateComponents` (only some rows, see 4.1) | - | - | - |
| pv | `CreateProductionVersion` (for the alt BOM, skip if it exists) | `DeleteProductionVersion` | - | `RenameProductionVersion` |
| opc | `AddTpm`, `AddWorkflow` | `DeleteTpm`, `InactivateWorkflow` | `UpdateTpmCycleTime` | - |

Order inside a run: **all deletes first, then creates** (a resource / tool swap often has both for
one material). Inside a Delete row: the routing is inactivated first, then its production versions
are deleted (phase order; section 0).

**Whole-row skips** (decided while planning, Snowflake only; every step of the row is `Skipped` with
the same reason and nothing is opened in SAP):

| Case | Reason in the result cells | Code |
|---|---|---|
| material status starting with **E** (E1, E2, E3, ...) | `material status E3 (not active in this plant)` | `pipelines/run.skip_reason` |
| Add, material has **no task list** and no `refer_*` | `no task list - fill refer_material / refer_group / refer_gc` | `steps/routing.NO_TASK_LIST`, later steps via `production_version.no_routing_reason` |

Other skips stop only the routing step. The later steps then either work on the existing routing
(`routing already exists G/C`, Add: components / pv use it) or skip because there is no routing:
`routing inactive G/C, untick the deletion flag`, `missing Tool for layout MD`, a copy source that
fails a check (`refer ... not found`, `... must be a routing with a YMHI sorting step`, `copy source
... does not fit MD`), `<material> has routings in N groups ...` (another material's source, section 9).

### 4.1 Component allocation is not a fixed follow-up of the routing phase

`AllocateComponents` only applies to some rows; `applies()` decides, so it never runs just
because the routing phase ran:

| Case | Component allocation | Why |
|---|---|---|
| Create, MD / AS / STP | yes (one alt BOM or each alt BOM) | new routing uses the material's existing BOM |
| Create, **PLT** | **no** | plating needs a **new BOM** for the new routing, so there is nothing to allocate from the existing BOM |
| Delete (inactivate in CA02) | no | routing is set inactive, components are left as they are |
| Change (capacity, work center, names) in CA02 | no | the operations stay, components are not touched |
| Create with `Assign Components = No` in the file | no | user opt-out |

**Future (not designed yet, logged 2026-11-17): new BOM for plating.** Creating a PLT routing
will need a `CreateBom` step (CS01) before components are allocated to the new routing.
`SAP_automation\change_bom\bom_create.py` / `bom_create_main.py` already create BOMs in CS01. Open
questions for then: which components / quantities the new BOM gets, which alt BOM number SAP
assigns (`get_created_alt_bom`), and whether allocation then runs on that new alt BOM.

Adding a future feature = write one step class + add one line to this table (the `RECIPES` dict,
section 6.5). Nothing else changes.

## 5. Folders and files

As built (2026-11-19). **new** = added for the SAP automation; *(planned)* = designed, not built.
Visual view of the same tree: [`structure.html`](structure.html).

```
src/routing/
  cli.py                        routing run | check | opc | list
  core/                         existing: config, Snowflake / SQL Server, Excel helpers
  data/                         existing: SQL only (Snowflake); + material.py (MARC status)
  checks/                       existing: stand-alone checks (still usable on their own)
  opc/                          existing: TPM / workflow file generators

  model/            new         plain data, no SAP, no Snowflake (section 5.1)
    enums.py                    Action, Dept, OperationRole, Status, PHASES
    entities.py                 what exists in SAP: RoutingKey, Routing, Operation, ProductionVersion,
                                MaterialRoutings, MaterialVersions + the shared rules (section 5.5)
    requests.py                 what the user asks, one per Excel row: Request + CreateParams, AltBomChoice
    result.py                   StepResult
    row_state.py                RowState: request + plan + results

  sap/              new         SAP GUI scripting only, no business rules
    session.py                  connect, status bar, warnings, popups, reset without saving
    elements.py                 every SAP element id in one place
    table.py                    table cells, paging, find_row
    screens/
      ca01.py                   initial screen, copy-from popups, alt BOM, header data
      ca02.py                   open routing, group popup, header list (by group + counter), inactivate, save
      operations.py             operation overview + operation details, missing setup check
      components.py             component allocation, choose alternative BOM (by value)
      mm02.py                   production version list: add, delete

  layouts/          new         production workflow types as data (section 5.2)
    catalog.py                  LAYOUTS: AS, PLT, STP, MD, MD_SORTING
    select.py                   layout_for, description, operation_values, check_layout_fit

  resolve/          new         Snowflake rows -> entities (uses data/)
    routings.py                 load / load_versions / load_alt_boms -> MaterialRoutings, MaterialVersions,
                                active alt BOM numbers (data/bom.alt_bom_numbers); copy source, routing
                                key and existing versions are entity methods (5.5)

  steps/            new         one class per SAP / file action: plan() + run()
    base.py                     Step interface, Context (Snowflake + SAP session, caches)
    routing.py                  CreateRouting, InactivateRouting
    components.py               AllocateComponents
    production_version.py       CreateProductionVersion, DeleteProductionVersion

  pipelines/                    existing folder, new files for the run
    run.py          new         plan rows, run phases, safe_run, RunSummary (planner + runner in one)
    recipes.py      new         RECIPES (Action -> steps); PHASES order is in model/enums.py
    workbook.py     new         read rows, RESULT_ columns, Plan + Run log sheets, save after each row
    (pre_uipath.py archived 2026-11-27 to archive/, UiPath no longer used)

  (planned) departments.py      DEPARTMENTS: per Dept its layouts + OpCenter rules (section 5.3)
  (planned) opc/rules.py        OpCenter rules per department (moved out of add_tpm.py)
  (planned) steps/opc.py        AddTpm, AddWorkflow, DeleteTpm, InactivateWorkflow (wrap opc/)
  (planned) steps/routing.py    + ChangeCapacity, ChangeWorkCenter
```

Import rule (as today, downward only):
`cli -> pipelines -> steps -> (sap, layouts, resolve, opc) -> (data, model) -> core`.
`sap/` never imports Snowflake code and `resolve/` never touches SAP, so each can be tested alone.

`SAP_automation\change_bom` already has working code for CA02, component allocation and MM02. It
is **copied** into `sap/` (section 5.4), not moved and not imported.

### 5.1 Modelling: three kinds of objects, kept apart

| Kind | Answers | Examples | Changes during a run? |
|---|---|---|---|
| **Request** | what does the user want? (one per Excel row) | `Request(action=Create, spec=CreateParams(...))` | no (frozen) |
| **Entity** | what exists in SAP? | `Routing`, `Operation`, `ProductionVersion`, `RoutingKey` | no; read from Snowflake or the SAP screen |
| **Result** | what happened? | `StepResult(Done, "0006 (B2)")` | one per step |

`RowState` ties them together for one row and is what flows through the phases.

Steps (`CreateRouting`, `CreateProductionVersion`, ...) are **actions, not data**: there is no
data class per step. A step reads the request + entities and returns a result.

Compared with `SAP_automation\change_bom\models.py`: its `Routing` and `ProductionVersion` mix
the three kinds in one class (SAP data + work item + `status` / `message`). Here the SAP part
becomes the entity (same fields: material, group, counter, description, alt BOM, deleted ...),
`status` / `message` move to `StepResult`, and counts like `unassigned` move to the plan of the
step that needs them. That keeps entities reusable by checks, steps and the OpCenter side.

Per action, only what differs is a separate class (a **spec**): `CreateParams` (capacity, cavity,
eff, util, sorting, alt BOM), `DeleteParams`, later `ChangeCapacityParams` (capacity after),
`ChangeWorkCenterParams` (resource before / after), `RenameParams`. The common part (row, action,
material, dept, resource, tool) is in `Request`. A new action = one new spec + its steps.

### 5.2 Production workflow types (layouts): a mapping, yes

The operation overview differs per department because the production workflow differs, and one
department can have more than one (MD without / with sorting today; more may exist). So the key
of the mapping is the **workflow type**, not the department:

| Layout id | Used when | Operations (role per overview row, from `uipath_flows.md` 4.2, to be confirmed) |
|---|---|---|
| `AS` | Dept AS | production |
| `PLT` | Dept PLT | production (no component allocation) |
| `STP` | Dept STP | production, tool, final |
| `MD` | Dept MD, no sorting | production, tool, final |
| `MD_SORTING` | Dept MD + sorting given | production, tool, sorting, final |

Each layout lists its operations by **role** (`PRODUCTION`, `TOOL`, `SORTING`, `FINAL` - the
same roles `checks/operation_values.py` uses) and, per role, the overview row, what goes into the
work center, base quantity formula and detail fields. Steps never use row numbers directly; they
ask the layout: `layout.row(OperationRole.PRODUCTION)`. Then:
- create fills every role of the layout,
- change capacity sets the base quantity of the roles that carry capacity,
- change work center sets the work center of `PRODUCTION`,
with **one** table to fix when a screen differs.

`layout_for(request, copy_source)` picks the layout: the department + request features
(sorting given). Because CA01 copies an existing routing, the planner also checks that the copy
source has the operations the layout expects (from Snowflake `PLPO`) and writes a warning to the
Plan sheet if not, before SAP is touched. A new workflow type = one new entry in `LAYOUTS`
(+ one line in `layout_for` if it needs a new condition).

The copy-source check is **agreed** (2026-11-17).

### 5.3 Department rules on the OpCenter side: registered together, stored apart

Departments also differ in OpCenter (`docs/opc.md`, `add_tpm.py`): ideal cycle time is
MD = capacity x efficiency, AS = capacity x utilization, STP / PLT = capacity x efficiency x
utilization (tool given -> lookup file, tool blank -> Excel); sorting / lubricant rows have their
own cycle time and Spec rule.

SAP screen layout and OpCenter rules change for different reasons, so they live in different
modules, but one registry shows everything about a department:

```python
# departments.py - the only place that says what a department is
@dataclass(frozen=True)
class DeptProfile:
    layouts: tuple[str, ...]      # ids in layouts/catalog.py, picked by layouts/select.py
    opc: "OpcRules"               # from opc/rules.py


DEPARTMENTS = {
    Dept.MD:  DeptProfile(layouts=("MD", "MD_SORTING"), opc=OPC_RULES["MD"]),
    Dept.AS:  DeptProfile(layouts=("AS",),              opc=OPC_RULES["AS"]),
    Dept.STP: DeptProfile(layouts=("STP",),             opc=OPC_RULES["STP_PLT"]),
    Dept.PLT: DeptProfile(layouts=("PLT",),             opc=OPC_RULES["STP_PLT"]),
}
```

| What | Where | Used by |
|---|---|---|
| SAP operation screen per workflow type | `layouts/catalog.py` | SAP steps |
| OpCenter rules per department (cycle time formula, eff / util source, Spec rule) | `opc/rules.py` | `add_tpm`, later `UpdateTpmCycleTime` |
| shared values (capacity, capacity x cavity, eff, util) | one helper on the request spec | both, so SAP base quantity and TPM cycle time cannot drift apart |

`opc/add_tpm.py` keeps its output; its inline department branches move to `opc/rules.py`
(refactor, testable against today's output). A new department = one `DEPARTMENTS` entry + a layout
and / or OpCenter rule only where it differs.

### 5.4 Reusing `SAP_automation\change_bom`: copy, not move or import

| Option | How | For | Against |
|---|---|---|---|
| Move | cut the code out of `SAP_automation`, `SAP_automation` imports it back from `routing.sap` | one copy of the code | changes `SAP_automation`, which must stay as it is (`README.md` Background); its BOM scripts (`bom*.py`) break if the move goes wrong |
| Import | `routing.sap` calls `change_bom` modules directly (`sys.path` or a path dependency) | no duplicated code, fixes in one place | `change_bom` is flat scripts, not a package (no `pyproject.toml`); its names `config`, `workbook`, `utils`, `models` clash with ours; screen code is mixed with Excel / Snowflake / status handling (`models.py`), which breaks the rule "`sap/` has no business rules"; a change there can silently break a routing run |
| **Copy** (chosen) | copy only the screen code into `sap/`, adapt it to `session.py` / `elements.py` / `model/` | `SAP_automation` untouched and keeps running; `sap/` stays clean and testable; no hidden dependency | two copies; a fix in one must be copied to the other by hand |

What is copied (source -> target):

| From `change_bom` | To | Only the SAP part |
|---|---|---|
| `connect.py` (`get_session`) | `sap/session.py` | connect, wait, status bar, popups |
| `routing.py` (`open_routing`, `select_group`, `open_header_row`, `find_row`, `get_cell_text`) | `sap/screens/ca02.py` | open by group + counter, page through tables |
| `routing.py` (component allocation, choose alt BOM by value) | `sap/screens/components.py` | find alt BOM row by value (col 19), assign components |
| `production_version.py` (open material, read versions, next number, enter, save, popups) | `sap/screens/mm02.py` | without the Excel / skip-previous logic, which goes to `steps/` and `pipelines/` |
| element ids used in the files above | `sap/elements.py` | one place |

Not copied: `models.py`, `workbook.py`, `reader.py`, `config.py`, `routing_main.py`, `routing_sf.py`,
`bom*.py`, `update_*.py` (Excel, Snowflake and BOM work have their own place here or are out of scope).

Rules for the copy:
- each copied function gets a one-line comment `# from SAP_automation/change_bom/<file>.py:<function>`,
  so the twin can be found when a fix is needed;
- known problems in `change_bom/docs/TODO_bug.md` are checked before copying, not copied blindly;
- `SAP_automation` stays as it is; once the routing run replaces it for CA02 / MM02 work, its copies
  can be retired (open point, section 9).

### 5.5 Entities with behaviour + one shared matcher (first part built, see 0.2)

Today `Routing` / `ProductionVersion` are plain data and the rules about them are free functions
spread over `resolve/`, `layouts/select.py` and five checks (section 0.2). Proposal: put each rule
on the class it is about, once, and let checks, planner and steps call the same method.

```python
# model/entities.py
@dataclass(frozen=True)
class Routing:
    key: RoutingKey
    description: str = ""
    status: str = ""
    deleted: bool = False
    operations: tuple[Operation, ...] = ()

    @property
    def is_trial(self) -> bool: ...            # "TRIAL" in description (covers MDTRIAL)
    @property
    def is_production(self) -> bool: ...       # status 4, not deleted, not trial -> may be copied

    def matches(self, resource, tool="", sorting="") -> bool:
        """THE rule (2026-12-15): resource, tool and sorting are work centers somewhere in the
        operation view (main + sub-operations); exact_sorting: blank sorting = no sorting step."""

    def operation(self, role: OperationRole) -> Operation | None:
        """THE role rule (from checks/operation_values): production 0020, sorting YMHI after it,
        final PP94 = last operation (ZP04 = trial routing, never final)."""

    def fits(self, layout) -> list[str]:        # today: layouts.select.check_layout_fit
        ...


@dataclass(frozen=True)
class MaterialRoutings:                         # all routings of one material (from Snowflake)
    material: str
    routings: tuple[Routing, ...]

    def matching(self, resource, tool="", sorting="") -> list[Routing]: ...   # active first, newest first
    def group_size(self, group) -> int: ...
    def copy_source(self, request, layout) -> Routing | None: ...


@dataclass(frozen=True)
class ProductionVersion:
    material: str
    version: str
    routing: RoutingKey
    alt_bom: int
    text: str = ""
    locked: bool = False

    @staticmethod
    def text_for(routing: Routing, alt_bom: int, bom_suffix=True) -> str: ...   # "<description> B<n>" (STP: no B<n>), 40-char check


@dataclass(frozen=True)
class MaterialVersions:                         # all production versions of one material
    material: str
    versions: tuple[ProductionVersion, ...]

    def on(self, key: RoutingKey) -> list[ProductionVersion]: ...
    def has(self, key, alt_bom) -> bool: ...                   # today: checks/pv_exist
    def missing(self, key, alt_boms) -> list[int]: ...         # ALL BOM concern (production_version.md)
    def next_number(self) -> str: ...                          # max below 5000 + 1, "0000" format
```

Who uses what afterwards:

| Rule | Method | Used by |
|---|---|---|
| which routing a row means | `MaterialRoutings.matching` / `Routing.matches` | operation_values, delete_status, planner (create / delete) |
| operation roles | `Routing.operation(role)` | operation_values, `Routing.fits`, later change capacity |
| copy source | `MaterialRoutings.copy_source` | CreateRouting |
| version exists / missing | `MaterialVersions.has` / `missing` | pv_exist, CreateProductionVersion |
| Alt Bom parsing | `AltBomChoice.parse` | requests, pv_exist |

Checks keep their pandas input / output (Excel columns stay the same); only the decision inside
moves to the entity. Each check is changed with a before / after run on the same file.
Decided: TRIAL is excluded as copy source only, not from matching (section 0).

Built differently from the sketch above: `Routing.fits(layout)` stays in
`layouts/select.check_layout_fit` (model must not import layouts); `MaterialRoutings.copy_source`
takes a `fits` function instead of the layout. `OperationValue` (the to-type list) moved from
`model/entities.py` to `layouts/select.py`, because it is not something that exists in SAP.

## 6. Skeleton (as built)

Key signatures as they are in the code (2026-11-19); bodies: see the files. Updated from the
original design skeleton - differences are noted under each part.

### 6.1 `model/` - enums, entities, requests

```python
# model/enums.py
class Action(str, Enum):
    CREATE = "Add"                  # file wording; "Create" accepted as an alias
    DELETE = "Delete"
    ASSIGN = "Assign Components"    # existing routing (UiPath main_bom_assignment)
    # later: CHANGE_CAPACITY, CHANGE_WORK_CENTER, RENAME

class Dept(str, Enum):        MD, AS, PLT, STP
class OperationRole(str, Enum): PRODUCTION, TOOL, SORTING, FINAL   # same vocabulary as checks/operation_values
class Status(str, Enum):      DONE, SKIPPED, FAILED
PHASES = ("routing", "components", "pv", "opc")

# model/entities.py - what exists in SAP (Snowflake or the SAP screen) + the shared rules (5.5)
RoutingKey(material, group, counter)
Operation(number, control_key, work_center, base_quantity)
Routing(key, description, status, deleted, operations)
    .matches(resource, *texts)    .operation(role)    .has_sorting    .is_trial    .can_be_copied_for(resource)
MaterialRoutings(material, routings)
    .get(key)    .matching(resource, *texts)    .copy_source(fits, resource, needs_sorting, sorting)    .group_size(group)
ProductionVersion(material, version, routing, alt_bom, text, locked)    .text_for(routing, alt_bom)
MaterialVersions(material, versions)    .on(key)    .has(key, alt_bom)    .missing(key, alt_boms)    .next_number()

# model/requests.py - one Request per Excel row; one params class per action
AltBomChoice(all, number)                              .parse("ALL BOM" | "2" | "B2" | blank -> 1)
CreateParams(capacity, tool_cavity, efficiency, utilization, sorting, sorting_capacity, alt_bom, assign_components)
DeleteParams()
AssignParams(sorting, alt_bom, assign_components)
Request(excel_row, action, dept, material, resource, tool, key, copy_from, params)
request_from_row(excel_row, values) -> Request          # InputError -> RESULT_INPUT
```

Differences from the design: `Action.ASSIGN` + `AssignParams` added (2026-11-18); `Request.copy_from`
(the `COPY_FROM_GROUP` / `_GC` override); the matching / copy-source rules are entity methods instead
of separate `resolve/` modules.

### 6.2 `model/row_state.py` - what flows through the phases

```python
@dataclass
class Plan:                                  # decided before SAP is touched (Snowflake only)
    steps: list[str]
    layout: str                              # e.g. "MD_SORTING"
    copy_from: Routing | None                # create: routing of the same material to copy
    target: Routing | None                   # the routing the row works on (existing or just created)
    alt_boms: list[int]                      # pv: alt BOMs that still need a version
    component_alt_boms: list[int]            # components: alt BOMs to allocate
    existing_versions: list[ProductionVersion]
    warnings: list[str]
    skip: dict[str, str]                     # step name -> reason: written as Skipped, not run
    errors: dict[str, str]                   # step name -> planning error: Failed, retried next run

@dataclass
class RowState:
    request: Request
    plan: Plan
    key: RoutingKey | None                   # target routing: file, Snowflake or SAP screen
    results: dict[str, StepResult]           # step name -> result
    def done(step_name) -> bool              # Done or Skipped
    def has_failed() -> bool
```

### 6.3 `steps/base.py` - the one interface every step follows

```python
class Step:
    name: str          # result column via pipelines/workbook.RESULT_COLUMNS, e.g. CreateRouting -> RESULT_ROUTING
    phase: str         # "routing" | "components" | "pv" | "opc"
    def applies(self, row) -> bool            # does the step belong to the row (e.g. no components for PLT)
    def plan(self, row, ctx) -> None          # Snowflake only; reason in row.plan.skip[self.name] to skip
    def run(self, row, ctx) -> StepResult     # SAP / files; Save only as the last action

class Context:     # shared resources of one run; Snowflake and SAP opened only when first used
    sf, sap                                   # sap raises in --dry-run
    routings(material), versions(material), alt_boms(material), material_status(material)   # cached
```

### 6.4 A step, e.g. `steps/production_version.py`

```python
class CreateProductionVersion(Step):
    name, phase = "CreateProductionVersion", "pv"
    def applies(self, row):  return row.request.action is Action.CREATE
    def plan(self, row, ctx):
        wanted = ctx.alt_boms(material) if ALL BOM else [number]
        plan.existing_versions = ctx.versions(material).on(routing.key)
        plan.alt_boms = ctx.versions(material).missing(routing.key, wanted)   # never a duplicate
    def run(self, row, ctx):
        mm02.open_versions -> read_version_texts -> per alt BOM: skip if its text is already in the list, else add_version (next number) -> close_and_save

class DeleteProductionVersion(Step):          # versions of the routing (group + counter) from Snowflake
    def run(self, row, ctx):
        mm02.delete_version(sap, version, expected_text)   # by number, text checked, cursor on the row,
                                                            # only that version may disappear
```

### 6.5 `pipelines/recipes.py` - the only place that decides "which steps"

```python
RECIPES = {
    Action.CREATE: [CreateRouting(), AllocateComponents(), CreateProductionVersion()],
    Action.DELETE: [InactivateRouting(), DeleteProductionVersion()],
    Action.ASSIGN: [AllocateComponents()],
}   # opc steps (AddTpm, AddWorkflow, DeleteTpm, InactivateWorkflow): not built

def steps_for(row, phases=PHASES, recipes=RECIPES) -> list[Step]   # phase order, --phase, Step.applies()
def earlier_failed(row, step, recipes) -> bool                     # later phases of a failed row wait
```

Difference from the design: Delete runs `InactivateRouting` before `DeleteProductionVersion` (phase order).

### 6.6 `layouts/` - production workflow types as data

```python
# layouts/catalog.py
OperationSlot(role, row, work_center="keep", base_qty=None, details=())
    # work_center: "resource" | "tool" | "sorting" | "keep"; base_qty: "capacity" | "capacity_x_cavity" |
    # "sorting_capacity" | None; details: ((field, formula), ...), fields: op_text, base_qty, cavity,
    # efficiency, utilization, setup
OperationLayout(id, description, slots, allocate_components=True, verified=False)
    .slot(role)    .roles()    .slots_with_capacity()          # the last one for a future ChangeCapacity
LAYOUTS = {"AS", "PLT" (no components), "STP", "MD", "MD_SORTING"}   # rows: verification.md I.2

# layouts/select.py
layout_for(request) -> OperationLayout                        # MD + sorting -> MD_SORTING
description(layout, request) -> str                            # blank parts left out, max 40 characters
operation_values(layout, request) -> list[OperationValue]      # what CreateRouting types, row by row
missing_inputs(layout, request) -> list[str]
check_layout_fit(layout, routing) -> list[str]                # [] = whole overview is the layout's template
```

Difference from the design: `description` is a tuple of parts, not a format string; detail
fields carry their formula.

### 6.7 `pipelines/run.py` - the backbone

```python
def run(path, phases=PHASES, only=None, rows=None, dry_run=False, slow=False, sheet=None) -> RunSummary:
    book = RequestWorkbook(path, sheet)              # input rows + previous RESULT_ columns
    states, invalid = parse_rows(book.rows(), only, rows)   # deletes first
    plan_rows(states, ctx, phases)                   # Snowflake only; E3 material -> every step skipped
    book.write_plan(states, invalid)                 # Plan sheet
    if not dry_run:
        execute(states, book, ctx, summary, phases)  # phase by phase, all rows; save after every row

def safe_run(step, row, ctx) -> StepResult
    # error -> SAP screen + status bar into the message -> reset (popups closed, /n, leave WITHOUT
    # saving; a save question is answered No) -> Failed; only a failed reset stops the run (RunAborted)
```

Difference from the design: planner and runner are one module (`pipelines/run.py`), not
`pipeline/planner.py` + `runner.py`.

Why phase by phase and not row by row: SAP stays in one transaction per phase (CA01 for all
creates, then MM02 for all versions), which is faster and mirrors how UiPath is run today.

### 6.8 `cli.py` - `routing run`

```python
run.add_argument("file", nargs="?")
run.add_argument("--phase", action="append", choices=PHASES)
run.add_argument("--only", choices=[a.value.lower() for a in Action])    # add | delete | "assign components"
run.add_argument("--rows")                                               # 5-12 or 5,7,9
run.add_argument("--dry-run", action="store_true")
run.add_argument("--slow", action="store_true")
run.add_argument("--sheet")
```

## 7. Excel input / output (as built)

Input columns (one sheet, one row per request): `Action`, `Dept`, `Material`, `Resource`, `Tool`,
`Capacity`, `Tool Cavity`, `Efficiency`, `Utilization`, `Sorting/ Lubricant`,
`Sorting/ Lubricant Capacity`, `Alt Bom`, optional `Assign Components` (blank = yes), optional
`group` / `group counter` (override or for later phases), optional `refer_material` /
`refer_group` / `refer_gc` (copy source, section 9). Meaning, values and blank behaviour of every
column, and the typical workflow: README "Request file: columns and how to fill them".

Written back:

| Columns | Written by |
|---|---|
| `group`, `group counter` | routing phase (from the SAP screen) or the planner (Snowflake) |
| `ACTIVE_ALT_BOMS` (information only) | planner, every row (also `--dry-run`): active alt BOM numbers of the material, e.g. `1, 3`, or `none` |
| `COPY_FROM_PLANNED` (information only) | planner: the routing chosen to copy, `<material> G/C description` when it is another material's; the user overrides with `refer_material` / `refer_group` / `refer_gc` (or the older `COPY_FROM_GROUP` / `COPY_FROM_GC`), never written by the tool |
| `RESULT_ROUTING`, `RESULT_COMPALLOC`, `RESULT_MM02` (`Done` / `Skipped: ...` / `Failed: ...`), `RESULT_INPUT` | each step, see 7.1 |
| sheet **Plan** | planner, one row per request + its planned steps |
| sheet **Run log** | runner, one row per step run: time, row, step, status, message (the full text: SAP status bar, per-operation counts, notes) |

### 7.1 Progress and resume (replaces UiPath's `progress` column)

UiPath writes one progress text per row (`done ca01`, `done mm02`, ...) and skips the row on the
next run. Python keeps the idea but with **one result column per kind of work**, the same statuses
everywhere, and does **not read the old `progress` column** (decided 2026-11-18):

| Column | Step(s) | Filled for Action |
|---|---|---|
| `RESULT_ROUTING` | CA01 create routing (`CreateRouting`) / CA02 deletion flag + status 1 (`InactivateRouting`) | Add / Delete |
| `RESULT_COMPALLOC` | CA02 component allocation (`AllocateComponents`) | Add (not PLT), Assign Components |
| `RESULT_MM02` | MM02 production versions created (`CreateProductionVersion`) / deleted (`DeleteProductionVersion`) | Add / Delete |
| `RESULT_INPUT` | row could not be read (unknown Action, Capacity missing, ...) - nothing runs for it | any |
| (later) `RESULT_OPC` | OpCenter TPM / workflow files | Add / Delete |

A row has one Action, so Add and Delete share `RESULT_ROUTING` and `RESULT_MM02`. Mapping in
code: `pipelines/workbook.RESULT_COLUMNS`. Example after an Add row:

| RESULT_ROUTING | RESULT_COMPALLOC | RESULT_MM02 |
|---|---|---|
| `Done` | `Done: B1` | `Done: 0004 (B1)` |

The cells stay short (decided 2026-12-16): RESULT_ROUTING is just `Done` when the status bar
contains "Routing was saved", else `Done: save not confirmed (<status bar>)`; RESULT_COMPALLOC lists
the alt BOMs; RESULT_MM02 the versions (`Done: deleted 0004, 0005` on Delete), plus `Check warning`
when SAP warned. Skips and failures keep their reason. The full text is in the Run log.

| Status in a result column | Meaning | On a rerun |
|---|---|---|
| `Done` (+ detail, e.g. `Done: 0006 (B2)`) | step finished in SAP / file | skipped |
| `Skipped: <reason>` (e.g. `Skipped: routing not found`, `Skipped: material status E3 (not active in this plant)`) | nothing to do with the current input | **planned again** (decided 2026-12-16): same input -> same skip, SAP not opened; fixed input (refer_*, group / group counter, Tool, ...) -> runs |
| `Failed: <message>` | error, SAP status bar text included | **run again** |
| blank | not run yet | run |

A row whose step failed does not continue to the later phases (no production version for a
routing that was not created). Exception: `AllocateComponents` has `blocks_later = False`, so a
failed component allocation still lets MM02 run (the routing exists). To force a Done step again, clear its result cell.

Typical case for the re-plan of Skipped: `Skipped: no task list - fill refer_material / refer_group /
refer_gc` -> open the file, fill the refer columns, run the same command. A skip decided inside SAP
(`versions already gone in SAP`, material refused by SAP) has no planning reason, so that step opens
SAP again on the rerun and normally skips again.

Two identical Add rows in one file (same material, Resource, Tool, Sorting/ Lubricant; case
ignored): only the first is planned, every later one skips all its steps with `same request as row N`
(`pipelines/run.duplicate_reasons`, 2026-12-16). Without it both would be planned before either is
created, and on a rerun Snowflake may not show the first new routing yet.

#### What a Failed step looks like

A step is `Failed` when something goes wrong while SAP is driven. The runner logs the SAP screen and
status bar, leaves SAP **without saving** (`safe_run` -> `SapSession.reset`) and goes on with the
next row; the step runs again on the next run. Groups (texts from `sap/screens/*.py`, `sap/session.py`):

| Group | Example cell text |
|---|---|
| SAP error in the status bar | `Failed: Save routing M0510960/15: Group ME31 locked by user` |
| expected screen / popup not shown | `Failed: BOM popup not shown, but material has 2 active alt BOMs (wnd[0] 'Routing Change: Material Component Overview')` |
| SAP screen disagrees with Snowflake | `Failed: Group counter 13 not in the header list of M0527609`, `Failed: Production version 0005 has text '...', expected '...'` |
| unexpected popup / element missing | `Failed: Popup after Save of production versions of ...: ...`, `Failed: SAP element not found: ...` |

Also: `Failed: planning failed: ...` (the planner crashed for that step). When a blocking step
failed, the later phases of the row are `Not run` (summary only, cells stay blank). If SAP cannot
be reset the whole run stops (`RUN STOPPED`); finished steps are kept.

Differences from UiPath, on purpose:
- one column per kind of work instead of one shared `progress` text that the next step overwrites;
- the file is saved **after every row** (UiPath: `SaveAfterEachRow = False`, progress lost on a crash);
- a `Failed` step is retried, an unknown error never writes `done` (UiPath writes `done mm02` even
  for an unknown Action);
- the UiPath `progress` column is left as it is and ignored; rows already done by UiPath are
  recognised by the planner instead ("routing already exists", "versions exist").

## 8. Build order (status 2026-11-19)

| # | Step | State |
|---|---|---|
| 1 | `model/`, `pipelines/` (run, recipes, workbook) with fake steps; `--dry-run` end to end | done |
| 2 | `sap/session.py` + `screens/mm02.py` + production version steps | done; create run live, delete fix (row by cursor) not run live yet |
| 3 | `screens/ca02.py` + `components.py` + `AllocateComponents`, `InactivateRouting` | done, run live |
| 4 | `layouts/` + `screens/ca01.py` + `operations.py` + `CreateRouting` | done; AS, PLT, STP, MD run live, layouts not marked verified; C_AUTO assembly layout open |
| 5 | `opc` steps wrapping the existing generators | not built (run `routing opc ...` separately) |
| 6 | Later: change capacity / work center, rename, new BOM for plating (`CreateBom`, CS01, 4.1) | backlog |

Open items per step: `docs/verification.md` (the only checklist).

## 9. Open points

### Copy from another material (user idea 2026-11-17; decided and built 2026-12-15, SAP screen not run yet)

**Status 2026-12-15:** analysis, database numbers and the decision below; built (planner, CA01, tests,
dry run on Snowflake), not run on a real SAP screen yet. Open live checks are in
`docs/verification.md` (Business rules).

#### How "no task list" is seen today

All routing queries (`data/routing.py`) start at `MAPL` (material -> task list link, plant 1901,
task list type `N`) and join `PLKO` (header), `PLAS` / `PLPO` / `CRHD` (operations, work centers).
The planner uses `routing_operations` (-> `resolve/routings.py` -> `ctx.routings(material)`). A
routing counts as present when `MAPL.LOEKZ` and `PLKO.LOEKZ` are blank and `MAPL` / `PLKO` / `PLAS` /
`PLPO` `DW_SOFT_DELETE_FLAG = 0`. Deletion-flagged routings (`PLKO.DELKZ = 'X'`) are **kept**
(`Routing.deleted`): they count as existing, so Create says "routing inactive ..., untick the
deletion flag" instead of creating a second one.

| Query | Used by | "No task list" means |
|---|---|---|
| `SQL_MATERIALS_AT_PLANT` | reference only (`checks/routing_condition` removed 2026-12-15) | no `MAPL` row (`LOEKZ = ' '`); **no `PLKO` join**, so a link whose header is gone still counts as "at plant" |
| `SQL_ROUTINGS_WITH_RESOURCE` | reference only (`checks/routing_condition` removed 2026-12-15) | no row with a live header **and** operations (inner joins) |
| `SQL_ROUTING_OPERATIONS` | planner (`ctx.routings`) | no live header (left joins: a header without operations still counts) |
| `SQL_WORK_CENTERS_0020`, `SQL_DELETED_STATUS_0020`, `SQL_GROUP_COUNTERS` | checks, opc | not for this decision (they need operation 0020, a material status or a group counter) |

`CreateRouting.plan` (`steps/routing.py`): no routing -> `routings.copy_source(...)` is `None` ->
skip `no normal (not TRIAL) routing of this material to copy from ... (status 4, not flagged, layout X)`.
**That message is also given when the material has routings but none can be copied** (only trial,
wrong layout, wrong sorting shape, not status 4), so today "no task list at all" and "none
suitable" cannot be told apart.

#### The states (database check 2026-12-15, plant 1901)

Materials with a `MARC` row at 1901, not flagged for deletion (`LVORM` blank):

| # | State | Materials | Of them status E3 |
|---|---|---|---|
| 1 | No `MAPL` row at all | 21,679 | 319 |
| 2 | `MAPL` row, but no live routing header (all deleted or removed) | 94 | 2 |
| 3 | Only deletion-flagged routings | 697 | 615 |
| 4 | Active routings, none with status 4 | 1 | 0 |
| 5 | Has an active status-4 routing | 5,548 | 20 |

States 1 and 2 are the "no task list" cases; 3 and 4 have routings but nothing to copy; 5 is normal.
Most of state 1 are materials that never get a routing (raw materials, ...). Narrowed to materials
with an **active BOM** (`MAST` usage 1 + `STKO` status 01), not E3, no live routing: **357**
(202 HALB, 155 FERT, the ones that realistically need a task list). Examples: 5052200400,
5051574000, 5041766001 (state 1, no `MAPL` rows); 5052784070, 5052781533 (state 2, links exist but
the headers are gone).

SQL used (state per material at plant 1901; run it again to refresh the numbers). Tested 2026-12-15,
it gives the table above; the last column adds the "active BOM" narrowing (states 1 + 2: 297 + 60 =
357). To list the materials instead of counting, drop the `GROUP BY` and select `b.MATNR`, `b.MTART`,
`b.MMSTA`, the state and `bm.MATNR IS NOT NULL` (`MTART` = `HALB` / `FERT`):

```sql
WITH base AS (                                  -- every material of the plant, not flagged for deletion
  SELECT c.MATNR, c.MMSTA, ma.MTART
  FROM MLX_DATALAKE.MLX_SAP_ECC.MARC c
  LEFT JOIN MLX_DATALAKE.MLX_SAP_ECC.MARA ma ON ma.MATNR = c.MATNR AND ma.DW_SOFT_DELETE_FLAG = 0
  WHERE c.WERKS = '1901' AND c.DW_SOFT_DELETE_FLAG = 0 AND TRIM(c.LVORM) = ''
), links AS (                                   -- per material: its task list links and header counts
  SELECT mp.MATNR,
         SUM(IFF(mp.LOEKZ=' ' AND pk.PLNNR IS NOT NULL, 1, 0)) AS live_headers,
         SUM(IFF(mp.LOEKZ=' ' AND pk.PLNNR IS NOT NULL AND TRIM(pk.DELKZ)='', 1, 0)) AS active_headers,
         SUM(IFF(mp.LOEKZ=' ' AND pk.PLNNR IS NOT NULL AND TRIM(pk.DELKZ)='' AND pk.STATU='4', 1, 0)) AS status4_active
  FROM MLX_DATALAKE.MLX_SAP_ECC.MAPL mp
  LEFT JOIN MLX_DATALAKE.MLX_SAP_ECC.PLKO pk
    ON pk.MANDT = mp.MANDT AND pk.PLNTY = mp.PLNTY AND pk.PLNNR = mp.PLNNR AND pk.PLNAL = mp.PLNAL
   AND pk.LOEKZ = ' ' AND pk.DW_SOFT_DELETE_FLAG = 0
  WHERE mp.WERKS = '1901' AND mp.PLNTY = 'N' AND mp.DW_SOFT_DELETE_FLAG = 0
  GROUP BY mp.MATNR
), bom AS (                                     -- materials with an active BOM (usage 1, status 01)
  SELECT DISTINCT m.MATNR
  FROM MLX_DATALAKE.MLX_SAP_ECC.MAST m
  JOIN MLX_DATALAKE.MLX_SAP_ECC.STKO s
    ON s.STLNR = m.STLNR AND s.STLAL = m.STLAL AND s.DW_SOFT_DELETE_FLAG = 0 AND s.STLST = '01'
  WHERE m.WERKS = '1901' AND m.STLAN = '1' AND m.DW_SOFT_DELETE_FLAG = 0
)
SELECT CASE WHEN l.MATNR IS NULL THEN 1          -- no MAPL row at all
            WHEN l.live_headers = 0 THEN 2       -- MAPL row, no live routing header
            WHEN l.active_headers = 0 THEN 3     -- only deletion-flagged routings
            WHEN l.status4_active = 0 THEN 4     -- active routings, none status 4
            ELSE 5 END AS state,                 -- has an active status-4 routing
       COUNT(*) AS materials,
       COUNT_IF(b.MMSTA = 'E3') AS status_e3,
       COUNT_IF(bm.MATNR IS NOT NULL AND b.MMSTA <> 'E3') AS with_active_bom_not_e3
FROM base b
LEFT JOIN links l ON l.MATNR = b.MATNR
LEFT JOIN bom bm ON bm.MATNR = b.MATNR
GROUP BY 1 ORDER BY 1
```

The queries the planner itself uses are in `src/routing/data/routing.py` (`SQL_ROUTING_OPERATIONS`); the one above is for analysis only.

#### Decision: the copy source from another material is always keyed in by hand (2026-12-15, built)

The source is **never chosen automatically** from another material. The user looks at the candidate
in the template's reference list, checks it, and types it in the request file. An automatic pick
(default sample per layout, single candidate) was designed and dropped, see `docs/archive.md`
"Rejected: automatic copy source for materials without a task list" (full rules + why).

Request columns (`model/requests.py`, `REFER_MATERIAL` / `REFER_GROUP` / `REFER_GC`), copied by the
user from the reference list in the template:

| Case | What happens |
|---|---|
| material **has** a task list, `refer_*` blank | current flow: copy from a routing of the **same** material, picked by the planner (or `COPY_FROM_GROUP` / `_GC`, older columns, still read) |
| `refer_material` + `refer_group` + `refer_gc` | copy **exactly that routing** (same or another material) |
| `refer_material` only | the planner picks one of **that** material's routings with the usual rules |
| `refer_group` without `refer_gc` (or the reverse) | row invalid (`RESULT_INPUT`): `refer_group and refer_gc must be filled together` |
| any source | same checks as today: status 4, not flagged, trial / not trial as the resource, sorting shape, `check_layout_fit`; a failing source -> skip with the reason, e.g. `refer 5051096089 M0510960/99 not found`, nothing is created |
| material has **no** task list (states 1 + 2), `refer_*` blank | **whole row skipped** (rule below): `no task list - fill refer_material / refer_group / refer_gc` on `CreateRouting`, `AllocateComponents` and `CreateProductionVersion`. All departments, AS included |

How the user works with it:
1. `routing run FILE --dry-run`: the Plan sheet and `RESULT_ROUTING` list the no-task-list rows
   before SAP is touched.
2. Pick a source in the template's reference list (same department / layout, same resource or tool
   family, special requests), copy it into `refer_material` / `refer_group` / `refer_gc`.
3. Run again (dry run first if wanted). The planner checks the source; the real run creates the
   routing, then components and production versions as for any Create. Rows already `Done` are
   left alone, so this also works as a rerun after a normal run.

Which SAP field gets which value (CA01, `sap/screens/ca01.py`):

| Step | Field | Value |
|---|---|---|
| initial screen | `wnd[0]/usr/ctxt[0]` (`INIT_MATERIAL`) | the row's `Material` (the material the routing is **created for**) |
| | `wnd[0]/usr/ctxt[1]` (`INIT_PLANT`) | `1901` |
| | `wnd[0]/usr/ctxt[5]` (`CA01_NEW_GROUP`) | **only when the material has no task list**: the new group (rule below), `ca01.start(new_group=...)` |
| | `wnd[0]/tbar[1]/btn[5]` | Copy from |
| "Entry Option: Group" (table 2110, only when the row material has task lists) | group column | the group of the **new** routing: the row material's own group (`plan.target_group`), never another material's |
| "Select Object to be Copied" | `wnd[1]/usr/ctxt[0]` (`COPY_MATERIAL`) | the **source** material: `refer_material`, else the row's |
| copy list (table 2120) | group + counter | `refer_group` + `refer_gc`, else the planner's pick (matched by group + counter, not by name) |

Group of the new routing (`CreateRouting.plan`):
- **source = row material** (as before): the source routing's group;
- **source = another material, row material has task lists**: the row material's group. If its
  routings are in **more than one group**, the row is skipped (`<material> has routings in N groups
  (...): cannot choose the group for the new routing`) - never guessed (assumption 2026-12-15, the user
  did not decide this case; change if a rule is agreed);
- **no task list**: `entities.new_group_for(dept, material)` = Dept letter (MD `M`, STP `S`, AS `A`,
  PLT `P`) + the **first 7 characters** of the material, e.g. MD 5052200400 -> `M5052200`; typed
  automatically, shown on the Plan sheet (Warnings: `no task list: new group M5052200`). Decided by the
  user 2026-12-15. **Note:** existing groups at 1901 mostly do **not** follow this: for 10-digit
  materials, Dept letter + characters 2-8 matches 2,367 of 2,465 AS, 1,986 of 2,524 MD, 199 of 202 PLT,
  132 of 189 STP groups; "first 7" matches 36 / 331 / 0 / 42 (e.g. 5051092689 has `M0510926`, the rule
  gives `M5051092`). 1,166 of 2,781 groups are shared by several materials. Revisit if new groups
  should look like the existing ones.

Code (built 2026-12-15): `model/requests.py` (`refer_*`, `Request.source_material`),
`model/entities.py` (`new_group_for`), `model/row_state.py` (`Plan.target_group`, `Plan.new_group`),
`steps/routing.py` (`NO_TASK_LIST`, `source_text`, `CreateRouting.plan` / `run`),
`steps/production_version.py` (`no_routing_reason`, also used by `steps/components.py`),
`sap/screens/ca01.py` (`start(new_group=)`), `sap/elements.py` (`CA01_NEW_GROUP`),
`pipelines/run.py` (refer materials loaded with the row materials, one query),
`pipelines/workbook.py` (Plan sheet / `COPY_FROM_PLANNED` show `<material> <group>/<counter>` for
another material). Tests: `tests/test_routing_run.py` "copy from another material". Dry run on real
data (2026-12-15, 5052200400, no task list): without `refer_*` the whole row skipped; with
`refer_material` 5051096089 the planner picked `5051096089 M0510960/12`, new group `M5052200`.

Still to check on a real SAP screen (`docs/verification.md`):
- CA01 accepts the group typed in `ctxt[5]` and shows **no** "Entry Option: Group" popup for a
  material without a task list; what happens when that group already exists for other materials;
- with another source material, "Select Object to be Copied" and the copy list 2120 appear as for
  the same material;
- the BOM popup ("Choose Alternative BOM") is the **row** material's.

States 3 and 4 (only flagged / no status 4) are not "no task list": they stay a skip with their own
reason; reactivating a flagged routing is a manual step (untick the deletion flag).

**Rule: no task list = skip the whole row, not only the routing (decided 2026-12-15, built).** A Create
row for a material with no task list, and no `refer_*` to copy from, must not run anything else:
no routing, no component allocation, no production version, and no OpCenter file lines later (they need
the group / group counter that does not exist). Each step shows `Skipped` with the same reason in its
own result column (`RESULT_ROUTING`, `RESULT_COMPALLOC`, `RESULT_MM02`), so the row is visible in the
results and nothing is half done.

Built: `CreateRouting.plan` sets `NO_TASK_LIST` (`no task list - fill refer_material / refer_group /
refer_gc`); `AllocateComponents` and `CreateProductionVersion` already skip for "no routing"
(`target_routing` is `None`, `CreateRouting` skipped) and now reuse that reason
(`production_version.no_routing_reason`) instead of `no routing to allocate components to` /
`no routing to attach the version to`. It is a check at planning time (Snowflake only); nothing is
tried in SAP. With `refer_*` filled and valid, the row is no longer a no-task-list case and all steps
run as for any Create.

SAP UI elements involved are logged in `docs/uipath/ui_elements.md` (section 3.1: copy-from
`tbar[1]/btn[5]`, copy dialog, popups 2110 / 2120, new-group field `ctxt[5]`; section 4: `ctxt[5]`
as used by the Python version).

Origin: user idea of 2026-11-17 ("the copy-source override should also cover a routing of another
material, e.g. when the material has no task list yet"). Its open questions are answered above:
source keyed in by hand (`refer_*`, no automatic pick), new group = Dept letter + first 7 characters,
target group = the row material's own, the copied routing gets the same structure checks.

### Backlog: side requests on top of the backbone (decided 2026-11-18)

Not frequent; developed later, only if needed, on top of the backbone (Create / Delete / Assign
Components + pv + opc). Nothing in the backbone has to change for them.

### Other open points

- `SAP_automation\change_bom`: after the copy (section 5.4), does it keep its CA02 / MM02 scripts,
  or are they retired once `routing run` covers that work? Until then, fixes must be copied both ways.
- OpCenter files at the end of a run, only for successful rows: proposed, to be confirmed.
- Checks still open on SAP (delete order, layout rows, element ids, workflow types, ...):
  `docs/verification.md` checklist.
