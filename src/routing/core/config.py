import os
from pathlib import Path

from dotenv import load_dotenv

# repo root = src/routing/core/config.py -> up 3
PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")

PLANT = os.getenv("ROUTING_PLANT", "1901")
SNOWFLAKE_CONNECTION = os.getenv("SNOWFLAKE_CONNECTION", "default")
SAP_CONNECTION_NAME = os.getenv("SAP_CONNECTION_NAME", "M04 [SSO]")     # entry name in SAP Logon

OUTPUT_DIR = Path(os.getenv("ROUTING_OUTPUT_DIR", PROJECT_ROOT / "output"))

# Max values per IN (...) list in one query
BATCH_SIZE = 500
