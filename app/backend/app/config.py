"""Settings. Each one can be changed with an environment variable."""

import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./netpulse.db")
CHECK_INTERVAL_SECONDS = int(os.getenv("CHECK_INTERVAL_SECONDS", "60"))
CHECK_TIMEOUT_SECONDS = float(os.getenv("CHECK_TIMEOUT_SECONDS", "5"))
RESULT_RETENTION_DAYS = int(os.getenv("RESULT_RETENTION_DAYS", "7"))
PORT_SCAN_INTERVAL_HOURS = float(os.getenv("PORT_SCAN_INTERVAL_HOURS", "24"))
