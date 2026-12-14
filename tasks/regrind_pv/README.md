# regrind_pv - missing production versions of the regrind BOM

One-time request, 2026-12-07. Not part of the main add / delete routing workflow.

## Purpose

Some routings had no production version for the regrind ("nhựa tái") alt BOM. The request notes said
"chưa có production version BOM nhựa tái của routing ..." for 9 materials. This script finds every
missing one and creates it in MM02.

## Files

| File | What |
|---|---|
| `regrind_pv.py` | the script |
| `regrind_input.xlsx` | input: sheet 1 = `Material` column; output: sheet `Regrind PV` (one row per version, RESULT column) |

## Usage

Run in the VS Code terminal (PowerShell), from the repo folder:

```
cd C:\Users\nguyeb3\Downloads\ROUTING

# 1. plan only: SAP is not touched, sheet 'Regrind PV' shows what would be created
python tasks\regrind_pv\regrind_pv.py tasks\regrind_pv\regrind_input.xlsx

# 2. create in SAP (SAP GUI open and logged in)
python tasks\regrind_pv\regrind_pv.py tasks\regrind_pv\regrind_input.xlsx --run

# add --slow to watch every SAP step
```

Before running:
- Close the Excel file. The script writes into it.
- Every run replaces sheet `Regrind PV`. Copy it first if you want to keep an earlier result.
- Complete the Snowflake browser login when it opens.

Run it again for other materials: replace the list in sheet 1 and run step 1 first.

## How it decides

- **Regrind alt BOM.** This is the active alt BOM (usage 1, status 01) whose BOM text (STKO-STKTX)
  contains `REGRIND`. If no BOM text says REGRIND and the material has only one alt BOM besides 1, that
  one is used, marked "assumed regrind".
- **Missing version.** An active, non-trial routing (MAPL / PLKO) with no production version on that alt
  BOM (MKAL). It covers every routing of the material, not only the routings named in the notes.
- **New version fields.**
  - Number: the next number below 5000.
  - Text: the text of the routing's alt BOM 1 version with `B1` -> `B2`, or else
    `<routing description> B2`. Only versions on alt BOM 1 are used as the model (a version on
    another alt BOM whose text says B1 by mistake, like MD55917/18 0008, is ignored).
  - Valid from today to 9999/12/31, task list type N, BOM usage 1.
- **No duplicates.** Before adding, the MM02 list is read: a version with the same text already in
  SAP is not created again (`already in SAP: <number>`). Snowflake can be a few minutes behind SAP.
- **Saving.** One MM02 save per material. RESULT says `created ...` only after the save went
  through. If anything fails, the material is left without saving (SAP reset: `/n`, popups closed)
  and all its rows say `failed, not saved`. If the reset fails too, the script stops.
- **Selected rows only.** If sheet 1 has `group` / `group counter` columns, only those rows are created.
  Rows whose RESULT is `created ...` or `already in SAP ...` are skipped.
- **Excel left open.** The result goes to `<file>_regrind_pv.csv` next to the Excel file instead,
  so a run that already changed SAP is never lost.

## Result of the run (2026-12-07)

19 versions were created. They are listed in sheet `Regrind PV`, rebuilt from MKAL.
- All 9 materials use alt BOM 2 as the regrind BOM. 5013310308 has a blank BOM text (assumed regrind).
- Created beyond the notes: 5047412509 M0474125/28, 559172220 MD55917/67 and MD55917/1.
  MD55917/1 still has no B1 version.
- Not changed: 559172220 MD55917/18. Its version 0008 is on alt BOM 2, but its text says B1.
- Check 2026-12-08 (plan only, on a copy of the input): `no missing regrind version` - all 19 are in
  Snowflake.

## Limits

- The text always ends in ` B<alt bom>`. Stamping (STP) versions have no ` B<n>` in the main tool
  (`docs/production_version.md`); this script does not know the Dept. All 9 materials here are
  molding. Check the text before running it for STP materials.
- Run from this repo folder or with the `routing` package installed (see the main `README.md`, Setup).
