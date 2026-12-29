import logging
import sys
from collections import Counter

from database import Database


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("LOT_TASK_PIPELINE")

TASK_TYPE_AGE_VISIT = "AGE_VISIT"
TASK_TYPE_HIGH_FCR = "HIGH_FCR"
TASK_TYPE_HIGH_MORTALITY = "HIGH_MORTALITY"
TASK_TYPE_LOW_BODY_WEIGHT = "LOW_BODY_WEIGHT"

AGE_VISIT_RULES = (
    ("A1", 7, 8),
    ("A2", 14, 15),
    ("A3", 21, 22),
    ("A4", 28, 29),
)

RNH_PERFORMANCE_RULES = (
    {
        "task_type": TASK_TYPE_HIGH_FCR,
        "task_code": "HIGH_FCR",
        "task_name": "High FCR",
        "condition": """
            fieldfcr IS NOT NULL
            AND acceptable_fcr IS NOT NULL
            AND fieldfcr > acceptable_fcr
        """,
    },
    {
        "task_type": TASK_TYPE_HIGH_MORTALITY,
        "task_code": "HIGH_MORTALITY",
        "task_name": "High Mortality",
        "condition": """
            mortperc IS NOT NULL
            AND acceptable_mortality IS NOT NULL
            AND mortperc > acceptable_mortality
        """,
    },
    {
        "task_type": TASK_TYPE_LOW_BODY_WEIGHT,
        "task_code": "LOW_BODY_WEIGHT",
        "task_name": "Low Body Weight",
        "condition": """
            actual_bodyweight IS NOT NULL
            AND acceptable_bodyweight IS NOT NULL
            AND actual_bodyweight < acceptable_bodyweight
        """,
    },
)


class LotTaskPipeline:

    def __init__(self):

        self.dbase = Database()
        self.dbase.connect()

        if self.dbase.connection is None or self.dbase.connection.closed:
            raise RuntimeError("PostgreSQL connection not established")


    def execute_task_query(
        self,
        query,
        params=None,
        module_name="TASK",
    ):

        logger.info("Starting task generation: %s", module_name)

        with self.dbase.connection.cursor() as cursor:

            cursor.execute(query, params)

            inserted_rows = cursor.fetchall()

        counts = Counter(str(row[0]) for row in inserted_rows)

        for task_code, count in sorted(counts.items()):

            logger.info("%s | %s | Inserted: %s", module_name, task_code, count)

        logger.info("%s | Total inserted: %s", module_name, len(inserted_rows))

        return len(inserted_rows)

    def generate_age_visit_tasks(self):

        logger.info(
            "Checking Age Visit windows: " "A1(7-8), A2(14-15), " "A3(21-22), A4(28-29)"
        )

        query = """
        WITH visit_rules AS
        (
            SELECT
                v.task_code,
                v.age_from,
                v.age_to

            FROM (
                VALUES
                    ('A1', 7, 8),
                    ('A2', 14, 15),
                    ('A3', 21, 22),
                    ('A4', 28, 29)
            ) AS v(
                task_code,
                age_from,
                age_to
            )
        ),

        source_lots AS
        (
            SELECT DISTINCT ON (charg)

                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm,
                currentage

            FROM public.bi_gd_rnh_report_rtg

            WHERE charg IS NOT NULL
              AND currentage IS NOT NULL

            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        ),

        eligible_tasks AS
        (
            SELECT
                s.charg,
                s.bizone,
                s.bizonetext,
                s.clusterregion,
                s.clusterregiontxt,
                s.branch,
                s.branchtext,
                s.linesupervisor,
                s.cm,

                'AGE_VISIT'::varchar AS task_type,

                v.task_code::varchar AS task_code,

                'Age Visit'::text AS task

            FROM source_lots s

            INNER JOIN visit_rules v
                ON s.currentage BETWEEN
                   v.age_from AND v.age_to
        )

        INSERT INTO public.bi_lot_tasks
        (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            e.charg,
            e.bizone,
            e.bizonetext,
            e.clusterregion,
            e.clusterregiontxt,
            e.branch,
            e.branchtext,
            e.linesupervisor,
            e.cm,
            e.task_type,
            e.task_code,
            e.task,

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM eligible_tasks e

        ON CONFLICT
        (
            charg,
            task_type,
            task_code
        )
        WHERE task_code IS NOT NULL

        DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(query=query, module_name="AGE_VISIT")



    # ========================================================
    # COMMON RNH PERFORMANCE TASK GENERATOR
    # HIGH FCR / HIGH MORTALITY / LOW BODY WEIGHT
    # ========================================================

    def generate_rnh_performance_task(
        self,
        task_type,
        task_code,
        task_name,
        condition,
    ):

        # High FCR only needs RNH.
        # High Mortality and Low Body Weight use the
        # set-based Day Entry logic from the Red Farm SP.

        needs_daily = task_type in (
            "HIGH_MORTALITY",
            "LOW_BODY_WEIGHT",
        )

        if needs_daily:

            daily_cte = """
            filtered_badaily AS MATERIALIZED (
                SELECT
                    d.lotnumber,
                    d.runningage::integer AS runningage,
                    d.bodyweight::numeric AS bodyweight,

                    ROW_NUMBER() OVER (
                        PARTITION BY d.lotnumber
                        ORDER BY d.runningage::integer DESC
                    ) AS rn

                FROM public.bi_ir_day_entry_set d

                WHERE d.bodyweight > 0
            ),

            latest_daily AS (
                SELECT
                    lotnumber,
                    runningage,
                    bodyweight
                FROM filtered_badaily
                WHERE rn = 1
            ),
            """

            daily_join = """
            INNER JOIN latest_daily d
                ON d.lotnumber::text = r.charg::text

            INNER JOIN public.bastandards s
                ON s.age = d.runningage
            """

            metric_columns = """
                CASE
                    WHEN d.runningage <= 34
                    THEN 5.0::numeric
                    ELSE (
                        s.cmort::numeric
                        + 0.10 * s.cmort::numeric
                    )
                END AS acceptable_mortality,

                d.bodyweight AS actual_bodyweight,

                ROUND(
                    (
                        s.cbwg::numeric
                        - 0.07 * s.cbwg::numeric
                    ) / 1000.0,
                    2
                ) AS acceptable_bodyweight
            """

        else:

            daily_cte = ""
            daily_join = ""

            metric_columns = """
                NULL::numeric AS acceptable_mortality,
                NULL::numeric AS actual_bodyweight,
                NULL::numeric AS acceptable_bodyweight
            """

        query = f"""
        WITH
        {daily_cte}

        rnh AS MATERIALIZED (
            SELECT DISTINCT ON (charg)

                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm,

                fieldfcr,
                chickmort,
                chicksconsumed,

                currentage,
                status,
                is_bit_farm,
                to_be_closed

            FROM public.bi_gd_rnh_report_rtg

            WHERE charg IS NOT NULL
              AND status IN ('R', 'G', 'T')
              AND is_bit_farm != 1
              AND currentage <= 66
              AND to_be_closed != 1

            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        ),

        source_lots AS (
            SELECT

                r.charg,
                r.bizone,
                r.bizonetext,
                r.clusterregion,
                r.clusterregiontxt,
                r.branch,
                r.branchtext,
                r.linesupervisor,
                r.cm,

                r.fieldfcr,

                1.65::numeric AS acceptable_fcr,

                (
                    r.chickmort::numeric * 100.0
                    / NULLIF(
                        r.chicksconsumed::numeric,
                        0
                    )
                ) AS mortperc,

                {metric_columns}

            FROM rnh r

            {daily_join}
        ),

        eligible_tasks AS (
            SELECT

                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm,

                %s::varchar AS task_type,
                %s::varchar AS task_code,
                %s::text AS task

            FROM source_lots

            WHERE {condition}
        )

        INSERT INTO public.bi_lot_tasks (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            e.charg,
            e.bizone,
            e.bizonetext,
            e.clusterregion,
            e.clusterregiontxt,
            e.branch,
            e.branchtext,
            e.linesupervisor,
            e.cm,
            e.task_type,
            e.task_code,
            e.task,

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM eligible_tasks e

        ON CONFLICT (
            charg,
            task_type,
            task_code
        )
        WHERE task_code IS NOT NULL

        DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(
            query=query,
            params=(
                task_type,
                task_code,
                task_name,
            ),
            module_name=task_type,
        )

    # ========================================================
    # MODULE 2: HIGH FCR
    # ========================================================

    def generate_high_fcr_tasks(self):

        rule = RNH_PERFORMANCE_RULES[0]

        return self.generate_rnh_performance_task(
            task_type=rule["task_type"],
            task_code=rule["task_code"],
            task_name=rule["task_name"],
            condition=rule["condition"],
        )

    # ========================================================
    # MODULE 3: HIGH MORTALITY
    # ========================================================

    def generate_high_mortality_tasks(self):

        rule = RNH_PERFORMANCE_RULES[1]

        return self.generate_rnh_performance_task(
            task_type=rule["task_type"],
            task_code=rule["task_code"],
            task_name=rule["task_name"],
            condition=rule["condition"],
        )

    # ========================================================
    # MODULE 4: LOW BODY WEIGHT
    # ========================================================

    def generate_low_bodyweight_tasks(self):

        rule = RNH_PERFORMANCE_RULES[2]

        return self.generate_rnh_performance_task(
            task_type=rule["task_type"],
            task_code=rule["task_code"],
            task_name=rule["task_name"],
            condition=rule["condition"],
        )


    def generate_red_lifting_tasks(self):

        query = """
        WITH rnh AS
        (
            SELECT DISTINCT ON (charg)
                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm
            FROM public.bi_gd_rnh_report_rtg
                WHERE charg IS NOT NULL
                AND is_bit_farm != 1
            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        ),

        red_lifting AS
        (
            SELECT DISTINCT ON (lotno)
                lotno,
                zonename,
                regionname,
                branchname,
                employee_bodywt,
                salebodywt,
                liftingdate
            FROM public.mv_closed_red
            WHERE lotno IS NOT NULL
              AND employee_bodywt IS NOT NULL
              AND employee_bodywt > 0
              AND salebodywt IS NOT NULL
              AND (
                  employee_bodywt - salebodywt
              ) > (employee_bodywt * 0.07)

            ORDER BY
                lotno,
                liftingdate DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks
        (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            s.lotno::varchar,

            r.bizone,
            COALESCE(r.bizonetext, s.zonename),

            r.clusterregion,
            COALESCE(
                r.clusterregiontxt,
                s.regionname
            ),

            r.branch,
            COALESCE(
                r.branchtext,
                s.branchname
            ),

            r.linesupervisor,
            r.cm,

            'RED_LIFTING',
            'RED_LIFTING',
            'Red Lifting',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

            FROM red_lifting s

            INNER JOIN rnh r
                ON r.charg::text = s.lotno::text

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(query=query, module_name="RED_LIFTING")

    def generate_unplanned_placement_tasks(self):

        query = """
        WITH rnh AS
        (
            SELECT DISTINCT ON (charg)
                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm

            FROM public.bi_gd_rnh_report_rtg

            WHERE charg IS NOT NULL

            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        ),

        manual_placements AS
        (
            SELECT DISTINCT ON (charg)

                charg,
                zone_name,
                cregion,
                region_name,
                branch_code,
                branch_name,
                hatchdate,
                plandate

            FROM public.bi_gd_ibpf_set_hatchdate

            WHERE entrytype = 'MANUAL'
              AND charg IS NOT NULL

            ORDER BY
                charg,
                hatchdate DESC NULLS LAST,
                plandate DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks
        (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            p.charg::varchar,

            r.bizone,
            COALESCE(
                r.bizonetext,
                p.zone_name
            ),

            COALESCE(
                p.cregion::varchar,
                r.clusterregion
            ),

            COALESCE(
                p.region_name,
                r.clusterregiontxt
            ),

            COALESCE(
                p.branch_code::varchar,
                r.branch
            ),

            COALESCE(
                p.branch_name,
                r.branchtext
            ),

            r.linesupervisor,
            r.cm,

            'UNPLANNED_PLACEMENT',
            'UNPLANNED_PLACEMENT',
            'Unplanned Placement',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM manual_placements p

        LEFT JOIN rnh r
            ON r.charg = p.charg

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(query=query, module_name="UNPLANNED_PLACEMENT")

    def generate_ded_farm_tasks(self):

        query = """
        WITH rnh AS
        (
            SELECT DISTINCT ON (charg)

                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm

            FROM public.bi_gd_rnh_report_rtg

            WHERE charg IS NOT NULL

            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        ),

        ded_farms AS
        (
            SELECT DISTINCT ON (lotnumber)

                lotnumber,
                cm,
                clusterregion,
                clusterregiontext,
                bizone,
                bizonetext,
                missing_records_count,
                last_updated

            FROM public.gd_miss_records_running

            WHERE lotnumber IS NOT NULL
              AND missing_records_count > 0

            ORDER BY
                lotnumber,
                last_updated DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks
        (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            d.lotnumber::varchar,

            COALESCE(d.bizone, r.bizone),

            COALESCE(
                d.bizonetext,
                r.bizonetext
            ),

            COALESCE(
                d.clusterregion,
                r.clusterregion
            ),

            COALESCE(
                d.clusterregiontext,
                r.clusterregiontxt
            ),

            r.branch,
            r.branchtext,

            r.linesupervisor,

            COALESCE(d.cm, r.cm),

            'DED_FARM',
            'DED_FARM',
            'DED Farm',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM ded_farms d

        LEFT JOIN rnh r
            ON r.charg = d.lotnumber

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(query=query, module_name="DED_FARM")

    # ========================================================
    # FUTURE MODULES
    # ========================================================

    # def generate_stock_tasks(self):
    #     pass

    # def generate_mortality_followup_tasks(self):
    #     pass



    # ========================================================
    # COMMON FARMER DETAILS SYNCHRONIZATION
    # ========================================================

    def sync_farmer_details(self):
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
                    farmername = COALESCE(t.farmername, s.farmername)
                FROM src s
                WHERE t.charg::text = s.charg::text
                  AND (
                      t.partner IS NULL OR
                      t.farmername IS NULL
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
    # ========================================================
    # MODULE 8: IBPF DENIED
    # ========================================================

    def generate_ibpf_denied_tasks(self):

        query = """
        WITH denied_lots AS (
            SELECT DISTINCT ON (charg)
                charg,
                cregion,
                branch_code,
                zone_name,
                region_name,
                branch_name,
                hatchdate,
                plandate
            FROM public.bi_gd_ibpf_set_hatchdate
            WHERE charg IS NOT NULL
              AND BTRIM(response_type) = 'Farm Rejected'
            ORDER BY
                charg,
                hatchdate DESC NULLS LAST,
                plandate DESC NULLS LAST
        ),

        rnh AS (
            SELECT DISTINCT ON (charg)
                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm
            FROM public.bi_gd_rnh_report_rtg
            WHERE charg IS NOT NULL
            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            d.charg::varchar,

            r.bizone,
            COALESCE(r.bizonetext, d.zone_name),

            COALESCE(r.clusterregion, d.cregion),
            COALESCE(r.clusterregiontxt, d.region_name),

            COALESCE(r.branch, d.branch_code),
            COALESCE(r.branchtext, d.branch_name),

            r.linesupervisor,
            r.cm,

            'IBPF_DENIED',
            'IBPF_DENIED',
            'IBPF Denied',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM denied_lots d

        LEFT JOIN rnh r
            ON r.charg = d.charg

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(
            query=query,
            module_name="IBPF_DENIED"
        )


    # ========================================================
    # MODULE 9: RFS DENIED
    # ========================================================

    def generate_rfs_denied_tasks(self):

        query = """
        WITH denied_lots AS (
            SELECT DISTINCT ON (lot_no)
                lot_no,
                zonecode,
                zone_name,
                cregion,
                region_name,
                branch_code,
                branch_name,
                erdate
            FROM public.bi_gd_rfs_set
            WHERE lot_no IS NOT NULL
              AND BTRIM(lot_no::text) <> ''
              AND UPPER(BTRIM(farmer_confirmation)) = 'NO'
            ORDER BY
                lot_no,
                erdate DESC NULLS LAST
        ),

        rnh AS (
            SELECT DISTINCT ON (charg)
                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm
            FROM public.bi_gd_rnh_report_rtg
            WHERE charg IS NOT NULL
            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            d.lot_no::varchar,

            COALESCE(d.zonecode, r.bizone),
            COALESCE(d.zone_name, r.bizonetext),

            COALESCE(d.cregion, r.clusterregion),
            COALESCE(d.region_name, r.clusterregiontxt),

            COALESCE(d.branch_code, r.branch),
            COALESCE(d.branch_name, r.branchtext),

            r.linesupervisor,
            r.cm,

            'RFS_DENIED',
            'RFS_DENIED',
            'RFS Denied',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM denied_lots d

        LEFT JOIN rnh r
            ON r.charg::text = d.lot_no::text

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(
            query=query,
            module_name="RFS_DENIED"
        )


    # ========================================================
    # MODULE 10: FARMER ATTRITION
    # ========================================================

    def generate_farmer_attrition_tasks(self):

        query = """
        WITH latest_farmer AS (
            SELECT DISTINCT ON (lgort)
                lgort,
                charg,
                lgorttext,
                cm,
                branchtext,
                regiontext,
                bizonetext,
                costshtdt
            FROM public.bi_ir_rnh_set
            WHERE lgort IS NOT NULL
              AND BTRIM(lgort::text) <> ''
              AND costshtdt IS NOT NULL
            ORDER BY
                lgort,
                costshtdt DESC,
                charg DESC NULLS LAST
        ),

        eligible_farmers AS (
            SELECT *
            FROM latest_farmer
            WHERE CURRENT_DATE - costshtdt::date >= 30
              AND charg IS NOT NULL
              AND BTRIM(charg::text) <> ''
        ),

        rnh AS (
            SELECT DISTINCT ON (charg)
                charg,
                bizone,
                bizonetext,
                clusterregion,
                clusterregiontxt,
                branch,
                branchtext,
                linesupervisor,
                cm
            FROM public.bi_gd_rnh_report_rtg
            WHERE charg IS NOT NULL
            ORDER BY
                charg,
                last_updated DESC NULLS LAST
        )

        INSERT INTO public.bi_lot_tasks (
            charg,
            bizone,
            bizonetext,
            clusterregion,
            clusterregiontxt,
            branch,
            branchtext,
            linesupervisor,
            cm,
            task_type,
            task_code,
            task,
            generated_date
        )

        SELECT
            f.charg::varchar,

            r.bizone,
            COALESCE(r.bizonetext, f.bizonetext),

            r.clusterregion,
            COALESCE(r.clusterregiontxt, f.regiontext),

            f.cm::varchar,
            f.branchtext,

            r.linesupervisor,
            r.cm,

            'FARMER_ATTRITION',
            'FARMER_ATTRITION',
            'Farmer Attrition',

            (
                CURRENT_TIMESTAMP
                AT TIME ZONE 'Asia/Kolkata'
            )::date

        FROM eligible_farmers f

        LEFT JOIN rnh r
            ON r.charg::text = f.charg::text

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(
            query=query,
            module_name="FARMER_ATTRITION"
        )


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
                (
                    "AGE_VISIT",
                    "HIGH_FCR",
                    "HIGH_MORTALITY",
                    "LOW_BODY_WEIGHT",
                )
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
                    "IBPF_DENIED"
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
                    "RFS_DENIED"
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


    def run(self):

        logger.info("========================================")
        logger.info("COMMON LOT TASK PIPELINE STARTED")
        logger.info("========================================")

        conn = self.dbase.connection
        total_inserted = 0

        try:

            total_inserted += self.generate_age_visit_tasks()
            total_inserted += self.generate_high_fcr_tasks()
            total_inserted += self.generate_high_mortality_tasks()
            total_inserted += self.generate_low_bodyweight_tasks()
            total_inserted += self.generate_red_lifting_tasks()
            total_inserted += self.generate_unplanned_placement_tasks()
            total_inserted += self.generate_ded_farm_tasks()
            total_inserted += self.generate_ibpf_denied_tasks()
            total_inserted += self.generate_rfs_denied_tasks()
            total_inserted += self.generate_farmer_attrition_tasks()
            self.sync_farmer_details()
            self.sync_task_status()
            conn.commit()
            logger.info("Transaction committed successfully")
            logger.info("Total tasks inserted: %s", total_inserted)
            logger.info("COMMON LOT TASK PIPELINE COMPLETED")
        except Exception:
            conn.rollback()
            logger.exception("Pipeline failed. All changes rolled back.")
            raise
        finally:
            self.dbase.close()


if __name__ == "__main__":

    pipeline = LotTaskPipeline()
    pipeline.run()
