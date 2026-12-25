# call_pgsql_procedures.py

import os
import logging
import psycopg2
from psycopg2 import sql
from typing import List
from dataclasses import dataclass

# Configure logging
# logging.basicConfig(
#     level=logging.INFO,
#     format='%(asctime)s - %(levelname)s - %(message)s'
# )


@dataclass
class DBConfig:
    host: str
    port: int
    dbname: str
    user: str
    password: str

    @staticmethod
    def from_env() -> "DBConfig":
        return DBConfig(
            host=os.getenv("PG_HOST", "127.0.0.1"),
            port=int(os.getenv("PG_PORT", 5432)),
            dbname=os.getenv("PG_DBNAME", "ibg_naruto"),
            user=os.getenv("PG_USER", "postgres"),
            password=os.getenv("PG_PASSWORD", "Nmnv@12021976"),
        )


class PostgresProcedureExecutor:
    def __init__(self, config: DBConfig):
        self.config = config
        self.conn = self._connect()

    def _connect(self):
        print("Connecting to Database....")
        try:
            return psycopg2.connect(
                host=self.config.host,
                port=self.config.port,
                dbname=self.config.dbname,
                user=self.config.user,
                password=self.config.password,
            )
            print("Connection established.")
        except Exception as e:
            # logging.error(f"Database connection failed: {e}")
            print(f"Database connection failed: {e}")
            raise

    # def fetch_stored_procedures(self) -> List[str]:

    #     print("🔍 Fetching ordered insert_sp_refresh_ procedures...")
    #     query = """
    #         SELECT p.proname
    #         FROM pg_proc p
    #         JOIN pg_namespace n ON p.pronamespace = n.oid
    #         WHERE n.nspname = 'public'
    #           AND p.prokind = 'p'
    #           AND p.proname LIKE 'insert_sp_refresh_%'
    #         ORDER BY
    #           array_position(
    #             ARRAY[
    #               'insert_sp_refresh_gd_balots_new',
    #               'insert_sp_refresh_gd_balots_new_update_bit_farm',
    #               'insert_sp_refresh_gd_ba_daily',
    #               'insert_sp_refresh_gd_zbi001rnh_x',
    #               'insert_sp_refresh_gd_red_farms_summary',
    #               'insert_sp_refresh_gd_miss_rec_age_visit_age',
    #               'insert_sp_refresh_gd_maps'
    #             ],
    #             p.proname
    #           );
    #     """
    #     try:
    #         with self.conn.cursor() as cur:
    #             cur.execute(query)
    #             result = cur.fetchall()
    #             return [row[0] for row in result]
    #     except Exception as e:
    #         # logging.error(f"Failed to fetch stored procedures: {e}")
    #         print(f"Failed to fetch stored procedures: {e}")
    #         return []

    def fetch_stored_procedures(self) -> List[str]:

        print("🔍 Fetching ordered insert_sp_refresh_ procedures...")
        result = [
            # "insert_sp_refresh_gd_balots_new",
            # "insert_sp_refresh_gd_balots_new_update_bit_farm",
            # "insert_sp_refresh_gd_ba_daily",
            # "insert_sp_refresh_gd_zbi001rnh_x",
            "public.bi_gd_sp_refresh_lifting_reprt_set",
            # 'insert_sp_refresh_gd_red_farms_summary',
            # "test_sp_refresh_gd_red_farms_summary",
            "insert_sp_refresh_gd_miss_rec_age_visit_age",
            "insert_sp_refresh_gd_miss_records_running",
            "sp_refresh_gd_lifting_data",
            "bi_gd_sp_refresh_lift_branch_daily_rate",
            "bi_gd_sp_refresh_lift_daily",
            "bi_gd_sp_refresh_lift_region_price_trend",
            "bi_gd_sp_refresh_lift_top_kpi",
            "bi_gd_sp_refresh_lift_trend_volprice_zone",
            "bi_gd_sp_refresh_lift_zone_price_trend",
            "bi_gd_sp_refresh_zone_lifting_summary",
            "bi_gd_sp_refresh_lift_lot_report",
            "bi_gd_sp_refresh_branch_lifting_summary",
            "bi_gd_sp_refresh_region_lifting_summary",
            "bi_gd_sp_refresh_pending_approval",
            "bi_gd_sp_refresh_red_lift_remarks",
            "bi_gd_sp_refresh_red_lift",
            "bi_gd_sp_refresh_rnh_master"
            # "sp_refresh_bnz_baplan",
            # "sp_refresh_gd_ibpf_farms",
            # "sp_refresh_gd_baplan",
            # "sp_refresh_gd_rfs",
            # "sp_refresh_bnz_planned_bavisits",
            # "sp_refresh_bnz_actual_bavisits"
        ]
        try:
            return [row for row in result]
        except Exception as e:
            # logging.error(f"Failed to fetch stored procedures: {e}")
            print(f"Failed to fetch stored procedures: {e}")
            return []

    def execute_procedure(self, proc_name: str):
        print(f" Calling {proc_name}() ...")
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    sql.SQL("CALL {}()").format(sql.Identifier(*proc_name.split(".")))
                )
                self.conn.commit()
                # logging.info(f"Executed: {proc_name}")
                print(f"Executed: {proc_name}")
        except Exception as e:
            # logging.error(f"Execution failed for {proc_name}: {e}")
            print(f"Execution failed for {proc_name}: {e}")
            try:
                self.conn.rollback()
            except Exception:
                pass

    def execute_refresh_mv(self):
        print("Executing mv refresh queries")
        # list of schema-qualified matviews
        matviews = [
            # "public.mv_region_lifting_summary",
            # "public.mv_zone_lifting_summary",
            # "public.mv_lifting_top_kpi",
            # "public.mv_lifting_zone_price_trend",
            # "public.mv_lifting_trend_volprice_zone",
            # "public.mv_lifting_daily",
            # "public.mv_lifting_region_price_trend",
            # "public.mv_lifting_lot_report",
            "public.mv_lot_analysis_report_top_kpi",
            # "public.mv_branch_lifting_summary",
            # "public.mv_lifting_branch_daily_rate",
            "public.mv_lifting_dsb_master",
            "public.mv_closed_red",
            # "public.mv_ibpf_farm_report",
            # "public.mv_rfs_farm_report",
            # "public.mv_planned_bavisits",
            # "public.mv_actual_bavisits",
            "public.mv_running_lot_report",
            "public.mv_open_str_report",
            # "public.mv_lifing_data_notification"
        ]

        try:
            with self.conn.cursor() as cur:
                for mv in matviews:
                    schema, view = mv.split(".", 1)
                    stmt = sql.SQL("REFRESH MATERIALIZED VIEW {}.{};").format(
                        sql.Identifier(schema),
                        sql.Identifier(view),
                    )
                    cur.execute(stmt)
                    print(f"Refreshed materialized view: {mv}")

            # commit all at once
            self.conn.commit()
            print("All materialized views refreshed successfully.")

        except Exception as e:
            print(f"Execution failed during mv refresh: {e}")
            try:
                self.conn.rollback()
                print("Rolled back mv refresh transaction.")
            except Exception:
                pass

    def close(self):
        if self.conn:
            print("Closing database connection...")
            self.conn.close()
            print("Connection closed.")

    def run_all(self):

        procedures = self.fetch_stored_procedures()
        # print(procedures)
        # exit()
        for proc in procedures:
            print(proc)
            self.execute_procedure(proc)
        self.execute_refresh_mv()
        self.close()


if __name__ == "__main__":
    print("=== Procedure Refresh Script ===")
    config = DBConfig.from_env()
    executor = PostgresProcedureExecutor(config)
    executor.run_all()
