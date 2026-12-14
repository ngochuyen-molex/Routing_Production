# One-time / occasional requests

Each folder is one request that came up outside the main workflow (`src/routing`, `routing run`).
A folder holds the script, its input Excel and a README with the purpose and the commands to run.
The scripts use the `routing` package (SAP screens, Snowflake helpers). Nothing in `src/routing`
uses them.

| Folder | Date | What |
|---|---|---|
| [`regrind_pv/`](regrind_pv/README.md) | 2026-12-07 | Add missing production versions of the regrind alt BOM (MM02) |

New request: copy a folder, write its README, and add a row here. If a request becomes regular,
move it into `src/routing` and give it a `routing` command.
