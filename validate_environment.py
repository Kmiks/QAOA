"""Lightweight checks for the pinned Python environment and local input datasets."""

import csv
import importlib
import pathlib
import sys
import zipfile


ROOT = pathlib.Path(__file__).resolve().parent
REQUIRED_PACKAGES = {
    "numpy": "numpy",
    "scipy": "scipy",
    "pandas": "pandas",
    "polars": "polars",
    "matplotlib": "matplotlib",
    "qiskit": "qiskit",
}
RBA_COLUMNS = {
    "Login Timestamp",
    "User ID",
    "Country",
    "ASN",
    "User Agent String",
    "Login Successful",
    "Is Attack IP",
    "Is Account Takeover",
}
HONEYPOT_COLUMNS = {"timestamp", "ip", "event_type", "message"}
errors = []


def fail(message):
    errors.append(message)
    print(f"ERROR: {message}")


print(f"Python {sys.version.split()[0]} ({sys.executable})")
if sys.version_info[:2] != (3, 12):
    fail("Use the project's Python 3.12 virtual environment.")

for package, module_name in REQUIRED_PACKAGES.items():
    try:
        module = importlib.import_module(module_name)
        print(f"{package} {getattr(module, '__version__', 'installed')}")
    except ImportError as exc:
        fail(f"Cannot import {package}: {exc}")

data_dir = ROOT / "data"
honeypot_path = data_dir / "ssh_honeypot_dataset.csv"
rba_path = data_dir / "rba-dataset.zip"
lanl_path = data_dir / "lanl-auth-dataset-1-00.bz2"

if not honeypot_path.is_file():
    fail(f"Required dataset missing: {honeypot_path.relative_to(ROOT)}")
else:
    try:
        with honeypot_path.open("r", encoding="utf-8-sig", newline="") as stream:
            columns = set(next(csv.reader(stream)))
        if not HONEYPOT_COLUMNS.issubset(columns):
            fail(f"Honeypot CSV is missing expected columns: {sorted(HONEYPOT_COLUMNS - columns)}")
        else:
            print(f"Honeypot CSV header OK: {honeypot_path.name}")
    except (OSError, UnicodeError, StopIteration, csv.Error) as exc:
        fail(f"Cannot read honeypot CSV header: {exc}")

if not rba_path.is_file():
    fail(f"Required dataset missing: {rba_path.relative_to(ROOT)}")
else:
    try:
        with zipfile.ZipFile(rba_path) as archive:
            csv_members = [name for name in archive.namelist() if name.lower().endswith(".csv")]
            if not csv_members:
                fail("RBA ZIP does not contain a CSV file.")
            else:
                with archive.open(csv_members[0]) as member:
                    columns = set(next(csv.reader((line.decode("utf-8-sig") for line in member), strict=True)))
                if not RBA_COLUMNS.issubset(columns):
                    fail(f"RBA CSV is missing expected columns: {sorted(RBA_COLUMNS - columns)}")
                else:
                    print(f"RBA ZIP header OK: {csv_members[0]}")
    except (OSError, UnicodeError, StopIteration, csv.Error, zipfile.BadZipFile) as exc:
        fail(f"Cannot inspect RBA ZIP: {exc}")

if lanl_path.is_file():
    try:
        with lanl_path.open("rb") as stream:
            if stream.read(3) != b"BZh":
                fail("LANL file does not have a bzip2 signature.")
            else:
                print(f"Optional LANL dataset present: {lanl_path.name}")
    except OSError as exc:
        fail(f"Cannot read LANL dataset: {exc}")
else:
    print("Optional LANL dataset absent; run_all.ps1 uses the project's documented fallback.")

if errors:
    raise SystemExit(1)
print("Environment validation passed.")
