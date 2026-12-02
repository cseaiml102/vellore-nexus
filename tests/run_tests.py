import os, sys, tempfile, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["VNEXUS_DB_PATH"] = _tmp.name
os.environ["VNEXUS_RATE_LIMIT_AUTH_RPM"] = "500"
os.environ["VNEXUS_RATE_LIMIT_API_RPM"] = "5000"

from fastapi.testclient import TestClient
from backend.app import config
from backend.app.main import app
from db.seed import seed_database

config.DB_PATH = _tmp.name
seed_database(_tmp.name)

import tests.test_platform_suite as suite

test_fns = [getattr(suite, name) for name in dir(suite) if name.startswith("test_")]
passed = 0
failed = 0
with TestClient(app) as client:
    for fn in test_fns:
        try:
            fn(client)
            print(f"  [PASS] {fn.__name__}")
            passed += 1
        except Exception as e:
            print(f"  [FAIL] {fn.__name__}: {e}")
            traceback.print_exc()
            failed += 1

print(f"\nAutomated Backend/Security/Concurrency Suite: {passed}/{passed+failed} passed")
os.unlink(_tmp.name)
sys.exit(0 if failed == 0 else 1)
