from pathlib import Path
from datetime import datetime
import re

path = Path("task.py")
original = path.read_text()
code = original

# =============================================
# 1. RENAME IBPF AND RFS TASK CODES
# =============================================

code = code.replace(
    "IBPF_DENIED_BY_BUSINESS",
    "IBPF_DENIED"
)
code = code.replace(
    "RFS_DENIED_BY_BUSINESS",
    "RFS_DENIED"
)

code = code.replace(
    "IBPF Denied by Business",
    "IBPF Denied"
)
code = code.replace(
    "RFS Denied by Business",
    "RFS Denied"
)

# =============================================
# 2. REPLACE FARMER ATTRITION MODULE
# =============================================

new_method = '''
    # ========================================================
    # FARMER ATTRITION
    # ========================================================

    def generate_farmer_attrition_tasks(self):

        query = """
        WITH latest_farmer AS (
            SELECT DISTINCT ON (f.lgort)
                f.lgort,
                f.charg,
                f.cm,
                f.branchtext,
                f.regiontext,
                f.bizonetext,
                f.costshtdt,

                COALESCE(
                    NULLIF(to_jsonb(f)->>'zonecode', ''),
                    NULLIF(to_jsonb(f)->>'bizone', '')
                ) AS zone_code,

                NULLIF(
                    to_jsonb(f)->>'cregion',
                    ''
                ) AS region_code

            FROM public.bi_ir_rnh_set f

            WHERE f.lgort IS NOT NULL
              AND BTRIM(f.lgort::text) <> ''
              AND f.costshtdt IS NOT NULL

            ORDER BY
                f.lgort,
                f.costshtdt DESC,
                f.charg DESC NULLS LAST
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
        ),

        zone_map AS (
            SELECT
                UPPER(BTRIM(bizonetext)) AS zone_name,
                MAX(bizone) AS bizone

            FROM public.bi_lot_tasks

            WHERE bizone IS NOT NULL
              AND bizonetext IS NOT NULL
              AND task_type <> 'FARMER_ATTRITION'

            GROUP BY UPPER(BTRIM(bizonetext))

            HAVING COUNT(DISTINCT bizone) = 1
        ),

        region_map AS (
            SELECT
                UPPER(BTRIM(clusterregiontxt))
                    AS region_name,
                MAX(clusterregion) AS clusterregion

            FROM public.bi_lot_tasks

            WHERE clusterregion IS NOT NULL
              AND clusterregiontxt IS NOT NULL
              AND task_type <> 'FARMER_ATTRITION'

            GROUP BY
                UPPER(BTRIM(clusterregiontxt))

            HAVING COUNT(DISTINCT clusterregion) = 1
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

            COALESCE(
                f.zone_code,
                z.bizone,
                r.bizone
            ),

            COALESCE(
                f.bizonetext,
                r.bizonetext
            ),

            COALESCE(
                f.region_code,
                rm.clusterregion,
                r.clusterregion
            ),

            COALESCE(
                f.regiontext,
                r.clusterregiontxt
            ),

            f.cm::varchar,
            f.branchtext,

            r.linesupervisor,

            f.cm::varchar,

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

        LEFT JOIN zone_map z
            ON z.zone_name =
               UPPER(BTRIM(f.bizonetext))

        LEFT JOIN region_map rm
            ON rm.region_name =
               UPPER(BTRIM(f.regiontext))

        ON CONFLICT DO NOTHING

        RETURNING task_code;
        """

        return self.execute_task_query(
            query=query,
            module_name="FARMER_ATTRITION"
        )

'''

pattern = (
    r"(?ms)^    def generate_farmer_attrition_tasks"
    r"\(self\):.*?(?=^    def [A-Za-z_]\w*\(|\Z)"
)

code, count = re.subn(
    pattern,
    lambda match: new_method,
    code,
    count=1
)

if count != 1:
    raise RuntimeError(
        "Could not locate Farmer Attrition method."
    )

# Validate all required methods remain
required = [
    "generate_age_visit_tasks",
    "generate_high_fcr_tasks",
    "generate_high_mortality_tasks",
    "generate_low_bodyweight_tasks",
    "generate_red_lifting_tasks",
    "generate_unplanned_placement_tasks",
    "generate_ded_farm_tasks",
    "generate_ibpf_denied_by_business_tasks",
    "generate_rfs_denied_by_business_tasks",
    "generate_farmer_attrition_tasks",
]

for name in required:
    if f"def {name}(self):" not in code:
        raise RuntimeError(f"Missing method: {name}")

compile(code, str(path), "exec")

backup = path.with_name(
    "task.py.bak." +
    datetime.now().strftime("%Y%m%d_%H%M%S")
)

backup.write_text(original)
path.write_text(code)

print("SUCCESS: task.py updated")
print("Backup:", backup)
print("IBPF and RFS names/codes updated")
print("Farmer Attrition mapping updated")
