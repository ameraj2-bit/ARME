import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from etl.monetdb_conn import commit_with_retry, get_connection, table_exists
from dw.flota_union import ensure_synthetic_table
from dw.synthetic_flota import _build_rows, _load_dimension_pools, _next_synth_id, _INSERT_SQL, BATCH_SIZE

conn = get_connection()
cur = conn.cursor()
ensure_synthetic_table(conn)
pools = _load_dimension_pools(cur)
start = _next_synth_id(cur)
n = 10_000
rows = _build_rows(n, start, pools)
t0 = time.time()
for i in range(0, n, BATCH_SIZE):
    cur.executemany(_INSERT_SQL, rows[i : i + BATCH_SIZE])
commit_with_retry(conn)
print("insert", n, round(time.time() - t0, 2), "s", "table exists", table_exists(conn, "fact_flota_sintetico"))
cur.execute(f"DELETE FROM fact_flota_sintetico WHERE id_fact >= {start}")
commit_with_retry(conn)
cur.close()
conn.close()
