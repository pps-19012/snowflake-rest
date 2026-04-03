"""CLI entry point for snowflake-rest."""

import argparse
import csv
import io
import json
import sys
import time

from .client import SnowflakeClient
from .exceptions import SnowflakeRestError


def main():
    parser = argparse.ArgumentParser(
        prog="snowflake-rest",
        description="Query Snowflake from the command line via SQL API.",
    )
    subparsers = parser.add_subparsers(dest="command")

    # query subcommand
    query_parser = subparsers.add_parser("query", help="Execute a SQL query")
    query_parser.add_argument("sql", nargs="?", help="SQL query string")
    query_parser.add_argument(
        "-f", "--file", help="Read SQL from a file instead"
    )
    query_parser.add_argument(
        "--format",
        choices=["table", "csv", "json", "jsonl"],
        default="table",
        help="Output format (default: table)",
    )
    query_parser.add_argument(
        "--params", help="JSON array of query parameters (e.g. '[42, \"active\"]')"
    )
    query_parser.add_argument("--database", help="Override database")
    query_parser.add_argument("--schema", help="Override schema")
    query_parser.add_argument("--warehouse", help="Override warehouse")
    query_parser.add_argument("--role", help="Override role")

    args = parser.parse_args()

    if args.command != "query":
        parser.print_help()
        sys.exit(1)

    # Get SQL
    if args.file:
        with open(args.file, "r") as f:
            sql = f.read().strip()
    elif args.sql:
        sql = args.sql
    else:
        query_parser.print_help()
        sys.exit(1)

    # Parse params
    params = None
    if args.params:
        try:
            params = json.loads(args.params)
            if not isinstance(params, list):
                print("Error: --params must be a JSON array", file=sys.stderr)
                sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"Error: invalid JSON in --params: {e}", file=sys.stderr)
            sys.exit(1)

    # Create client from env vars
    try:
        client = SnowflakeClient.from_env()
    except SnowflakeRestError as e:
        print(f"Error: {e}", file=sys.stderr)
        print(
            "Set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, and "
            "SNOWFLAKE_PRIVATE_KEY_PATH environment variables.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Apply overrides
    if args.database:
        client.database = args.database
    if args.schema:
        client.schema = args.schema
    if args.warehouse:
        client.warehouse = args.warehouse
    if args.role:
        client.role = args.role

    # Execute
    try:
        t0 = time.time()
        rows = client.query(sql, params)
        duration = time.time() - t0
    except SnowflakeRestError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    # Output
    if not rows:
        print("0 rows returned", file=sys.stderr)
        return

    if args.format == "json":
        print(json.dumps(rows, indent=2, default=str))
    elif args.format == "jsonl":
        for row in rows:
            print(json.dumps(row, default=str))
    elif args.format == "csv":
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    else:
        # Table format
        _print_table(rows)

    print(f"\n{len(rows)} rows ({duration:.2f}s)", file=sys.stderr)


def _print_table(rows):
    """Print rows as an ASCII table."""
    if not rows:
        return

    columns = list(rows[0].keys())

    # Calculate column widths
    widths = {col: len(col) for col in columns}
    for row in rows:
        for col in columns:
            val = str(row.get(col, ""))
            widths[col] = max(widths[col], len(val))

    # Header
    header = " | ".join(col.ljust(widths[col]) for col in columns)
    separator = "-+-".join("-" * widths[col] for col in columns)

    print(f" {header} ")
    print(f"-{separator}-")

    # Rows
    for row in rows:
        line = " | ".join(
            str(row.get(col, "")).ljust(widths[col]) for col in columns
        )
        print(f" {line} ")


if __name__ == "__main__":
    main()
