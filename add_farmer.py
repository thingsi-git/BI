from pathlib import Path
import re

path = Path("task.py")
code = path.read_text()

method = '''
    # ========================================================
    # COMMON FARMER DETAILS SYNCHRONIZATION
    # ========================================================

    def sync_farmer_details(self):

        query = """
        WITH latest_farmer AS (
            SELECT DISTINCT ON (charg)
                charg,
                farmername
            FROM public.bi_gd_rnh_report_rtg
            WHERE charg IS NOT NULL
              AND NULLIF(BTRIM(farmername::text), '') IS NOT NULL
            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        )
        UPDATE public.bi_lot_tasks t
        SET farmername = r.farmername
        FROM latest_farmer r
        WHERE t.charg = r.charg
          AND t.farmername IS DISTINCT FROM r.farmername;
        """

        with self.dbase.connection.cursor() as cursor:
            cursor.execute(query)
            updated_rows = cursor.rowcount

        logger.info(
            "Farmer details synchronized: %s",
            updated_rows
        )

        return updated_rows

'''

if "def sync_farmer_details(self):" not in code:
    marker = "    def run(self):"

    if code.count(marker) != 1:
        raise RuntimeError("Could not locate unique run() method")

    code = code.replace(marker, method + marker, 1)

call = "            self.sync_farmer_details()\n"

if "self.sync_farmer_details()" not in code:
    pattern = r"(?m)^(            )conn\.commit\(\)$"

    code, count = re.subn(
        pattern,
        lambda m: call + m.group(0),
        code,
        count=1
    )

    if count != 1:
        raise RuntimeError("Could not locate conn.commit()")

compile(code, str(path), "exec")
path.write_text(code)

print("SUCCESS: task.py updated")
