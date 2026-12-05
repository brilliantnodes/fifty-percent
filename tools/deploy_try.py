#!/usr/bin/env python3
"""Deploy the try contract: one FiftyPercent contract on GenLayer Studio where visitors open their own payments.
Its authority is a key kept in LIVE_KEY_DIR (never printed); its edition is the stories' first edition.

    LIVE_KEY_DIR=/home/claude/ic-keys-fiftypercent /home/claude/live-venv/bin/python tools/deploy_try.py

Writes config/try.json and points web/src/config.js at the new address."""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stories as st  # noqa: E402
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
code = (ROOT / "contracts" / "fifty_percent.py").read_text()
acc = S.make_accounts("fp-try", ["deployer", "authority"], fund=5)
tx, addr, r = S.deploy("deployer", code, [acc["authority"], st.EDITION])
log(f"try contract at {addr} ({r.get('status')} / {r.get('execution')})")
if r.get("execution") != "SUCCESS":
    sys.exit(1)
(ROOT / "config").mkdir(exist_ok=True)
(ROOT / "config" / "try.json").write_text(json.dumps({"address": addr, "tx": tx, "deployed": utc(), "authority": acc["authority"], "edition": st.EDITION,
                                                      "code_sha256": hashlib.sha256(code.encode()).hexdigest()}, indent=1))
cfg = ROOT / "web" / "src" / "config.js"
cfg.write_text(re.sub(r'export const TRY_ADDRESS = "[^"]*";', f'export const TRY_ADDRESS = "{addr}";', cfg.read_text()))
print(addr)
