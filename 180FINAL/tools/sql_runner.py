import argparse
import sqlite3
import sys
from pathlib import Path


def cmd_tables(con: sqlite3.Connection) -> int:
    cur = con.cursor()
    cur.execute("select name from sqlite_master where type='table' order by name")
    for (name,) in cur.fetchall():
        print(name)
    return 0


def cmd_schema(con: sqlite3.Connection, table: str) -> int:
    cur = con.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    rows = cur.fetchall()
    if not rows:
        print(f"No such table: {table}")
        return 1

    for row in rows:
        print(f"{row[1]} {row[2]}")
    return 0


def cmd_query(con: sqlite3.Connection, sql: str) -> int:
    sql = (sql or "").strip()
    if not sql:
        print("Empty query")
        return 1

    cur = con.cursor()
    cur.execute(sql)

    if cur.description:
        headers = [d[0] for d in cur.description]
        print("\t".join(headers))
        for row in cur.fetchall():
            print("\t".join("" if v is None else str(v) for v in row))
    else:
        con.commit()
        print(f"OK ({cur.rowcount} rows affected)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run simple SQLite queries against instance/app.db (for PowerShell SQL practice)."
    )
    parser.add_argument("--db", default="instance/app.db", help="Path to SQLite db file")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("tables", help="List tables")

    p_schema = sub.add_parser("schema", help="Show columns for a table")
    p_schema.add_argument("table")

    p_query = sub.add_parser("query", help="Run a single SQL statement")
    p_query.add_argument("sql")

    args = parser.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        print(f"DB not found: {db_path}")
        return 1

    con = sqlite3.connect(str(db_path))
    try:
        if args.command == "tables":
            return cmd_tables(con)
        if args.command == "schema":
            return cmd_schema(con, args.table)
        if args.command == "query":
            return cmd_query(con, args.sql)
        print("Unknown command")
        return 1
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
