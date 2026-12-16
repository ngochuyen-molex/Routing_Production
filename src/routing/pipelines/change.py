"""Run change requests (change template) in SAP and add the OpCenter cycle time columns.

    routing run-change FILE [--dry-run] [--rows 5-12] [--slow]

The change template is made by pipelines/change_import.py (import-change) or filled by hand.
"""
import pandas as pd

from routing.core.clean import clean_string, clean_tool
from routing.core.excel import clean_path
from routing.model.enums import Action
from routing.model.requests import InputError, request_from_row
from routing.pipelines import cycle_time_columns
from routing.pipelines.workbook import RequestWorkbook

OPC_COLUMNS = ["OPC_CURRENT_CYCLE_TIME", "OPC_AFTER_CYCLE_TIME"]    # current in OpCenter (reference), value to enter


# ------------------------------------------------------------------ OpCenter cycle time
def _current_cycle_time(existing, request):
    """mlxIdealCycleTime in OpCenter for material + resource (+ tool). The ERP route
    ('<material>-<group counter>') only picks between several matches: on a dry run the group
    counter is not in the file yet."""
    if existing.empty:
        return "not found"
    rows = existing[(existing["Name"].map(clean_string) == request.material)
                    & (existing["Resource"].map(clean_string) == request.resource)]
    tools = rows["ToolPlan"].map(clean_tool)
    rows = rows[tools == request.tool] if request.tool and (tools == request.tool).any() else rows[tools == ""]
    if request.key and len(rows) > 1:
        counter = request.key.counter
        route = request.material if counter in ("", "1") else f"{request.material}-{counter}"
        rows = rows[rows["mlxERPRoute"].map(clean_tool) == route]
    values = pd.to_numeric(rows["mlxIdealCycleTime"], errors="coerce").dropna().unique()
    if len(values) == 1:
        return int(values[0])
    return "several values" if len(values) else "not found"


def add_cycle_times(path, sheet=None, existing=None):
    """OPC_* columns on every change row: the cycle time from the After values (same formula,
    exclusions and efficiency lookup as opc add-tpm) = the value to enter in OpCenter, and the current
    value in OpCenter for reference (a note when there is no single value). OpCenter is never
    updated. existing = TPM rows (tests); None = read from OpCenter."""
    from routing.opc import add_tpm

    book = RequestWorkbook(path, sheet=sheet)
    requests = []
    for number, values in book.rows():
        try:
            request = request_from_row(number, values)
        except InputError:
            continue
        if request.action is Action.CHANGE:
            requests.append(request)
    if not requests:
        return book.path
    after = cycle_time_columns.cycle_times(requests, [r.params.after for r in requests],
                                           [r.params.unit_is_shot for r in requests])
    if existing is None:
        try:
            existing = add_tpm.fetch_existing_tool_plan_matrix(sorted({r.material for r in requests}))
        except Exception as error:          # OpCenter not reachable: the After cycle time is still written
            print(f"OpCenter not read: {error}")
    for request, value in zip(requests, after):
        row = request.excel_row
        if cycle_time_columns.is_excluded(request):
            book.write(row, OPC_COLUMNS[0], cycle_time_columns.EXCLUDED)
            continue
        # request.key: group / group counter of the file, or written there by run-change
        current = _current_cycle_time(existing, request) if existing is not None else "OpCenter not read"
        book.write(row, OPC_COLUMNS[0], current)
        book.write(row, OPC_COLUMNS[1], value)
    return book.save()


def run_change(path, rows=None, dry_run=False, slow=False, sheet=None):
    """Plan + run the change rows (routing phase only), then add the OpCenter cycle time columns."""
    from routing.pipelines.run import run

    path = clean_path(path)
    summary = run(path, phases=("routing",), only=Action.CHANGE, rows=rows, dry_run=dry_run, slow=slow,
                  sheet=sheet)
    add_cycle_times(path, sheet=sheet)
    return summary
