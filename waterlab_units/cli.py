"""CSV/JSON CLI; no network access, no implicit file overwrites."""
import argparse
import csv
import json
import sys
from pathlib import Path
from .core import normalize_record


def _reject_duplicate(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_nonfinite(s):
    raise ValueError(f"non-standard JSON number: {s}")


def read_rows(stream, fmt, delimiter):
    if fmt == "json":
        rows = json.load(stream, object_pairs_hook=_reject_duplicate,
                         parse_constant=_reject_nonfinite)
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("JSON input must be an array of objects")
        return rows
    reader = csv.DictReader(stream, delimiter=delimiter, strict=True)
    names = reader.fieldnames or []
    if len(names) != len(set(names)) or not all(names):
        raise ValueError("CSV headers must be nonempty and unique")
    if not {"indicator", "result", "unit"} <= set(names):
        raise ValueError("CSV headers must include indicator,result,unit")
    rows = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError("CSV field count differs from header")
    return rows


def write_rows(stream, rows, fmt):
    if fmt == "json":
        json.dump(rows, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    else:
        # Cells are JSON values, not unsanitized fields that spreadsheet apps
        # could interpret as formulas. Nested provenance is retained losslessly.
        fields = ["original", "normalized", "provenance", "warnings"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(row[k], ensure_ascii=False, allow_nan=False)
                             for k in fields})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Normalize water laboratory tabular data offline.")
    parser.add_argument("input", help="CSV/JSON file or - for stdin")
    parser.add_argument("-o", "--output", default="-", help="new file or - for stdout")
    parser.add_argument("--input-format", choices=("csv", "json"))
    parser.add_argument("--output-format", choices=("csv", "json"), default="json")
    parser.add_argument("--delimiter", choices=(",", ";", "\t"), default=",")
    parser.add_argument("--strict", action="store_true", help="write all rows, exit 2 if any warnings")
    args = parser.parse_args(argv)
    fmt = args.input_format
    if not fmt:
        fmt = Path(args.input).suffix.lower().lstrip(".")
    if fmt not in ("csv", "json"):
        parser.error("--input-format is required for stdin or unknown extension")
    try:
        if args.input == "-":
            raw = read_rows(sys.stdin, fmt, args.delimiter)
        else:
            with open(args.input, encoding="utf-8-sig", newline="") as stream:
                raw = read_rows(stream, fmt, args.delimiter)
        rows = [normalize_record(row, row=i) for i, row in enumerate(raw, 1)]
        if args.output == "-":
            write_rows(sys.stdout, rows, args.output_format)
        else:
            with open(args.output, "x", encoding="utf-8", newline="") as stream:
                write_rows(stream, rows, args.output_format)
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        print(f"waterlab-units: {exc}", file=sys.stderr)
        return 1
    return 2 if args.strict and any(r["warnings"] for r in rows) else 0
