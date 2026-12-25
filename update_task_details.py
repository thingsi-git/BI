from pathlib import Path

path = Path("/home/plcadmin/bi_pipeline/prod/task.py")
code = path.read_text()

start_marker = "    def sync_farmer_details(self):"
end_marker = "    # MODULE 8: IBPF DENIED BY BUSINESS"

start = code.index(start_marker)
end = code.rfind("    # ========================================================", start, code.index(end_marker))

replacement = '''    def sync_farmer_details(self):
        """
        Synchronize source lot details into existing and new tasks.
        Does not change task response, remarks, reviews or history.
        """

        queries = [
            ("RNH Gold", """
                WITH src AS (
                    SELECT DISTINCT ON (charg)
                        charg, partner::text AS partner,
                        farmername, status
                    FROM public.bi_gd_rnh_report_rtg
                    WHERE charg IS NOT NULL
                    ORDER BY charg, last_updated DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = COALESCE(t.partner, s.partner),
                    farmername = COALESCE(t.farmername, s.farmername),
                    status = COALESCE(t.status, s.status)
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND (
                      t.partner IS NULL OR
                      t.farmername IS NULL OR
                      t.status IS NULL
                  )
            """),

            ("Red Farm", """
                WITH src AS (
                    SELECT DISTINCT ON (lotnumber)
                        lotnumber, partner::text AS partner,
                        farmername, status
                    FROM public.bi_gd_redfarm_report_rtg
                    WHERE lotnumber IS NOT NULL
                    ORDER BY lotnumber, runningage DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = COALESCE(s.partner, t.partner),
                    farmername = COALESCE(s.farmername, t.farmername),
                    status = COALESCE(s.status, t.status)
                FROM src s
                WHERE t.charg::text = s.lotnumber::text
                  AND t.task_type IN (
                      'HIGH_FCR', 'HIGH_MORTALITY', 'LOW_BODY_WEIGHT'
                  )
                  AND (t.partner, t.farmername, t.status)
                      IS DISTINCT FROM
                      (COALESCE(s.partner, t.partner),
                       COALESCE(s.farmername, t.farmername),
                       COALESCE(s.status, t.status))
            """),

            ("Closed Red", """
                WITH src AS (
                    SELECT DISTINCT ON (lotno)
                        lotno, partner::text AS partner
                    FROM public.mv_closed_red
                    WHERE lotno IS NOT NULL
                    ORDER BY lotno, liftingdate DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = s.partner
                FROM src s
                WHERE t.charg::text = s.lotno::text
                  AND t.task_type = 'RED_LIFTING'
                  AND s.partner IS NOT NULL
                  AND t.partner IS DISTINCT FROM s.partner
            """),

            ("DED Farm", """
                WITH src AS (
                    SELECT DISTINCT ON (lotnumber)
                        lotnumber, partner::text AS partner, farmername
                    FROM public.gd_miss_records_running
                    WHERE lotnumber IS NOT NULL
                    ORDER BY lotnumber, last_updated DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = COALESCE(s.partner, t.partner),
                    farmername = COALESCE(s.farmername, t.farmername)
                FROM src s
                WHERE t.charg::text = s.lotnumber::text
                  AND t.task_type = 'DED_FARM'
                  AND (t.partner, t.farmername)
                      IS DISTINCT FROM
                      (COALESCE(s.partner, t.partner),
                       COALESCE(s.farmername, t.farmername))
            """),

            ("IBPF", """
                WITH src AS (
                    SELECT DISTINCT ON (charg)
                        charg,
                        partner::text AS partner,
                        farm_name AS farmername,
                        mobilenumber::text AS mobile_no,
                        lot_status AS status
                    FROM public.bi_gd_ibpf_set_hatchdate
                    WHERE charg IS NOT NULL
                    ORDER BY charg, hatchdate DESC NULLS LAST,
                             plandate DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = COALESCE(s.partner, t.partner),
                    farmername = COALESCE(s.farmername, t.farmername),
                    mobile_no = COALESCE(s.mobile_no, t.mobile_no),
                    status = COALESCE(s.status, t.status)
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND t.task_type IN (
                      'UNPLANNED_PLACEMENT', 'IBPF_DENIED'
                  )
                  AND (t.partner, t.farmername, t.mobile_no, t.status)
                      IS DISTINCT FROM
                      (COALESCE(s.partner, t.partner),
                       COALESCE(s.farmername, t.farmername),
                       COALESCE(s.mobile_no, t.mobile_no),
                       COALESCE(s.status, t.status))
            """),

            ("RFS", """
                WITH src AS (
                    SELECT DISTINCT ON (lot_no)
                        lot_no,
                        farm_name AS farmername,
                        mobilenumber::text AS mobile_no,
                        lot_status AS status
                    FROM public.bi_gd_rfs_set
                    WHERE lot_no IS NOT NULL
                    ORDER BY lot_no, erdate DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET farmername = COALESCE(s.farmername, t.farmername),
                    mobile_no = COALESCE(s.mobile_no, t.mobile_no),
                    status = COALESCE(s.status, t.status)
                FROM src s
                WHERE t.charg::text = s.lot_no::text
                  AND t.task_type = 'RFS_DENIED'
                  AND (t.farmername, t.mobile_no, t.status)
                      IS DISTINCT FROM
                      (COALESCE(s.farmername, t.farmername),
                       COALESCE(s.mobile_no, t.mobile_no),
                       COALESCE(s.status, t.status))
            """),

            ("Iron RNH Historical", """
                WITH needed AS MATERIALIZED (
                    SELECT DISTINCT charg::text AS lotno
                    FROM public.bi_lot_tasks
                    WHERE task_type IN (
                        'RED_LIFTING', 'FARMER_ATTRITION'
                    )
                ),
                src AS (
                    SELECT DISTINCT ON (r.charg)
                        r.charg,
                        r.partner::text AS partner,
                        r.farmername,
                        r.status
                    FROM public.bi_ir_rnh_set r
                    JOIN needed n ON n.lotno = r.charg::text
                    ORDER BY r.charg, r.costshtdt DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET partner = COALESCE(t.partner, s.partner),
                    farmername = COALESCE(t.farmername, s.farmername),
                    status = COALESCE(t.status, s.status)
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND t.task_type IN (
                      'RED_LIFTING', 'FARMER_ATTRITION'
                  )
                  AND (
                      t.partner IS NULL OR
                      t.farmername IS NULL OR
                      t.status IS NULL
                  )
            """),

            ("Farmer Master", """
                WITH master AS (
                    SELECT DISTINCT ON (partner)
                        partner::text AS partner,
                        partnerdes AS farmername,
                        mobile::text AS mobile_no
                    FROM public.bi_ir_farmer_data
                    WHERE partner IS NOT NULL
                    ORDER BY partner, updatedon DESC NULLS LAST
                )
                UPDATE public.bi_lot_tasks t
                SET farmername = COALESCE(t.farmername, m.farmername),
                    mobile_no = COALESCE(t.mobile_no, m.mobile_no)
                FROM master m
                WHERE BTRIM(t.partner::text) = BTRIM(m.partner)
                  AND (
                      t.farmername IS NULL OR
                      t.mobile_no IS NULL
                  )
            """)
        ]

        total_updated = 0

        with self.dbase.connection.cursor() as cursor:
            for module_name, query in queries:
                cursor.execute(query)
                updated = cursor.rowcount
                total_updated += updated
                logger.info(
                    "%s | Details updated: %s",
                    module_name, updated
                )

            cursor.execute("""
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = 'bi_gd_rfs_set'
                      AND column_name = 'partner'
                )
            """)
            has_rfs_partner = cursor.fetchone()[0]

            if has_rfs_partner:
                cursor.execute("""
                    WITH src AS (
                        SELECT DISTINCT ON (lot_no)
                            lot_no, partner::text AS partner
                        FROM public.bi_gd_rfs_set
                        WHERE lot_no IS NOT NULL
                        ORDER BY lot_no, erdate DESC NULLS LAST
                    )
                    UPDATE public.bi_lot_tasks t
                    SET partner = s.partner
                    FROM src s
                    WHERE t.charg::text = s.lot_no::text
                      AND t.task_type = 'RFS_DENIED'
                      AND s.partner IS NOT NULL
                      AND t.partner IS DISTINCT FROM s.partner
                """)
                total_updated += cursor.rowcount

        logger.info(
            "Total farmer details synchronized: %s",
            total_updated
        )

        return total_updated


    # ========================================================
'''

code = code[:start] + replacement + code[end:]

# Move synchronization after all ten task-generation modules.
old_call = "            self.sync_farmer_details()\n"
if code.count(old_call) != 1:
    raise RuntimeError("Expected one farmer synchronization call")

code = code.replace(old_call, "", 1)

anchor = "            total_inserted += self.generate_farmer_attrition_tasks()\n"
if code.count(anchor) != 1:
    raise RuntimeError("Could not locate Farmer Attrition execution")

code = code.replace(
    anchor,
    anchor + "            self.sync_farmer_details()\n",
    1
)

compile(code, str(path), "exec")
path.write_text(code)

print("task.py updated successfully")
print("All 10 task-generation modules preserved")
print("Farmer synchronization moved after all modules")
