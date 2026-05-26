"""Conexión MonetDB desde variables de entorno."""
import os
import time

import pymonetdb
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return pymonetdb.connect(
        hostname=os.environ.get("MONETDB_HOST", "localhost"),
        port=int(os.environ.get("MONETDB_PORT", "50000")),
        database=os.environ.get("MONETDB_DATABASE", "voltservice_dw"),
        username=os.environ.get("MONETDB_USER", "monetdb"),
        password=os.environ.get("MONETDB_PASSWORD", "monetdb"),
    )


def _strip_sql_comments(sql: str) -> str:
    """Quita comentarios de línea (-- ...) para no saltar CREATE tras un bloque de comentarios."""
    lines = []
    for line in sql.splitlines():
        code = line.split("--", 1)[0].rstrip()
        if code:
            lines.append(code)
    return "\n".join(lines)


def _split_sql_statements(sql: str) -> list[str]:
    cleaned = _strip_sql_comments(sql)
    return [part.strip() for part in cleaned.split(";") if part.strip()]


def rollback_quiet(conn) -> None:
    try:
        conn.rollback()
    except Exception:
        pass


def commit_with_retry(conn, max_retries: int = 10, base_delay: float = 2.0) -> None:
    """Commit con reintento ante conflictos de concurrencia en MonetDB (40001)."""
    delay = base_delay
    last_exc = None
    for attempt in range(max_retries):
        try:
            conn.commit()
            return
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            if "concurrency" not in msg and "40001" not in msg:
                raise
            rollback_quiet(conn)
            if attempt == max_retries - 1:
                raise last_exc from exc
            time.sleep(delay)
            delay = min(delay * 1.5, 45.0)


def execute_sql_file(conn, path: str) -> None:
    """Ejecuta cada sentencia con commit individual (evita transacción abortada)."""
    with open(path, encoding="utf-8") as f:
        sql = f.read()

    cur = conn.cursor()
    for stmt in _split_sql_statements(sql):
        try:
            cur.execute(stmt)
            conn.commit()
        except Exception as exc:
            rollback_quiet(conn)
            msg = str(exc).lower()
            # IF NOT EXISTS / constraint ya existe: continuar
            if "already exists" in msg or "duplicate" in msg:
                continue
            raise RuntimeError(f"Error en DDL ({os.path.basename(path)}): {exc}\nSentencia: {stmt[:200]}...") from exc
    cur.close()


def table_exists(conn, table_name: str) -> bool:
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT 1 FROM {table_name} WHERE 1 = 0")
        return True
    except Exception:
        rollback_quiet(conn)
        return False
    finally:
        cur.close()
