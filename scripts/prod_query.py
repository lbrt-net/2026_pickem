"""Read-only query against the prod database (PROD_DATABASE_URL in .env). Added 2026-12-07 so prod reads don't need
a hand-built psql line each time. pickem.lbrt.net and lbrt.net share this database: this script can only read.

    python3 scripts/prod_query.py "SELECT id, ok FROM nba_sync_runs ORDER BY id DESC LIMIT 5"
    echo "SELECT 1" | python3 scripts/prod_query.py -

Read-only three ways: the session opens with default_transaction_read_only=on, the transaction is READ ONLY and always
rolled back, and the text must be one SELECT/WITH/EXPLAIN/SHOW/TABLE/VALUES statement with no write words, no
comments and no second statement. 60 s statement timeout. Prints rows pipe-separated with a header, like psql -A.
"""
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / "bin" / "python"
try:
    import psycopg2
except ImportError:                       # system python3 has no psycopg2; the repo venv does
    if VENV_PY.exists() and pathlib.Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        os.execv(str(VENV_PY), [str(VENV_PY), __file__, *sys.argv[1:]])
    raise

FIRST_WORDS = {"select", "with", "explain", "show", "table", "values"}
BLOCKED = re.compile(
    r"\b(insert|update|delete|merge|truncate|drop|alter|create|grant|revoke|copy|call|lock|set|reset|begin|commit|"
    r"rollback|savepoint|prepare|execute|listen|notify|discard|refresh|reindex|cluster|vacuum|set_config|"
    r"pg_terminate_backend|pg_cancel_backend|pg_reload_conf|pg_advisory\w*|dblink\w*|lo_\w+|pg_read\w*|pg_write\w*)\b",
    re.I)
MAX_ROWS = 2000


def _url() -> str:
    if os.environ.get("PROD_DATABASE_URL"):
        return os.environ["PROD_DATABASE_URL"]
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("PROD_DATABASE_URL="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("PROD_DATABASE_URL not found in env or .env")


def check(sql: str) -> str:
    """The statement to run, or SystemExit saying why it was refused."""
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        raise SystemExit("no SQL given")
    if "--" in sql or "/*" in sql:
        raise SystemExit("refused: no comments")
    bare = re.sub(r"'(?:[^']|'')*'", "''", sql)                 # string literals can say anything
    bare = re.sub(r'"(?:[^"]|"")*"', '""', bare)
    if ";" in bare:
        raise SystemExit("refused: one statement only")
    first = bare.split(None, 1)[0].lower()
    if first not in FIRST_WORDS:
        raise SystemExit(f"refused: must start with one of {', '.join(sorted(FIRST_WORDS))}")
    hit = BLOCKED.search(bare)
    if hit:
        raise SystemExit(f"refused: '{hit.group(0)}' is not allowed (read-only)")
    return sql


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sql = check(sys.stdin.read() if sys.argv[1] == "-" else sys.argv[1])
    conn = psycopg2.connect(_url(), connect_timeout=15,
                            options="-c default_transaction_read_only=on -c statement_timeout=60000")
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(sql)
            if cur.description is None:
                return
            print(" | ".join(d.name for d in cur.description))
            rows = cur.fetchmany(MAX_ROWS + 1)
            for r in rows[:MAX_ROWS]:
                print(" | ".join("" if v is None else str(v) for v in r))
            print(f"({min(len(rows), MAX_ROWS)} rows{', more not shown' if len(rows) > MAX_ROWS else ''})")
    finally:
        conn.rollback()
        conn.close()


if __name__ == "__main__":
    main()
