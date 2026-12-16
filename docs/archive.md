## Rejected: automatic copy source for materials without a task list (2026-12-15)

Designed in a session on 2026-12-15 and **not pursued**. Kept so it can be looked at again. The
decided approach (copy source always keyed in by hand, `refer_material` / `refer_group` /
`refer_gc`, built 2026-12-15) is in
`docs/architecture.md` section 9, "Copy from another material".

### Background

CA01 creates a routing by copying an existing one ("Copy from"). Today it copies only a routing of the
**same** material. A material with **no task list** (no live routing at plant 1901; 357 such materials
with an active BOM on 2026-12-15) has nothing to copy, so Create is skipped. The question was how to
choose a routing of **another** material as the source.

### How the copy source is chosen today (unchanged, for reference)

Picked before SAP from Snowflake, then selected in CA01 by group + counter; current rules:
`docs/architecture.md` section 9 "Copy from another material" and `docs/verification.md` C.

### The automatic design

Column `COPY_FROM_MATERIAL` (user's working name `material_to_copy`; built as `refer_material`), plus:

| Case | What would happen |
|---|---|
| material has a task list, column blank | current flow (same material) |
| column filled (with or without a task list) | copy from that material, same checks |
| **no task list, column blank, department not AS** | **the tool picks the source itself**: a sample material per layout from a default list (PLT, STP, MD, MD_SORTING), or a candidate pool (other materials' routings on the same resource / tool family) used only when **exactly one** candidate passes the checks |
| no task list, column blank, **AS** | skip, key in by hand: AS has too many structure variants (B.1-B.6 in `docs/operation_layouts.md`) for a safe default |
| none / several candidates pass | skip, key in by hand |

The chosen source would have been shown on the Plan sheet / `COPY_FROM_PLANNED`; the checks
(layout fit, sorting shape, status 4, trial rule) would run on it exactly as on a typed source.

Still needed for it: the default sample list (one material per layout, maintained by someone; sheet
in the template or a file in the repo), the candidate-pool rule, and the target-group change in
`ca01.choose_target_group` (row material's own group, not the source's - needed for the manual
approach too).

### Why it was not pursued

1. **No control over which rows had no task list.** In a normal run the automatic pick runs from
   start to end and the result cells say `Done`, `Done`, `Done` for routing, components and production
   version. A row that was created from a **guessed** source looks the same as a normal one; the user
   would have to read the Plan sheet of every run to notice which rows had no task list and what was
   copied. The user wants to see those rows and decide each one.
2. **The source still has to be looked at by a person.** The checks prove the **structure** (rows,
   work centers, YMHI step, layout fit, status) - which is what matters most - but not everything
   that is copied and not overwritten by the layout: extra operations (0005 TMC, 0010 XQA, 0040
   OMINS) with their control keys and texts, and special requests that need a particular source. A
   structurally valid but wrong source is saved in SAP, components and production versions build on
   it, and undoing it is a Delete run.
3. **AS is not covered anyway** (structure variants), so the automatic rule would only be partial and
   the manual column is needed regardless.
4. **Maintenance**: a default sample list per layout goes stale (sample routing changed, flagged or
   deleted) and has to be kept by someone.
5. **Little gain**: almost every Create copies from the same material (run logs of 2026-12-04 to
   2026-12-14); no-task-list rows are rare, and the dry run lists them before SAP is touched, so typing
   the source by hand costs one look per row.

### If it is reconsidered

Keep the manual column as the override, add the automatic pick only for one department at a time,
write the picked source to an information column first ("suggested, not used") and let the user copy
it into `refer_material` / `refer_group` / `refer_gc` - that keeps the control the user asked for and still saves the search.

## Archived: pre-UiPath checks (2026-11-27)

UiPath is no longer used for routing (`routing run` replaces it), so the `pre-uipath` command was
removed. The code is kept, not importable, in `archive/`:

- `archive/pre_uipath.py` - was `src/routing/pipelines/pre_uipath.py` (routing condition, then alt
  BOM count, on one Snowflake connection; wrote `SKIP`, `SKIP_REASON`, `group`, `group counter`,
  `ALT_BOM_COUNT`).
- `archive/pre_uipath_launcher.py` - was the repo-root `pre_uipath.py` shim for UiPath / VBS.

`routing run` now does both while planning: the routing condition check (result in the RESULT_
columns) and the active alt BOMs (column `ACTIVE_ALT_BOMS`, the numbers, e.g. `1, 3`).
`checks/routing_condition.py` and `checks/alt_bom.py` were removed 2026-12-15, so
`archive/pre_uipath.py` no longer imports; their SQL is kept as reference in `data/routing.py`
(`SQL_MATERIALS_AT_PLANT`, `SQL_ROUTINGS_WITH_RESOURCE`) and `data/bom.py` (`SQL_ALT_BOM_COUNT`).

To restore: `git mv` both files back, re-add the `pre-uipath` subparser in `src/routing/cli.py`
(and `legacy_script` for the root shim), see commit "Archive pre-uipath".

("Use from other code" moved to `README.md`, Layout -> "Use from other code", 2026-12-16.)

## Moved from other docs (2026-12-16)

History and one-off analysis moved out of the working docs; kept as they were (references to
section numbers point to the old place).

### Overlap with existing checks (review 2026-11-17)

From architecture.md section 0.2 (review table around the removed `checks/routing_condition.py`); the remaining open overlap is in `docs/verification.md` Business rules.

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

### Entities with behaviour + one shared matcher (first part built, see 0.2)

From architecture.md section 5.5 (first sketch of the entity methods; built differently, see architecture.md 6.1).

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

### Build order (status 2026-11-19)

From architecture.md section 8 (build order, status 2026-11-19; current state: architecture.md section 0).

| # | Step | State |
|---|---|---|
| 1 | `model/`, `pipelines/` (run, recipes, workbook) with fake steps; `--dry-run` end to end | done |
| 2 | `sap/session.py` + `screens/mm02.py` + production version steps | done; create run live, delete fix (row by cursor) not run live yet |
| 3 | `screens/ca02.py` + `components.py` + `AllocateComponents`, `InactivateRouting` | done, run live |
| 4 | `layouts/` + `screens/ca01.py` + `operations.py` + `CreateRouting` | done; AS, PLT, STP, MD run live, layouts not marked verified; C_AUTO assembly layout open |
| 5 | `opc` steps wrapping the existing generators | not built (run `routing opc ...` separately) |
| 6 | Later: change capacity / work center, rename, new BOM for plating (`CreateBom`, CS01, 4.1) | backlog |

Open items per step: `docs/verification.md` (the only checklist).

### The states (database check 2026-12-15, plant 1901)

From architecture.md section 9 (one-off database counts and analysis SQL, 2026-12-15).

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

### Origin: copy from another material

From architecture.md section 9 ("Origin" of the copy-from-another-material idea).

Origin: user idea of 2026-11-17 ("the copy-source override should also cover a routing of another
material, e.g. when the material has no task list yet"). Its open questions are answered above:
source keyed in by hand (`refer_*`, no automatic pick), new group = Dept letter + first 7 characters,
target group = the row material's own, the copied routing gets the same structure checks.

### Mapping to the Python design (input for the planning session)

From uipath_flows.md section 8 (planning list, input for the planning session; built since, see architecture.md section 0).

| UiPath piece | Python counterpart | Exists? |
|---|---|---|
| CA02 open / group popup / header list | `SAP_automation\change_bom\routing.py` (`open_routing`, `select_group`, `open_header_row`, `find_row`) - matches by group + GrC, not by description | yes |
| `choose_routing*` (match by description: resource, tool, sorting, not TRIAL) | new matcher; better: take group + GrC from Snowflake (planner, `MaterialRoutings.matching`) and reuse `routing.py` | partly |
| `assign_bom_activity` | `routing.py` `assign_components` (two-pass, same rule) | yes |
| Choose Alternative BOM | `routing.py` `open_component_allocation` (by value) | yes |
| MM02 add version | `production_version.py` (`open_production_versions`, `read_versions`, `next_version`, `enter_new_version`, `save_material`) | yes |
| MM02 delete / rename version | new: select row + `wnd[1]/tbar[0]/btn[14]`; text cell col 1 | no |
| CA01 copy-from + routing selection | new (`3.2`) | no |
| Header data / details (description, status, group read) | new | no |
| Department operation entry (4.2) | new: one data-driven layout per department (rows / fields of 4.2) | no |
| Inactive routing (deletion flag + status 1) | new (`7.1`) | no |
| Capacity / work center change | new, same layout table as create | no |
| Status bar / skip checks | `routing.get_status_text` | yes |

### Open concern: ALL BOM (logged 2026-11-16)

From production_version.md (open concern ALL BOM, logged 2026-11-16; solved in `routing run`, `pv-exist` still does not check ALL BOM).

**Update 2026-11-17:** handled in the automation (`routing run`, pv phase): ALL BOM creates a
version only for the active alt BOMs that have none yet on the routing (real alt BOM numbers from
`MAST` / `STKO`), see `docs/architecture.md` section 0. `pv-exist` (the check) still lists ALL BOM
rows without checking them.

A request with `Alt Bom = ALL BOM` normally means the routing has **no** production version yet,
so creating one version per alternative BOM (count 3 -> B1, B2, B3) is fine.

But a routing can already have a version for some alt BOMs and not others. Example: 5013300800,
M5013300 / 34 has 0004 (B1) while the material has 3 active alt BOMs. Creating "all" there would
duplicate B1. This is why ALL BOM rows are not checked automatically yet: look at `PV_FOUND` and
create only the missing ones.

If this gets automated later:
- check each alt BOM separately and report which exist / are missing;
- take the actual active alt BOM numbers from `MAST` / `STKO`, not `ALT_BOM_COUNT`: a material with
  active alt BOMs 1 and 3 has count 2, which would wrongly expect B1 + B2.
