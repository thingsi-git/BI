from pathlib import Path

path = Path("task.py")
code = path.read_text()

method = '''
    # ========================================================
    # MODULE 8: IBPF DENIED BY BUSINESS
    # ========================================================

    def generate_ibpf_denied_by_business_tasks(self):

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
              AND BTRIM(response_type) = 'Denied By Business'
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

            'IBPF_DENIED_BY_BUSINESS',
            'IBPF_DENIED_BY_BUSINESS',
            'IBPF Denied by Business',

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
            module_name="IBPF_DENIED_BY_BUSINESS"
        )

'''

method_name = "def generate_ibpf_denied_by_business_tasks(self):"
call = (
    "            total_inserted += "
    "self.generate_ibpf_denied_by_business_tasks()"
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

print("SUCCESS: IBPF Denied by Business module added")
