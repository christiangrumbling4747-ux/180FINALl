
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.extensions import db

# Import models.
import app.models  # noqa: F401


def _stmt(sql: str) -> str:
    sql = sql.strip()
    if not sql.endswith(";"):
        sql += ";"
    return sql


def export_mysql_schema(*, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)

    dialect = mysql.dialect()

    lines: list[str] = []
    lines.append("-- MySQL schema for this project (generated)")
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    lines.append(f"-- Generated: {generated}")
    lines.append("-- Run this file inside MySQL Workbench.")
    lines.append("-- Optional:")
    lines.append("--   CREATE DATABASE IF NOT EXISTS multivendor;")
    lines.append("--   USE multivendor;")
    lines.append("")

    # Drop tables.
    lines.append(_stmt("SET FOREIGN_KEY_CHECKS = 0"))
    for table in reversed(db.metadata.sorted_tables):
        lines.append(_stmt(f"DROP TABLE IF EXISTS `{table.name}`"))
    lines.append(_stmt("SET FOREIGN_KEY_CHECKS = 1"))
    lines.append("")

    # Create schema.
    for table in db.metadata.sorted_tables:
        lines.append(str(CreateTable(table).compile(dialect=dialect)).rstrip() + ";")

        # Add indexes.
        for index in sorted(table.indexes, key=lambda i: i.name or ""):
            lines.append(str(CreateIndex(index).compile(dialect=dialect)).rstrip() + ";")

        lines.append("")

    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


if __name__ == "__main__":
    export_mysql_schema(out_path=Path("sql") / "mysql_schema.sql")
    print("Wrote sql/mysql_schema.sql")
