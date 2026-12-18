import os
import sys
from pathlib import Path

from dotenv import load_dotenv

def application_root():
    # Frozen support files live under _internal; editable settings belong beside the EXE.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


PROJECT_ROOT = application_root()
load_dotenv(PROJECT_ROOT / ".env")

PLANT = os.getenv("ROUTING_PLANT", "1901")
SNOWFLAKE_CONNECTION = os.getenv("SNOWFLAKE_CONNECTION", "default")
SAP_CONNECTION_NAME = os.getenv("SAP_CONNECTION_NAME", "M04 [SSO]")     # entry name in SAP Logon

OUTPUT_DIR = Path(os.getenv("ROUTING_OUTPUT_DIR", PROJECT_ROOT / "output"))

# Max values per IN (...) list in one query
BATCH_SIZE = 500
