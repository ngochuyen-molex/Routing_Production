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

1. **Before SAP, from Snowflake**: `CreateRouting.plan` picks the source routing by group + group
   counter (`MaterialRoutings.copy_source`): status 4, not deletion-flagged, trial / not trial as the
   resource, same sorting shape (YMHI step present exactly when `Sorting/ Lubricant` is given), whole
   operation overview fits the department layout (`check_layout_fit`). Shown on the Plan sheet and in
   `COPY_FROM_PLANNED`, also on `--dry-run`. Override: `COPY_FROM_GROUP` / `COPY_FROM_GC`, same checks.
2. **In SAP** (`sap/screens/ca01.choose_copy_source`): "Select Type" -> Continue; "Select Object to be
   Copied" -> source material + plant; copy list 2120 -> the row whose **group + counter** match the
   planned source is double-clicked (not matched by description); no list -> accepted only when the
   source material has exactly one routing.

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

## Use from other code

```python
from routing.checks.delete_status import check_routing_deleted_status

df = check_routing_deleted_status(df)   # DataFrame in, DataFrame out
```

Every check has a pure `check_xxx(df, conn=None, plant=PLANT)` function and a `run(path)`
wrapper that reads and writes Excel. Pass `conn` to reuse one Snowflake connection.
