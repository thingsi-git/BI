from pathlib import Path
from datetime import datetime
import re

path = Path("task.py")
code = path.read_text()

backup = path.with_name(
    "task.py.bak_status_" +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

if "def sync_task_status(self):" in code:
    raise RuntimeError("Status synchronization already exists")

new_method = '''
    # ========================================================
    # SOURCE-WISE STATUS SYNCHRONIZATION
    # ========================================================

    def sync_task_status(self):

        sources = [

            (
                "RNH Gold",
                "bi_gd_rnh_report_rtg",
                "charg",
                "status",
                "last_updated",
                ("AGE_VISIT",)
            ),

            (
                "Red Farm Gold",
                "bi_gd_redfarm_report_rtg",
                "lotnumber",
                "status",
                "runningage",
                (
                    "HIGH_FCR",
                    "HIGH_MORTALITY",
                    "LOW_BODY_WEIGHT"
                )
            ),

            (
                "IBPF Gold",
                "bi_gd_ibpf_set_hatchdate",
                "charg",
                "lot_status",
                "hatchdate",
                (
                    "UNPLANNED_PLACEMENT",
                    "IBPF_DENIED",
                    "IBPF_DENIED_BY_BUSINESS"
                )
            ),

            (
                "RFS Gold",
                "bi_gd_rfs_set",
                "lot_no",
                "lot_status",
                "erdate",
                (
                    "RFS_DENIED",
                    "RFS_DENIED_BY_BUSINESS"
                )
            ),

            (
                "RNH Iron",
                "bi_ir_rnh_set",
                "charg",
                "status",
                "costshtdt",
                (
                    "RED_LIFTING",
                    "DED_FARM",
                    "FARMER_ATTRITION"
                )
            )
        ]

        total_updated = 0

        with self.dbase.connection.cursor() as cursor:

            for (
                name,
                table,
                lot_column,
                status_column,
                order_column,
                task_types
            ) in sources:

                query = f"""
                    WITH needed AS MATERIALIZED (
                        SELECT DISTINCT
                            charg::text AS lot
                        FROM public.bi_lot_tasks
                        WHERE task_type = ANY(%s)
                          AND charg IS NOT NULL
                    ),

                    src AS (
                        SELECT DISTINCT ON (s.{lot_column}::text)

                            s.{lot_column}::text AS lot,

                            NULLIF(
                                BTRIM(s.{status_column}::text),
                                ''
                            ) AS lot_status

                        FROM public.{table} s

                        INNER JOIN needed n
                            ON n.lot = s.{lot_column}::text

                        WHERE NULLIF(
                            BTRIM(s.{status_column}::text),
                            ''
                        ) IS NOT NULL

                        ORDER BY
                            s.{lot_column}::text,
                            s.{order_column} DESC NULLS LAST
                    )

                    UPDATE public.bi_lot_tasks t

                    SET status = s.lot_status

                    FROM src s

                    WHERE t.charg::text = s.lot
                      AND t.task_type = ANY(%s)
                      AND t.status IS DISTINCT FROM s.lot_status
                """

                cursor.execute(
                    query,
                    (list(task_types), list(task_types))
                )

                updated = cursor.rowcount
                total_updated += updated

                logger.info(
                    "STATUS | %s | Updated: %s",
                    name,
                    updated
                )

        logger.info(
            "STATUS | Total updated: %s",
            total_updated
        )

        return total_updated


'''

# Locate the existing run method.
pattern = r"(?m)^    def run\(self\):"

if len(re.findall(pattern, code)) != 1:
    raise RuntimeError("Could not locate run method")

code = re.sub(
    pattern,
    lambda m: new_method + m.group(0),
    code,
    count=1
)

# Disable unrestricted RNH Gold status assignment.
start = code.index('("RNH Gold",')
end = code.index('("Red Farm",', start)

block = code[start:end]

block, removed = re.subn(
    r",\s*status\s*=\s*COALESCE\(t\.status,\s*s\.status\)",
    "",
    block,
    count=1
)

if removed != 1:
    raise RuntimeError("Could not remove broad RNH status update")

block = re.sub(
    r"\s+OR\s+t\.status IS NULL",
    "",
    block,
    count=1
)

code = code[:start] + block + code[end:]

# Add status synchronization after farmer synchronization.
pattern = r"(?m)^([ \t]+)self\.sync_farmer_details\(\)[ \t]*$"

if len(re.findall(pattern, code)) != 1:
    raise RuntimeError("Could not locate farmer synchronization call")

code = re.sub(
    pattern,
    lambda m: (
        m.group(0)
        + "\n"
        + m.group(1)
        + "self.sync_task_status()"
    ),
    code,
    count=1
)

# Validate before replacing production code.
compile(code, str(path), "exec")

backup.write_text(path.read_text())
path.write_text(code)

print("Backup created:", backup)
print("Source-wise status synchronization added")
print("Unrestricted RNH status update removed")
print("All task generation modules preserved")
print("Python syntax validation successful")
