from pathlib import Path

path = Path("task.py")
code = path.read_text()

method = '''
    # ========================================================
    # MODULE 9: RFS DENIED BY BUSINESS
    # ========================================================

    def generate_rfs_denied_by_business_tasks(self):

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

            'RFS_DENIED_BY_BUSINESS',
            'RFS_DENIED_BY_BUSINESS',
            'RFS Denied by Business',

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
            module_name="RFS_DENIED_BY_BUSINESS"
        )

'''

method_name = "def generate_rfs_denied_by_business_tasks(self):"

call = (
    "            total_inserted += "
    "self.generate_rfs_denied_by_business_tasks()"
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

print("SUCCESS: RFS Denied by Business module added")
