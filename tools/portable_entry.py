"""Frozen console entry point; the self-test never authenticates or changes SAP."""
import importlib
import sys

from routing.cli import CHECKS, OPC, main


def self_test():
    from routing.core.config import PROJECT_ROOT

    modules = {entry[0] for entry in CHECKS.values()} | set(OPC.values())
    modules.update({"routing.pipelines.run", "routing.pipelines.change",
                    "routing.pipelines.change_import", "win32com.client", "pythoncom",
                    "pywintypes", "pyodbc", "snowflake.connector"})
    for name in sorted(modules):
        importlib.import_module(name)
    print(f"Portable imports OK; settings folder: {PROJECT_ROOT}")
    print("No authentication, database query, or SAP action was performed.")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--portable-self-test"]:
        sys.exit(self_test())
    sys.exit(main(sys.argv[1:] or ["--help"]))
