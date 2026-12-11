"""Builds a throwaway demo database for presentations: ~40 made-up CSPs, issues across all four devices, resolved tickets with
who fixed them, and an enrollment registry. EVERYTHING is invented - no real CSP, person, phone number or account appears.

Usage (the START_DEMO.bat does this for you):  python seed_demo.py <path-to-new-demo.db>
"""
import os
import random
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)
sys.path.insert(0, HERE)          # also works when this file sits beside app.py (inside the demo container)

random.seed(7)
PLACES = ["Rampur", "Sundarpur", "Nayagaon", "Chandpur", "Lakhimpur", "Bhagwanpur", "Rajapur", "Devgarh", "Keshavpur", "Mohanpur",
          "Shivpuri", "Kishanganj", "Ramnagar", "Dhanpur", "Haripur", "Madhopur", "Gopalganj", "Anandpur", "Saraipur", "Jaitpur"]
TECHS = ["Demo Technician A", "Demo Technician B", "Demo Technician C"]


def finding(code, device, title, symptom, cause, actions, severity="high", state="DRIVER_ISSUE", category="driver", blocks=True):
    return {"code": code, "device": device, "state": state, "severity": severity, "title": title, "symptom": symptom,
            "root_cause": cause, "confidence": "confirmed", "category": category,
            "evidence": ["Checked by the agent on this PC", "Reported by Windows"], "actions": actions,
            "operator_action": True, "auto_fix": None, "blocks": blocks}


def diag(state="HEALTHY", severity="none", findings=(), summary="No problem found by the checks below"):
    return {"health_state": state, "severity": severity, "summary": summary, "findings": list(findings), "notes": [],
            "checked": ["Whether Windows lists the device", "Windows device status and error code"],
            "not_checked": ["A live test of the device (never done automatically)"],
            "impact": {"workflows": [], "assessment": "Likely affected while this device is down.", "workaround": "Visit the CSP.",
                       "revenue": "Not calculable: no transaction data is connected.", "confirmed": False, "required": True},
            "last_healthy_at": None, "verification": None}


def legacy(ok=True, status="OK", present=True):
    return {"configured": True, "present": present, "ok": ok, "status": status, "verified": True}


SCENARIOS = [
    ("healthy", None),
    ("healthy", None), ("healthy", None), ("healthy", None), ("healthy", None), ("healthy", None),
    ("printer_missing", None), ("printer_driver", None), ("microatm_software", None), ("biometric_stopped", None),
    ("gps_flapping", None), ("healthy", None), ("healthy", None), ("stale", None), ("offline", None), ("absent", None),
]


def build(db_path: str):
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    os.environ["CSP_MONITOR_DB_PATH"] = db_path
    os.environ.setdefault("CSP_MONITOR_SECRET_KEY", "demo-only-secret-key-not-for-production")
    os.environ["CSP_MONITOR_MAINTENANCE"] = "0"
    os.environ.setdefault("CSP_MONITOR_LOG_PATH", os.path.join(os.path.dirname(db_path), "demo.log"))
    import db
    db.setup()
    import app as app_module
    from security import generate_api_key, hash_api_key, key_suffix
    flask_app = app_module.create_app()
    client = flask_app.test_client()
    now = datetime.now(timezone.utc)

    csps = []
    for i in range(40):
        place = PLACES[i % len(PLACES)]
        csps.append(("DM1A%05d" % (i + 1), "Demo Kiosk %s %02d" % (place, i // len(PLACES) + 1)))

    with db.get_connection() as conn:
        for cid, name in csps:
            conn.execute("INSERT OR IGNORE INTO csp_registry (csp_id, name, pre_approved, created_at) VALUES (?,?,0,?)",
                         (cid, name, now.isoformat(timespec="seconds")))
        conn.commit()

    for i, (cid, name) in enumerate(csps):
        kind = SCENARIOS[i % len(SCENARIOS)][0]
        key = generate_api_key()
        with db.get_connection() as conn:
            conn.execute("INSERT INTO api_keys (csp_id, api_key_hash, api_key_suffix, name, active, created_at) VALUES (?,?,?,?,1,?)",
                         (cid, hash_api_key(key), key_suffix(key), name, now.isoformat(timespec="seconds")))
            conn.commit()
        printer, microatm, bio, gps = legacy(status="idle (ready)"), legacy(), legacy(), legacy()
        dg = {d: diag() for d in ("printer", "microatm", "biometric", "gps")}
        if kind == "printer_missing":
            printer = legacy(False, "not detected", False)
            dg["printer"] = diag("DEVICE_NOT_DETECTED", "high", [finding(
                "PRINTER_NOT_DETECTED", "printer", "Passbook printer not detected", "Windows does not list the passbook printer",
                "The printer is switched off, or its USB cable is loose or faulty.",
                ["Check the printer power and USB cable", "Plug it into another USB port", "Restart the PC"], state="NOT_DETECTED", category="connection")],
                "Passbook printer not detected")
        elif kind == "printer_driver":
            printer = legacy(False, "driver missing")
            dg["printer"] = diag("DRIVER_ISSUE", "medium", [finding(
                "PRINTER_DRIVER_MISSING", "printer", "Passbook printer connected but not installed in Windows",
                "The printer is plugged in but Windows has no printer driver for it", "The vendor driver is not installed.",
                ["Install the passbook printer driver supplied by the vendor", "Restart the PC"], severity="medium")], "Printer driver missing")
        elif kind == "microatm_software":
            dg["microatm"] = diag("SOFTWARE_ISSUE", "high", [finding(
                "MICROATM_SOFTWARE_OUTDATED", "microatm", "Micro-ATM software (Ingenico LLT) is out of date",
                "Installed version is older than the required version", "A newer version of the micro-ATM software is required.",
                ["Install the latest micro-ATM software", "Restart the PC"], state="SOFTWARE_ISSUE", category="software")], "Software out of date")
        elif kind == "biometric_stopped":
            bio = legacy(False, "RD service stopped")
            dg["biometric"] = diag("SERVICE_ISSUE", "high", [finding(
                "RD_SERVICE_STOPPED", "biometric", "Fingerprint scanner RD service is stopped", "Aadhaar authentication cannot start",
                "The scanner's RD service is not running.", ["Start the RD service", "Restart the PC"], state="SERVICE_ISSUE", category="software")],
                "RD service stopped")
        elif kind == "gps_flapping":
            dg["gps"] = diag("INTERMITTENT", "medium", [finding(
                "REPEATED_DISCONNECTS", "gps", "The GPS dongle keeps disconnecting and reconnecting", "Disconnected 9 times in the last hour",
                "Loose USB connection or a faulty cable or port.", ["Replace the USB cable", "Use a different USB port"],
                severity="medium", state="INTERMITTENT", category="connection", blocks=False)], "GPS keeps disconnecting")
        body = {"csp_id": cid, "schema_version": 4, "agent_version": "2.5.3", "hostname": "DEMO-PC-%02d" % (i + 1), "os_info": "Windows 10 Pro",
                "printer": printer, "microatm": microatm, "biometric": bio, "gps": gps, "diagnosis": dg}
        for _ in range(4):
            r = client.post("/api/report", headers={"X-API-Key": key}, json=body)
            assert r.status_code == 200, r.get_data(as_text=True)

    # connectivity: some CSPs are stale / offline / absent for 3+ days
    with db.get_connection() as conn:
        for i, (cid, _n) in enumerate(csps):
            kind = SCENARIOS[i % len(SCENARIOS)][0]
            age = {"stale": timedelta(minutes=40), "offline": timedelta(hours=30), "absent": timedelta(hours=100)}.get(kind)
            if age:
                conn.execute("UPDATE csps SET last_seen=? WHERE csp_id=?", ((now - age).isoformat(timespec="seconds"), cid))
        # resolved tickets: who fixed what, and how long it took (all invented)
        fixes = [("printer", "PRINTER_NOT_DETECTED", "Passbook printer not detected", "reconnected", "Re-plugged the USB cable", 95),
                 ("printer", "PRINTER_DRIVER_MISSING", "Passbook printer connected but not installed in Windows", "driver", "Installed the vendor driver", 140),
                 ("microatm", "MICROATM_SOFTWARE_OUTDATED", "Micro-ATM software (Ingenico LLT) is out of date", "software", "Installed the latest LLT", 70),
                 ("biometric", "RD_SERVICE_STOPPED", "Fingerprint scanner RD service is stopped", "settings", "Started the RD service", 55),
                 ("gps", "REPEATED_DISCONNECTS", "The GPS dongle keeps disconnecting and reconnecting", "reconnected", "Replaced the USB cable", 180),
                 ("printer", "PRINTER_NOT_DETECTED", "Passbook printer not detected", "reconnected", "Switched the printer on and re-seated the cable", 40)]
        for n, (dev, code, title, ftype, note, minutes) in enumerate(fixes):
            cid = csps[20 + n][0]
            first = now - timedelta(days=1, hours=n)
            cur = conn.execute(
                "INSERT INTO device_issues (csp_id, device, code, severity, title, status, first_seen, last_seen, resolved_at) "
                "VALUES (?,?,?,?,?,'RESOLVED',?,?,?)",
                (cid, dev, code, "high", title, first.isoformat(timespec="seconds"), first.isoformat(timespec="seconds"),
                 (first + timedelta(minutes=minutes + 8)).isoformat(timespec="seconds")))
            conn.execute(
                "INSERT INTO issue_fixes (issue_id, csp_id, device, code, fixed_by, fixed_by_name, fix_type, note, reported_at, issue_first_seen) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (cur.lastrowid, cid, dev, code, "demo.tech%d" % (n % 3 + 1), TECHS[n % 3], ftype, note,
                 (first + timedelta(minutes=minutes)).isoformat(timespec="seconds"), first.isoformat(timespec="seconds")))
        conn.commit()


if __name__ == "__main__":
    target = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "demo_data", "monitor.db"))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    for ext in ("", "-wal", "-shm"):
        if os.path.exists(target + ext):
            os.remove(target + ext)
    build(target)
    print("Demo database ready:", target)
