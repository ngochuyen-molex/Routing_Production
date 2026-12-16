"""OpCenter mlxIdealCycleTime written to the request sheet (information only, OpCenter is not updated).

    Create rows: IdealCycleTime         (routing run, also --dry-run)
    Change rows: OPC_AFTER_CYCLE_TIME   (routing run-change, pipelines/change.py)

Same formula (opc/cycle_time.py), efficiency lookup and excluded resources as opc add-tpm.
"""
import pandas as pd

from routing.model.enums import Action
from routing.opc.cycle_time import ideal_cycle_times

CREATE_COLUMN = "IdealCycleTime"
EXCLUDED = "excluded resource"


def is_excluded(request):
    from routing.opc import add_tpm
    return request.resource.upper() in add_tpm.EXCLUDED_RESOURCES


def cycle_times(requests, values, unit_is_shot):
    """Rounded cycle time per request (None when it cannot be calculated). values[i] = the
    CreateParams / ChangeValues of requests[i]; unit_is_shot[i]: Shot/H -> x tool cavity, Pcs/H -> x 1."""
    from routing.opc import add_tpm

    efficiency_lookup, utilization_lookup = add_tpm.load_efficiency_lookup()
    index = range(len(requests))
    number = lambda name: pd.Series([getattr(v, name) for v in values], index=index, dtype="Float64")
    resource = pd.Series([r.resource for r in requests], index=index)
    multiplier = number("tool_cavity").fillna(1).where(pd.Series(unit_is_shot, index=index), 1)
    cycle = ideal_cycle_times(
        dept=pd.Series([r.dept.value for r in requests], index=index),
        tool=pd.Series([r.tool for r in requests], index=index),
        capacity=number("capacity"), capacity_multiplier=multiplier,
        efficiency=number("efficiency"), utilization=number("utilization"),
        resource_efficiency=resource.map(efficiency_lookup).astype("Float64"),
        resource_utilization=resource.map(utilization_lookup).astype("Float64"))[0]
    return [None if pd.isna(c) else int(round(c)) for c in cycle]


def write_create_cycle_times(book, requests):
    """IdealCycleTime on every Create row (Capacity = Shot/H, as the add-tpm 'Capacity' column).
    Written to the request sheet; the caller saves."""
    requests = [r for r in requests if r.action is Action.CREATE]
    if not requests:
        return
    values = cycle_times(requests, [r.params for r in requests], [True] * len(requests))
    for request, value in zip(requests, values):
        book.write(request.excel_row, CREATE_COLUMN, EXCLUDED if is_excluded(request) else value)
