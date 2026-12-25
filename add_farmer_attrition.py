from pathlib import Path

path = Path("task.py")
code = path.read_text()

method = '''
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

            r.branch,
            COALESCE(r.branchtext, f.branchtext),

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

'''

method_name = "def generate_farmer_attrition_tasks(self):"

call = (
    "            total_inserted += "
    "self.generate_farmer_attrition_tasks()"
)

if method_name not in code:
    marker = "    def run(self):"

    if code.count(marker) != 1:
        raise RuntimeError("run() method not found uniquely")

    code = code.replace(marker, method + marker, 1)

if call not in code:
    marker = "            conn.commit()"

    if code.count(marker) != 1:
        raise RuntimeError("Commit location not found uniquely")

    code = code.replace(
        marker,
        call + "\n" + marker,
        1
    )

compile(code, str(path), "exec")
path.write_text(code)

print("SUCCESS: Farmer Attrition module added")
