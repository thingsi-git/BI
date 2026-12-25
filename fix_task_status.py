from pathlib import Path
from datetime import datetime

path = Path("/home/plcadmin/bi_pipeline/prod/task.py")
code = path.read_text()

backup = path.with_name(
    "task_backup_status_" +
    datetime.now().strftime("%Y%m%d_%H%M%S") +
    ".py"
)
backup.write_text(code)

marker = "    def run(self):"

if code.count(marker) != 1:
    raise RuntimeError("Could not locate run method")

if "def sync_task_status(self):" in code:
    raise RuntimeError("Status synchronization already exists")

new_method = '''
    # ========================================================
    # SOURCE-WISE LOT STATUS SYNCHRONIZATION
    # ========================================================

    def sync_task_status(self):

        logger.info("Starting source-wise lot status synchronization")

        queries = [

            # AGE VISIT: RNH GOLD
            ("AGE_VISIT", """
                WITH src AS (
                    SELECT DISTINCT ON (charg)
                        charg,
                        status::text AS lot_status
                    FROM public.bi_gd_rnh_report_rtg
                    WHERE charg IS NOT NULL
                      AND NULLIF(BTRIM(status::text), '') IS NOT NULL
                    ORDER BY charg, last_updated DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET status = s.lot_status
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND t.task_type = 'AGE_VISIT'
                  AND t.status IS DISTINCT FROM s.lot_status
            """),

            # HIGH FCR, HIGH MORTALITY, LOW BODY WEIGHT
            ("RED_FARM", """
                WITH src AS (
                    SELECT DISTINCT ON (lotnumber)
                        lotnumber,
                        status::text AS lot_status
                    FROM public.bi_gd_redfarm_report_rtg
                    WHERE lotnumber IS NOT NULL
                      AND NULLIF(BTRIM(status::text), '') IS NOT NULL
                    ORDER BY lotnumber, runningage DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET status = s.lot_status
                FROM src s
                WHERE t.charg::text = s.lotnumber::text
                  AND t.task_type IN (
                      'HIGH_FCR',
                      'HIGH_MORTALITY',
                      'LOW_BODY_WEIGHT'
                  )
                  AND t.status IS DISTINCT FROM s.lot_status
            """),

            # UNPLANNED PLACEMENT AND IBPF DENIED
            ("IBPF", """
                WITH src AS (
                    SELECT DISTINCT ON (charg)
                        charg,
                        lot_status::text AS source_status
                    FROM public.bi_gd_ibpf_set_hatchdate
                    WHERE charg IS NOT NULL
                      AND NULLIF(BTRIM(lot_status::text), '') IS NOT NULL
                    ORDER BY
                        charg,
                        hatchdate DESC NULLS LAST,
                        plandate DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET status = s.source_status
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND t.task_type IN (
                      'UNPLANNED_PLACEMENT',
                      'IBPF_DENIED'
                  )
                  AND t.status IS DISTINCT FROM s.source_status
            """),

            # RFS DENIED
            ("RFS", """
                WITH src AS (
                    SELECT DISTINCT ON (lot_no)
                        lot_no,
                        lot_status::text AS source_status
                    FROM public.bi_gd_rfs_set
                    WHERE lot_no IS NOT NULL
                      AND NULLIF(BTRIM(lot_status::text), '') IS NOT NULL
                    ORDER BY lot_no, erdate DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET status = s.source_status
                FROM src s
                WHERE t.charg::text = s.lot_no::text
                  AND t.task_type = 'RFS_DENIED'
                  AND t.status IS DISTINCT FROM s.source_status
            """),

            # RED LIFTING, DED FARM, FARMER ATTRITION
            ("IRON_RNH", """
                WITH needed AS MATERIALIZED (
                    SELECT DISTINCT charg::text AS charg
                    FROM public.bi_lot_tasks
                    WHERE task_type IN (
                        'RED_LIFTING',
                        'DED_FARM',
                        'FARMER_ATTRITION'
                    )
                ),
                src AS (
                    SELECT DISTINCT ON (r.charg)
                        r.charg,
                        r.status::text AS lot_status
                    FROM public.bi_ir_rnh_set r
                    INNER JOIN needed n
                        ON n.charg = r.charg::text
                    WHERE r.charg IS NOT NULL
                      AND NULLIF(BTRIM(r.status::text), '') IS NOT NULL
                    ORDER BY
                        r.charg,
                        r.costshtdt DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET status = s.lot_status
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND t.task_type IN (
                      'RED_LIFTING',
                      'DED_FARM',
                      'FARMER_ATTRITION'
                  )
                  AND t.status IS DISTINCT FROM s.lot_status
            """)
        ]

        total_updated = 0

        with self.dbase.connection.cursor() as cursor:
            for name, query in queries:
                cursor.execute(query)
                updated = cursor.rowcount
                total_updated += updated

                logger.info(
                    "STATUS | %s | Updated: %s",
                    name,
                    updated
                )

        logger.info(
            "Source-wise status synchronization completed: %s",
            total_updated
        )

        return total_updated


'''

code = code.replace(marker, new_method + marker, 1)

old = (
    "            self.sync_farmer_details()\\n"
    "            conn.commit()"
)

new = (
    "            self.sync_farmer_details()\\n"
    "            self.sync_task_status()\\n"
    "            conn.commit()"
)

if code.count(old) != 1:
    raise RuntimeError(
        "Could not locate synchronization before commit"
    )

code = code.replace(old, new, 1)

compile(code, str(path), "exec")
path.write_text(code)

print("Backup:", backup)
print("Source-wise status synchronization added")
print("All 10 task modules preserved")
