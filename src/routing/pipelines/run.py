"""`routing run`: plan every row (Snowflake), then run the steps phase by phase (docs/architecture.md 6.7)."""
from dataclasses import dataclass, field

from routing.model.enums import PHASES, Action, Status
from routing.model.requests import InputError, request_from_row
from routing.model.result import StepResult
from routing.model.row_state import InvalidRow, RowState
from routing.pipelines import recipes as recipe_book
from routing.pipelines.cycle_time_columns import write_create_cycle_times
from routing.pipelines.workbook import RequestWorkbook
from routing.sap.session import SapSkip
from routing.steps.base import Context

# Plant material status (MARC.MMSTA) starting with E (E1 obsolete with replacement, E2 obsolete
# without, E3 not active in this plant): the whole row is skipped while planning, every phase.
# Other statuses (S1 "S+E in this plant", S2 "S+E in other plants") go ahead; their SAP warning
# gets an extra Enter (SapSession.pass_warnings).
SKIP_STATUS_PREFIX = "E"
STATUS_TEXTS = {"E1": "obsolete with replacement", "E2": "obsolete without replacement",
                "E3": "not active in this plant"}


def skip_reason(status):
    """'' = run the row, else why the whole row is skipped."""
    if not status.upper().startswith(SKIP_STATUS_PREFIX):
        return ""
    text = STATUS_TEXTS.get(status.upper())
    return f"material status {status}" + (f" ({text})" if text else "")


@dataclass
class RunSummary:
    path: str = ""
    planned: int = 0
    invalid: int = 0
    counts: dict = field(default_factory=dict)          # "Done" / "Skipped" / "Failed" / "Not run" -> n
    aborted: str = ""                                   # why the run stopped early ('' = it did not)

    def add(self, status):
        self.counts[status] = self.counts.get(status, 0) + 1

    def __str__(self):
        parts = ", ".join(f"{k}: {v}" for k, v in sorted(self.counts.items())) or "no steps run"
        text = f"{self.planned} rows planned, {self.invalid} invalid. Steps - {parts}. Saved to: {self.path}"
        return f"RUN STOPPED - {self.aborted}\n{text}" if self.aborted else text


def parse_rows(rows, only=None, row_numbers=None):
    """[(row number, values)] -> RowState list + InvalidRow list."""
    states, invalid = [], []
    for number, values in rows:
        if row_numbers and number not in row_numbers:
            continue
        try:
            request = request_from_row(number, values)
        except InputError as error:
            invalid.append(InvalidRow(number, str(error)))
            continue
        if only and request.action is not only:
            continue
        states.append(RowState(request=request))
    states.sort(key=lambda s: s.request.action is not Action.DELETE)     # deletes first, stable
    return states, invalid


def create_key(request):
    """What makes two Add rows ask for the same new routing."""
    sorting = getattr(request.params, "sorting", "") or ""
    return (request.material, request.resource.upper(), (request.tool or "").upper(), sorting.upper())


def duplicate_reasons(states):
    """{excel row: reason} for Add rows that repeat an earlier Add row of the file. Both would be
    planned before either is created (and Snowflake may not show the first one yet on a rerun), so
    only the first is planned; the later ones skip every step."""
    first, reasons = {}, {}
    for row in sorted(states, key=lambda s: s.request.excel_row):
        if row.request.action is not Action.CREATE:
            continue
        key = create_key(row.request)
        if key in first:
            reasons[row.request.excel_row] = f"same request as row {first[key]}"
        else:
            first[key] = row.request.excel_row
    return reasons


def plan_rows(states, ctx, phases=PHASES, recipes=recipe_book.RECIPES):
    materials = [s.request.material for s in states]
    # + the refer_material of Create rows (copy source of another material), one query for all
    ctx.load_routings(materials + [s.request.source_material for s in states])
    ctx.load_material_status(materials)
    ctx.load_alt_boms(materials)
    changes = [s.request.material for s in states if s.request.action is Action.CHANGE]
    if changes:
        ctx.load_routing_values(changes)
    duplicates = duplicate_reasons(states)
    for row in states:
        steps = recipe_book.steps_for(row, phases, recipes)
        row.plan.steps = [s.name for s in steps]
        reason = (skip_reason(ctx.material_status(row.request.material))
                  or duplicates.get(row.request.excel_row, ""))
        for step in steps:
            if row.done(step.name):
                continue
            if reason:                                  # never open CA01 / CA02 / MM02 for this row
                row.plan.skip[step.name] = reason
                continue
            try:
                step.plan(row, ctx)
            except Exception as error:          # never stop the whole plan for one row
                row.plan.errors[step.name] = f"planning failed: {error}"


class RunAborted(RuntimeError):
    """SAP could not be brought back to a clean screen: every next row would fail or type into the
    wrong screen, so the run stops (results so far are saved; rerun continues from there)."""


def _reset(ctx):
    """Leave SAP without saving so the next row starts clean; '' or the reason it failed."""
    try:
        ctx.sap.reset()
        return ""
    except Exception as error:
        ctx.sap_lost = str(error) or type(error).__name__
        return f" (SAP reset failed: {ctx.sap_lost})"


def _sap_state(ctx):
    """Screen + status bar text at the moment of the error ('' when SAP can't be read)."""
    try:
        return ctx.sap.where()
    except Exception:
        return ""


def safe_run(step, row, ctx):
    """Run one step; any error -> log the SAP screen / status bar -> SAP reset (/n, popups closed,
    leave WITHOUT saving) -> Failed, and the run goes on with the next row. Save is never pressed
    for a failed step: steps press it only as their last action. Only when the reset itself fails
    is the run stopped (RunAborted in execute)."""
    try:
        return step.run(row, ctx)
    except SapSkip as skip:                     # material refused by SAP (E3 / not exist): skip as UiPath did
        return StepResult.skipped(str(skip) + _reset(ctx))
    except Exception as error:
        message = str(error) or type(error).__name__
        if ctx._sap is not None:
            state = _sap_state(ctx)             # read before the reset clears the screen
            if state and state not in message:
                message += f" [SAP: {state}]"
            message += _reset(ctx)
        return StepResult.failed(message)


def execute(states, book, ctx, summary, phases=PHASES, recipes=recipe_book.RECIPES):
    for phase in PHASES:
        if phase not in phases:
            continue
        for row in states:
            changed = False
            for step in recipe_book.steps_for(row, [phase], recipes):
                if row.done(step.name):
                    continue
                if step.name in row.plan.skip:
                    result = StepResult.skipped(row.plan.skip[step.name])
                elif step.name in row.plan.errors:
                    result = StepResult.failed(row.plan.errors[step.name])
                elif recipe_book.earlier_failed(row, step, recipes):
                    summary.add("Not run")
                    continue
                else:
                    print(f"Row {row.request.excel_row} {row.request.material}: {step.name} ...")
                    result = safe_run(step, row, ctx)
                    print(f"  -> {result.cell()}")
                row.results[step.name] = result
                book.write_result(row, step.name)
                book.log(row, step.name, result)
                summary.add(result.status.value)
                changed = True
            if changed:
                book.save()                     # after every row
            if getattr(ctx, "sap_lost", ""):
                raise RunAborted(f"stopped after row {row.request.excel_row}: SAP could not be reset "
                                 f"({ctx.sap_lost}); check SAP, then run again (finished steps are kept)")


def run(path, phases=PHASES, only=None, rows=None, dry_run=False, slow=False, sheet=None,
        ctx=None, recipes=recipe_book.RECIPES):
    book = RequestWorkbook(path, sheet=sheet)
    step_names = [s.name for s in recipe_book.all_steps(recipes)]
    states, invalid = parse_rows(book.rows(), only=only, row_numbers=rows)
    values_by_row = dict(book.rows())
    for row in states:
        # Done stays done; a Skipped step is planned again, so a fixed input (refer_* columns,
        # group / group counter, Tool) runs it - unchanged inputs give the same skip
        previous = book.previous_results(values_by_row[row.request.excel_row], step_names)
        row.results = {name: r for name, r in previous.items() if r.status is not Status.SKIPPED}

    own_ctx = ctx is None
    ctx = ctx or Context(dry_run=dry_run, slow=slow)
    summary = RunSummary(planned=len(states), invalid=len(invalid))
    try:
        plan_rows(states, ctx, phases, recipes)
        book.write_plan(states, invalid)
        book.write_alt_boms(states, ctx)                                  # every row, also on --dry-run
        write_create_cycle_times(book, [row.request for row in states])   # Create rows, also on --dry-run
        if not dry_run:
            try:
                execute(states, book, ctx, summary, phases, recipes)
            except RunAborted as stop:
                summary.aborted = str(stop)
        summary.path = str(book.save())
    finally:
        if own_ctx:
            ctx.close()
    print(summary)
    return summary
