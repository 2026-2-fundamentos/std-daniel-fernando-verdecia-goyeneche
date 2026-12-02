import csv
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

EXPECTED_COLUMNS = ["factory_id", "machine_id", "daily_units_produced", "factory_date"]
KEY_COLUMNS = ("factory_id", "machine_id", "factory_date")
EXPORT_NAME = "machine_throughput_export.csv"
MAX_LISTED_ERRORS = 100
INTEGER_PATTERN = re.compile(r"-?\d+")
DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")


def find_activity_dir():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "tests").is_dir():
            return parent
    return here.parents[1]


ACTIVITY_DIR = find_activity_dir()
REPORT_PATH = ACTIVITY_DIR / "submission" / "validation_report.json"


def find_data_dir():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).resolve()
    for root in (ACTIVITY_DIR, Path.cwd(), Path("/mnt/user-data/uploads")):
        for match in root.rglob(EXPORT_NAME):
            return match.parent
    raise FileNotFoundError(EXPORT_NAME)


def parse_integer(value):
    if value is None or not INTEGER_PATTERN.fullmatch(value.strip()):
        return None
    return int(value.strip())


def parse_date(value):
    if value is None or not DATE_PATTERN.fullmatch(value.strip()):
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def validate_file(path):
    errors = []
    counts = Counter()
    row_count = 0
    seen_keys = {}
    factories = set()
    machines = set()
    dates = []
    total_units = 0

    def add_error(error_type, line=None, **details):
        counts[error_type] += 1
        if len(errors) < MAX_LISTED_ERRORS:
            entry = {"type": error_type}
            if line is not None:
                entry["line"] = line
            entry.update(details)
            errors.append(entry)

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        missing = [c for c in EXPECTED_COLUMNS if c not in header]
        unexpected = [c for c in header if c not in EXPECTED_COLUMNS]
        if missing:
            add_error("missing_columns", columns=missing)
        if unexpected:
            add_error("unexpected_columns", columns=unexpected)

        if not missing:
            for line, row in enumerate(reader, start=2):
                row_count += 1

                if None in row:
                    add_error("malformed_row", line)
                    continue

                empty = [c for c in EXPECTED_COLUMNS if row[c] is None or row[c].strip() == ""]
                for column in empty:
                    add_error("missing_value", line, column=column)

                factory_id = parse_integer(row["factory_id"]) if "factory_id" not in empty else None
                machine_id = parse_integer(row["machine_id"]) if "machine_id" not in empty else None
                units = None
                factory_date = None

                for column, parsed in (("factory_id", factory_id), ("machine_id", machine_id)):
                    if column not in empty and parsed is None:
                        add_error("invalid_integer", line, column=column, value=row[column])

                if "daily_units_produced" not in empty:
                    units = parse_integer(row["daily_units_produced"])
                    if units is None:
                        add_error(
                            "invalid_integer",
                            line,
                            column="daily_units_produced",
                            value=row["daily_units_produced"],
                        )
                    elif units < 0:
                        add_error("negative_production", line, value=units)

                if "factory_date" not in empty:
                    factory_date = parse_date(row["factory_date"])
                    if factory_date is None:
                        add_error("invalid_date", line, value=row["factory_date"])

                if factory_id is not None and machine_id is not None and factory_date is not None:
                    key = (factory_id, machine_id, factory_date.isoformat())
                    if key in seen_keys:
                        add_error(
                            "duplicate_key",
                            line,
                            first_line=seen_keys[key],
                            key=dict(zip(KEY_COLUMNS, key)),
                        )
                    else:
                        seen_keys[key] = line

                if factory_id is not None:
                    factories.add(factory_id)
                if machine_id is not None:
                    machines.add(machine_id)
                if factory_date is not None:
                    dates.append(factory_date)
                if units is not None and units >= 0:
                    total_units += units

    result = {
        "file": path.name,
        "valid": not counts,
        "row_count": row_count,
        "error_count": sum(counts.values()),
        "errors_by_type": dict(sorted(counts.items())),
        "errors": errors,
    }
    if not counts:
        result["stats"] = {
            "factories": len(factories),
            "machines": len(machines),
            "date_min": min(dates).isoformat() if dates else None,
            "date_max": max(dates).isoformat() if dates else None,
            "total_units_produced": total_units,
        }
    return result


def main():
    data_dir = find_data_dir()
    results = [validate_file(p) for p in sorted(data_dir.glob("*.csv"))]
    report = {
        "summary": {
            "files_checked": len(results),
            "valid_files": sum(r["valid"] for r in results),
            "invalid_files": sum(not r["valid"] for r in results),
        },
        "files": results,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

#final
if __name__ == "__main__":
    main()


