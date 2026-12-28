"""Database backup utility for DoseMate.

Uses `mysqldump` when available, otherwise falls back to a pure-Python SQL dump
via SQLAlchemy so backups work even when MySQL client binaries are not on PATH.
"""

from datetime import datetime
from pathlib import Path
import shutil
import subprocess
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from sqlalchemy import text
from database import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER, engine


def _sql_literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    text_val = str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r")
    return f"'{text_val}'"


def _backup_with_python(output_path: Path) -> None:
    lines = [
        f"-- DoseMate SQL Backup ({datetime.now().isoformat()})",
        f"-- Database: {DB_NAME}",
        "SET FOREIGN_KEY_CHECKS=0;",
        "",
    ]
    with engine.connect() as conn:
        tables = [row[0] for row in conn.execute(text("SHOW TABLES")).fetchall()]
        for table in tables:
            create_sql = conn.execute(text(f"SHOW CREATE TABLE `{table}`")).fetchone()[1]
            lines.append(f"DROP TABLE IF EXISTS `{table}`;")
            lines.append(f"{create_sql};")

            result = conn.execute(text(f"SELECT * FROM `{table}`"))
            cols = list(result.keys())
            rows = result.fetchall()
            if rows:
                col_list = ", ".join(f"`{c}`" for c in cols)
                for row in rows:
                    vals = ", ".join(_sql_literal(v) for v in row)
                    lines.append(f"INSERT INTO `{table}` ({col_list}) VALUES ({vals});")
            lines.append("")

    lines.append("SET FOREIGN_KEY_CHECKS=1;")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def create_backup(output_dir: str | Path | None = None) -> Path:
    backup_dir = Path(output_dir) if output_dir else (BASE_DIR / "backups")
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = backup_dir / f"{DB_NAME}_{timestamp}.sql"

    mysqldump = shutil.which("mysqldump")
    if mysqldump:
        cmd = [
            mysqldump,
            f"--host={DB_HOST}",
            f"--port={DB_PORT}",
            f"--user={DB_USER}",
            "--single-transaction",
            "--routines",
            "--triggers",
            DB_NAME,
        ]
        env = None
        if DB_PASSWORD:
            import os
            env = os.environ.copy()
            env["MYSQL_PWD"] = DB_PASSWORD
        with open(output_path, "w", encoding="utf-8") as handle:
            subprocess.run(cmd, stdout=handle, check=True, env=env)
        print(f"Backup created with mysqldump: {output_path}")
    else:
        _backup_with_python(output_path)
        print(f"Backup created with Python SQLAlchemy fallback: {output_path}")

    return output_path


if __name__ == "__main__":
    create_backup()
