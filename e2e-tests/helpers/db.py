"""Dual-mode SQL Server verification and safety-net cleanup helper.

Uses ``pyodbc`` (ODBC Driver 18 / 17 with ``lpc:`` Shared Memory fallback) as
primary driver and falls back to ``SQLCMD.EXE`` if no modern SQL Server ODBC
driver is available. Fails loudly with actionable diagnostics when unreachable.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable, Optional

from helpers.config import DEFAULT_SQL_DB, DEFAULT_SQL_SERVER, EXPECTED_DB_TABLES

_DRIVER_PRIORITY = (
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
    "SQL Server Native Client 11.0",
    "SQL Server",
)

_SQLCMD_CANDIDATES = (
    r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\SQLCMD.EXE",
    r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\180\Tools\Binn\SQLCMD.EXE",
    r"C:\Program Files\Microsoft SQL Server\160\Tools\Binn\SQLCMD.EXE",
    r"C:\Program Files\Microsoft SQL Server\150\Tools\Binn\SQLCMD.EXE",
)

_SAFE_TABLE_NAMES = set(EXPECTED_DB_TABLES)


class SqlDbClient:
    """Read-verification and prefixed-test cleanup client for Web_ChuongTrinh_VKIT."""

    def __init__(
        self,
        server: str = DEFAULT_SQL_SERVER,
        database: str = DEFAULT_SQL_DB,
    ) -> None:
        self.server = server
        self.database = database
        self._resolved_mode: Optional[str] = None
        self._resolved_server: Optional[str] = None
        self._resolved_driver: Optional[str] = None
        self._resolved_sqlcmd: Optional[str] = None

    def _server_candidates(self) -> list[str]:
        candidates = [self.server]
        if not self.server.lower().startswith("lpc:"):
            candidates.append(f"lpc:{self.server}")
        return candidates

    def _pick_odbc_driver(self) -> Optional[str]:
        try:
            import pyodbc  # noqa: PLC0415
        except ImportError:
            return None
        available = list(pyodbc.drivers())
        for preferred in _DRIVER_PRIORITY:
            if preferred in available:
                return preferred
        for drv in available:
            if "sql server" in drv.lower():
                return drv
        return None

    def _find_sqlcmd(self) -> Optional[str]:
        found = shutil.which("sqlcmd") or shutil.which("SQLCMD")
        if found:
            return found
        for cand in _SQLCMD_CANDIDATES:
            if Path(cand).is_file():
                return cand
        return None

    def _connect_pyodbc(self, server: str, driver: str):
        import pyodbc  # noqa: PLC0415

        if driver == "SQL Server":
            conn_str = (
                f"DRIVER={{{driver}}};SERVER={server};DATABASE={self.database};"
                "Trusted_Connection=yes;"
            )
        else:
            conn_str = (
                f"DRIVER={{{driver}}};SERVER={server};DATABASE={self.database};"
                "Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;"
            )
        return pyodbc.connect(conn_str, timeout=5)

    def _ensure_backend(self) -> None:
        if self._resolved_mode is not None:
            return

        errors: list[str] = []

        # 1. Try pyodbc across server candidates
        driver = self._pick_odbc_driver()
        if driver:
            for srv in self._server_candidates():
                try:
                    conn = self._connect_pyodbc(srv, driver)
                    cur = conn.cursor()
                    cur.execute("SELECT 1")
                    cur.fetchone()
                    conn.close()
                    self._resolved_mode = "pyodbc"
                    self._resolved_server = srv
                    self._resolved_driver = driver
                    return
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"pyodbc({driver} @ {srv}): {exc}")
        else:
            errors.append("pyodbc: no SQL Server ODBC driver detected")

        # 2. Try SQLCMD.EXE across server candidates
        sqlcmd_exe = self._find_sqlcmd()
        if sqlcmd_exe:
            for srv in self._server_candidates():
                try:
                    res = subprocess.run(
                        [
                            sqlcmd_exe,
                            "-S",
                            srv,
                            "-d",
                            self.database,
                            "-E",
                            "-C",
                            "-N",
                            "-b",
                            "-h",
                            "-1",
                            "-Q",
                            "SET NOCOUNT ON; SELECT 1;",
                        ],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=10,
                        check=False,
                    )
                    if res.returncode == 0 and "1" in res.stdout:
                        self._resolved_mode = "sqlcmd"
                        self._resolved_server = srv
                        self._resolved_sqlcmd = sqlcmd_exe
                        return
                    errors.append(
                        f"sqlcmd({srv}) rc={res.returncode}: {(res.stderr or res.stdout).strip()}"
                    )
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"sqlcmd({srv}): {exc}")
        else:
            errors.append("sqlcmd: SQLCMD.EXE not found")

        raise ConnectionError(
            f"Unable to connect to SQL Server '{self.server}' database '{self.database}'. "
            "Ensure SQL Server is running and accessible (if running inside a restricted sandbox, "
            "run outside the sandbox for Shared Memory IPC). Attempts:\n- "
            + "\n- ".join(errors)
        )

    @staticmethod
    def _coerce_param_literal(val: Any) -> str:
        if val is None:
            return "NULL"
        if isinstance(val, bool):
            return "1" if val else "0"
        if isinstance(val, (int, float)):
            return str(val)
        text = str(val)
        if "\x00" in text:
            raise ValueError("NUL byte not permitted in SQL parameter")
        return "N'" + text.replace("'", "''") + "'"

    def _run_sqlcmd_rows(self, sql: str, params: Iterable[Any] = ()) -> list[list[str]]:
        assert self._resolved_sqlcmd and self._resolved_server
        param_list = list(params)
        formatted_sql = sql
        if param_list:
            parts = formatted_sql.split("?")
            if len(parts) - 1 != len(param_list):
                raise ValueError("Parameter count mismatch in SQL query")
            rebuilt = [parts[0]]
            for idx, val in enumerate(param_list):
                rebuilt.append(self._coerce_param_literal(val))
                rebuilt.append(parts[idx + 1])
            formatted_sql = "".join(rebuilt)

        full_sql = f"SET NOCOUNT ON; {formatted_sql}"
        res = subprocess.run(
            [
                self._resolved_sqlcmd,
                "-S",
                self._resolved_server,
                "-d",
                self.database,
                "-E",
                "-C",
                "-N",
                "-b",
                "-h",
                "-1",
                "-W",
                "-s",
                "|",
                "-Q",
                full_sql,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(
                f"sqlcmd execution failed (rc={res.returncode}): {(res.stderr or res.stdout).strip()}"
            )
        rows: list[list[str]] = []
        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            rows.append([cell.strip() for cell in line.split("|")])
        return rows

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        """Execute a SELECT query and return rows as dictionaries."""
        self._ensure_backend()
        if self._resolved_mode == "pyodbc":
            assert self._resolved_server and self._resolved_driver
            conn = self._connect_pyodbc(self._resolved_server, self._resolved_driver)
            try:
                cur = conn.cursor()
                cur.execute(sql, params)
                cols = [col[0] for col in cur.description] if cur.description else []
                return [dict(zip(cols, row)) for row in cur.fetchall()]
            finally:
                conn.close()

        # sqlcmd fallback: extract column names when possible or return indexed dicts
        raw_rows = self._run_sqlcmd_rows(sql, params)
        col_names = self._infer_select_columns(sql)
        results: list[dict[str, Any]] = []
        for row in raw_rows:
            if col_names and len(col_names) == len(row):
                results.append(dict(zip(col_names, row)))
            else:
                results.append({f"col_{i}": val for i, val in enumerate(row)})
        return results

    @staticmethod
    def _infer_select_columns(sql: str) -> list[str]:
        match = re.search(r"SELECT\s+(.*?)\s+FROM\s+", sql, flags=re.IGNORECASE | re.DOTALL)
        if not match:
            return []
        select_clause = match.group(1).strip()
        select_clause = re.sub(
            r"^(?:(?:DISTINCT|ALL)\s+|TOP\s*(?:\(\s*\d+\s*\)|\d+)\s*(?:PERCENT\s+)?(?:WITH\s+TIES\s+)?)+",
            "",
            select_clause,
            flags=re.IGNORECASE,
        ).strip()
        if select_clause == "*":
            return []
        cols: list[str] = []
        for item in select_clause.split(","):
            part = item.strip()
            alias_match = re.search(r"\bAS\s+\[?([A-Za-z0-9_]+)\]?$", part, flags=re.IGNORECASE)
            if alias_match:
                cols.append(alias_match.group(1))
            else:
                ident = part.split(".")[-1].strip("[] ")
                cols.append(ident)
        return cols

    def scalar(self, sql: str, params: tuple[Any, ...] = ()) -> Any:
        rows = self.query(sql, params)
        if not rows:
            return None
        first = rows[0]
        return next(iter(first.values()))

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> int:
        self._ensure_backend()
        if self._resolved_mode == "pyodbc":
            assert self._resolved_server and self._resolved_driver
            conn = self._connect_pyodbc(self._resolved_server, self._resolved_driver)
            try:
                cur = conn.cursor()
                cur.execute(sql, params)
                rc = cur.rowcount
                conn.commit()
                return rc
            finally:
                conn.close()

        self._run_sqlcmd_rows(sql, params)
        return 0

    def verify_tables_exist(self) -> list[str]:
        rows = self.query(
            "SELECT TABLE_NAME AS TableName FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'"
        )
        return [str(r["TableName"]) for r in rows]

    def count_rows(self, table: str) -> int:
        if table not in _SAFE_TABLE_NAMES:
            raise ValueError(f"Unsupported table name: {table}")
        val = self.scalar(f"SELECT COUNT(*) AS Cnt FROM dbo.[{table}]")
        return int(val)

    def get_admin_users(self) -> list[dict[str, Any]]:
        return self.query(
            "SELECT Id, Username, PasswordHash, DisplayName, Role, IsActive FROM dbo.AdminUsers ORDER BY Id"
        )

    def get_slides(self, active_only: bool = False) -> list[dict[str, Any]]:
        where = "WHERE IsActive = 1 " if active_only else ""
        return self.query(
            f"SELECT Id, Title, Subtitle, ImagePath, DisplayOrder, IsActive "
            f"FROM dbo.HomeSlides {where}ORDER BY DisplayOrder ASC, Id ASC"
        )

    def get_slide_by_title(self, title: str) -> Optional[dict[str, Any]]:
        rows = self.query(
            "SELECT TOP 1 Id, Title, Subtitle, ImagePath, DisplayOrder, IsActive "
            "FROM dbo.HomeSlides WHERE Title = ? ORDER BY Id DESC",
            (title,),
        )
        return rows[0] if rows else None

    def get_buttons(self, active_only: bool = False) -> list[dict[str, Any]]:
        where = "WHERE b.IsActive = 1 " if active_only else ""
        return self.query(
            f"SELECT b.Id, b.Label, b.Subtitle, b.BadgeText, b.StyleVariant, b.DisplayOrder, b.IsActive, "
            f"p.Id AS PageId, p.Slug, p.Title AS PageTitle, p.IsActive AS PageIsActive "
            f"FROM dbo.HubButtons b LEFT JOIN dbo.DynamicPages p ON p.HubButtonId = b.Id "
            f"{where}ORDER BY b.DisplayOrder ASC, b.Id ASC"
        )

    def get_button_and_page_by_label(self, label: str) -> Optional[dict[str, Any]]:
        rows = self.query(
            "SELECT TOP 1 b.Id, b.Label, b.Subtitle, b.BadgeText, b.StyleVariant, b.DisplayOrder, b.IsActive, "
            "p.Id AS PageId, p.Slug, p.Title AS PageTitle, p.Description AS PageDescription, p.IsActive AS PageIsActive "
            "FROM dbo.HubButtons b LEFT JOIN dbo.DynamicPages p ON p.HubButtonId = b.Id "
            "WHERE b.Label = ? ORDER BY b.Id DESC",
            (label,),
        )
        return rows[0] if rows else None

    def get_button_and_page_by_id(self, button_id: int) -> Optional[dict[str, Any]]:
        rows = self.query(
            "SELECT b.Id, b.Label, b.Subtitle, b.BadgeText, b.StyleVariant, b.DisplayOrder, b.IsActive, "
            "p.Id AS PageId, p.Slug, p.Title AS PageTitle, p.IsActive AS PageIsActive "
            "FROM dbo.HubButtons b LEFT JOIN dbo.DynamicPages p ON p.HubButtonId = b.Id "
            "WHERE b.Id = ?",
            (button_id,),
        )
        return rows[0] if rows else None

    def get_page_by_slug(self, slug: str) -> Optional[dict[str, Any]]:
        rows = self.query(
            "SELECT Id, HubButtonId, Title, Slug, Description, IsActive "
            "FROM dbo.DynamicPages WHERE Slug = ?",
            (slug,),
        )
        return rows[0] if rows else None

    def get_blocks_for_page(self, page_id: int, active_only: bool = False) -> list[dict[str, Any]]:
        where = "AND IsActive = 1 " if active_only else ""
        return self.query(
            f"SELECT Id, DynamicPageId, BlockType, Title, Content, MediaUrl, LinkUrl, LinkLabel, DisplayOrder, IsActive "
            f"FROM dbo.PageBlocks WHERE DynamicPageId = ? {where}ORDER BY DisplayOrder ASC, Id ASC",
            (page_id,),
        )

    def cleanup_prefixed_entities(self, prefix: str) -> dict[str, int]:
        """Safety-net deletion of any test-created rows matching ``prefix%``."""
        if not prefix or not prefix.startswith("E2E_"):
            raise ValueError("Refusing cleanup without explicit E2E_ prefix")
        escaped_prefix = prefix.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
        like = f"{escaped_prefix}%"
        deleted: dict[str, int] = {}
        deleted["PageBlocks_by_title"] = self.execute(
            "DELETE FROM dbo.PageBlocks WHERE Title LIKE ? OR Content LIKE ?",
            (like, like),
        )
        deleted["PageBlocks_by_button"] = self.execute(
            "DELETE pb FROM dbo.PageBlocks pb "
            "INNER JOIN dbo.DynamicPages dp ON pb.DynamicPageId = dp.Id "
            "INNER JOIN dbo.HubButtons hb ON dp.HubButtonId = hb.Id "
            "WHERE hb.Label LIKE ? OR dp.Title LIKE ?",
            (like, like),
        )
        deleted["DynamicPages"] = self.execute(
            "DELETE dp FROM dbo.DynamicPages dp "
            "LEFT JOIN dbo.HubButtons hb ON dp.HubButtonId = hb.Id "
            "WHERE dp.Title LIKE ? OR hb.Label LIKE ?",
            (like, like),
        )
        deleted["HubButtons"] = self.execute(
            "DELETE FROM dbo.HubButtons WHERE Label LIKE ?",
            (like,),
        )
        deleted["HomeSlides"] = self.execute(
            "DELETE FROM dbo.HomeSlides WHERE Title LIKE ?",
            (like,),
        )
        return deleted


def is_truthy_db_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    return str(val).strip().lower() in ("1", "true", "yes")
