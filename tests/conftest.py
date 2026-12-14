import pytest


@pytest.fixture(autouse=True)
def no_efficiency_file(monkeypatch):
    """`routing run` writes IdealCycleTime for Create rows: tests never read the real efficiency
    file. A test that needs lookup values sets add_tpm.load_efficiency_lookup itself."""
    from routing.opc import add_tpm
    monkeypatch.setattr(add_tpm, "load_efficiency_lookup", lambda: ({}, {}))
