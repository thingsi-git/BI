# # bulk
# import requests
# from requests.auth import HTTPBasicAuth
# from datetime import datetime, timedelta

# from database import Database
# import config
# from mail import ErrorNotificationService

# email_notify = ErrorNotificationService()

# current_file_path = "centralserver/bi_pipeline/prod/bi_pipelines_ibpfplanset.py"
# url = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/IBPF_PlanSet/"

# username = "10017716@abisexport.com"
# password = "Reset@123"

# INITIAL_LOAD_DATE = "2026-01-01"

# IBPF_FIELDS_TO_EXTRACT = [
#     "Plandate", "Branch", "Lgort", "Hplant", "PlanStatus", "HatchDate", "Charg", "Partner", "Zregion", "IbpfPlanQty",
#     "ChicksCapacity", "Ibpf", "IbpfRejectKey", "IbpfRemark", "HetchQty", "NextScheduleOn", "Reject", "Erdat", "Erzet",
#     "Ernam", "Aedat", "Aezet", "Aenam", "RejectedOn", "RejectedAt", "RejectedBy", "EcShed", "B1Qty", "Feed1Date", "B2Qty",
#     "Feed2Date", "B3Qty", "Feed3Date", "B4Qty", "Feed4Date", "Grade", "FarmerAcceptance", "IbpfPlannedQty", "IbpfPriority",
#     "BoxSize", "BoxQty", "LineType", "FarmerErdat", "FarmerErzet", "Notification", "Result", "Remarks", "ZoneCode", "ZoneText",
#     "RegionText", "BranchText", "BICluster", "ZRegionCLuster", "EntryType",
# ]


# def extract_count(result):
#     """Normalise whatever Database.execute_query returns for SELECT COUNT(*)
#     (int, (n,), [(n,)], [[n]]) into a plain int."""
#     while isinstance(result, (list, tuple)):
#         if not result:
#             return 0
#         result = result[0]
#     if result is None:
#         return 0
#     return int(result)


# class Extraction:

#     def __init__(self):
#         print("Initializing SAP Broiler data")
#         self.dbase = Database()
#         self.dbase.connect()

#     @staticmethod
#     def parse_date(date_str):
#         if not date_str or str(date_str).strip() in ("", "00000000"):
#             return None
#         try:
#             return datetime.strptime(str(date_str), "%Y%m%d").date()
#         except ValueError:
#             print(f"[WARN] Invalid date received from SAP: {date_str}")
#             return None

#     @staticmethod
#     def parse_time(time_str):
#         if not time_str or str(time_str).strip() in ("", "000000"):
#             return None
#         try:
#             return datetime.strptime(str(time_str), "%H%M%S").time()
#         except ValueError:
#             print(f"[WARN] Invalid time received from SAP: {time_str}")
#             return None

#     @staticmethod
#     def safe_float(value):
#         if value is None:
#             return 0.0
#         value = str(value).strip()
#         if value == "":
#             return 0.0
#         return float(value)

#     # =========================================================
#     # BRONZE / GOLD REFRESH
#     # =========================================================

#     def refresh_bz_layer(self, proc):
#         try:
#             self.dbase.execute_stored_procedure(proc)
#         except Exception as e:
#             print(f"[ERROR] Bronze refresh failed for {proc}: {e}")
#             raise

#     def refresh_gd_layer(self, proc):
#         try:
#             self.dbase.execute_stored_procedure(proc)
#         except Exception as e:
#             print(f"[ERROR] Gold refresh failed for {proc}: {e}")
#             raise

#     # =========================================================
#     # PREPARE ONE SAP ROW (no DB insert here, only procedure args)
#     # =========================================================

#     def prepare_row_data(self, ro):
#         parsed_row = {field: ro.get(field) for field in IBPF_FIELDS_TO_EXTRACT}

       
#         bic_val = parsed_row.get("BICluster")
#         if bic_val is None or not str(bic_val).strip():
#             parsed_row["BICluster"] = parsed_row.get("Branch")

        
#         cr_val = parsed_row.get("ZRegionCLuster")
#         if cr_val is None or not str(cr_val).strip():
#             parsed_row["ZRegionCLuster"] = parsed_row.get("Zregion")

#         procedure_args = (
#             self.parse_date(parsed_row["Plandate"]),
#             parsed_row["Branch"],
#             parsed_row["Lgort"],
#             parsed_row["Hplant"],
#             parsed_row["PlanStatus"],
#             self.parse_date(parsed_row["HatchDate"]),
#             parsed_row["Charg"],
#             parsed_row["Partner"],
#             parsed_row["Zregion"],
#             self.safe_float(parsed_row["IbpfPlanQty"]),
#             self.safe_float(parsed_row["ChicksCapacity"]),
#             parsed_row["Ibpf"],
#             parsed_row["IbpfRejectKey"],
#             parsed_row["IbpfRemark"],
#             self.safe_float(parsed_row["HetchQty"]),
#             self.parse_date(parsed_row["NextScheduleOn"]),
#             parsed_row["Reject"],
#             self.parse_date(parsed_row["Erdat"]),
#             self.parse_time(parsed_row["Erzet"]),
#             parsed_row["Ernam"],
#             self.parse_date(parsed_row["Aedat"]),
#             self.parse_time(parsed_row["Aezet"]),
#             parsed_row["Aenam"],
#             self.parse_date(parsed_row["RejectedOn"]),
#             self.parse_time(parsed_row["RejectedAt"]),
#             parsed_row["RejectedBy"],
#             parsed_row["EcShed"],
#             self.safe_float(parsed_row["B1Qty"]),
#             self.parse_date(parsed_row["Feed1Date"]),
#             self.safe_float(parsed_row["B2Qty"]),
#             self.parse_date(parsed_row["Feed2Date"]),
#             self.safe_float(parsed_row["B3Qty"]),
#             self.parse_date(parsed_row["Feed3Date"]),
#             self.safe_float(parsed_row["B4Qty"]),
#             self.parse_date(parsed_row["Feed4Date"]),
#             parsed_row["Grade"],
#             parsed_row["FarmerAcceptance"],
#             self.safe_float(parsed_row["IbpfPlannedQty"]),
#             parsed_row["IbpfPriority"],
#             self.safe_float(parsed_row["BoxSize"]),
#             parsed_row["BoxQty"],
#             (str(parsed_row["LineType"]) if parsed_row["LineType"] else ""),
#             self.parse_date(parsed_row["FarmerErdat"]),
#             self.parse_time(parsed_row["FarmerErzet"]),
#             parsed_row["Notification"],
#             parsed_row.get("ZoneCode"),
#             parsed_row.get("ZoneText"),
#             parsed_row.get("RegionText"),
#             parsed_row.get("BranchText"),
#             parsed_row["Result"],
#             parsed_row["Remarks"],
#             parsed_row.get("BICluster"),
#             parsed_row.get("ZRegionCLuster"),
#             parsed_row.get("EntryType"),
#         )

#         return procedure_args

  

#     def bulk_insert_iron_layer(self, proc, params_list):
#         if not params_list:
#             print("[INFO] No records available for batch insert.")
#             return

#         param_count = len(params_list[0])
#         placeholders = ",".join(["%s"] * param_count)
#         query = f"CALL {proc}({placeholders})"

#         print(f"[INFO] Batch inserting {len(params_list)} records...")

#         result = self.dbase.execute_many(query, params_list)

#         if result is None:
#             raise Exception(f"Batch insert failed for procedure {proc}")

#         print(f"[INFO] Batch insert completed. Rows prepared: {len(params_list)}")



#     # def get_planned_placement(self, bdate, edate):
#     #     try:
#     #         current_date = bdate

#     #         while current_date <= edate:

#     #             date_str = current_date.strftime("%Y%m%d")         # SAP date
#     #             hatch_date_str = current_date.strftime("%Y-%m-%d")  # PostgreSQL date

#     #             print(f"\n[INFO] Processing IBPF date: {current_date}")

#     #             params = {
#     #                 "$filter": f"(Erdat ge '{date_str}' and Erdat le '{date_str}')",
#     #                 "$format": "json",
#     #             }

#     #             response = requests.get(
#     #                 url, params=params, auth=HTTPBasicAuth(username, password)
#     #             )

#     #             if response.status_code != 200:
#     #                 err = (
#     #                     f"SAP API failed for {current_date}: "
#     #                     f"{response.status_code} - {response.text}"
#     #                 )
#     #                 print(f"[ERROR] {err}")
#     #                 email_notify.send_email(
#     #                     filename=current_file_path,
#     #                     message="[ERROR] IBPF SAP fetch failed:\n" + str(err),
#     #                 )
#     #                 raise Exception(err)

#     #             data = response.json()
#     #             results = data.get("d", {}).get("results", [])

#     #             print(f"[INFO] SAP records fetched: {len(results)} for Erdat {date_str}")

#     #             batch_rows = [self.prepare_row_data(ro) for ro in results]

#     #             print(f"[INFO] Records prepared for batch insert: {len(batch_rows)}")

#     #             delete_query = """
#     #                 DELETE FROM public.bi_ir_ibpf_set
#     #                 WHERE hatchdate = %s;
#     #             """

#     #             deleted_count = self.dbase.execute_query(delete_query, (hatch_date_str,))

#     #             print(f"[INFO] Deleted {deleted_count} records for HatchDate {hatch_date_str}")

#     #             if batch_rows:
#     #                 self.bulk_insert_iron_layer("bi_ir_sp_full_refresh_ibpf_set", batch_rows)
#     #                 print(f"[INFO] Inserted {len(batch_rows)} records for SAP Erdat {date_str}")
#     #             else:
#     #                 print(f"[INFO] No SAP records to insert for Erdat {date_str}")

#     #             current_date += timedelta(days=1)

#     #         print("\n[INFO] All IBPF dates processed successfully.")
#     #         print("[INFO] Refreshing Gold Layer Procedure...")

#     #         self.refresh_gd_layer("bi_gd_sp_refresh_ibpf_set_hatchdate")

#     #         print("[INFO] Gold Layer procedure refresh completed.")
#     #         print("\n[INFO] IBPF ETL job completed successfully.")

#     #     except Exception as e:
#     #         print(f"[ERROR] IBPF ETL failed: {e}")
#     #         email_notify.send_email(
#     #             filename=current_file_path,
#     #             message="[ERROR] In get_planned_placement Method:\n" + str(e),
#     #         )
#     #         raise

#     #     finally:
#     #         self.dbase.close()

#     def get_planned_placement(self, bdate, edate):

#         successful_dates = []
#         failed_dates = []

#         PAGE_SIZE = 500

#         try:
#             current_date = bdate

#             while current_date <= edate:

#                 date_str = current_date.strftime("%Y%m%d")
#                 hatch_date_str = current_date.strftime("%Y-%m-%d")

#                 print("\n" + "=" * 70)
#                 print(f"[INFO] Processing IBPF date: {current_date}")
#                 print("=" * 70)

#                 all_results = []
#                 skip = 0
#                 date_failed = False
#                 failure_reason = ""

#                 # =========================================================
#                 # FETCH SAP DATA WITH PAGINATION
#                 # =========================================================

#                 while True:

#                     params = {
#                         "$filter": (
#                             f"(Erdat ge '{date_str}' "
#                             f"and Erdat le '{date_str}')"
#                         ),
#                         "$format": "json",
#                         "$top": PAGE_SIZE,
#                         "$skip": skip,
#                     }

#                     print(
#                         f"[INFO] SAP fetch | "
#                         f"Erdat={date_str} | "
#                         f"skip={skip} | "
#                         f"top={PAGE_SIZE}"
#                     )

#                     try:

#                         response = requests.get(
#                             url,
#                             params=params,
#                             auth=HTTPBasicAuth(username, password),
#                             timeout=(30, 180),
#                         )

#                     except requests.exceptions.RequestException as req_err:

#                         failure_reason = (
#                             f"SAP request exception for {current_date} "
#                             f"skip={skip}: {req_err}"
#                         )

#                         print(f"[ERROR] {failure_reason}")

#                         date_failed = True
#                         break

#                     # -----------------------------------------------------
#                     # HANDLE SAP API FAILURE
#                     # -----------------------------------------------------

#                     if response.status_code != 200:

#                         failure_reason = (
#                             f"SAP API failed for {current_date} "
#                             f"skip={skip}: "
#                             f"{response.status_code} - {response.text[:1000]}"
#                         )

#                         print(f"[ERROR] {failure_reason}")

#                         date_failed = True
#                         break

#                     # -----------------------------------------------------
#                     # PARSE SAP RESPONSE
#                     # -----------------------------------------------------

#                     try:

#                         data = response.json()

#                         results = data.get("d", {}).get("results", [])

#                         if not isinstance(results, list):
#                             raise ValueError(
#                                 "SAP response 'results' is not a list"
#                             )

#                     except Exception as json_err:

#                         failure_reason = (
#                             f"Invalid SAP response for {current_date} "
#                             f"skip={skip}: {json_err}"
#                         )

#                         print(f"[ERROR] {failure_reason}")

#                         date_failed = True
#                         break

#                     fetched_count = len(results)

#                     print(
#                         f"[INFO] SAP page fetched: "
#                         f"{fetched_count} records"
#                     )

#                     if fetched_count == 0:
#                         break

#                     all_results.extend(results)

#                     if fetched_count < PAGE_SIZE:
#                         break

#                     skip += PAGE_SIZE

#                 # =========================================================
#                 # SKIP FAILED DATE
#                 # =========================================================

#                 if date_failed:

#                     print(
#                         f"[WARN] Skipping date {current_date} "
#                         f"due to SAP failure."
#                     )

#                     print(
#                         f"[WARN] Existing PostgreSQL records "
#                         f"will remain unchanged."
#                     )

#                     failed_dates.append(
#                         {
#                             "date": str(current_date),
#                             "reason": failure_reason,
#                         }
#                     )

#                     try:
#                         email_notify.send_email(
#                             filename=current_file_path,
#                             message=(
#                                 f"[WARNING] IBPF SAP date skipped\n"
#                                 f"Date: {current_date}\n"
#                                 f"Reason: {failure_reason}\n"
#                                 f"Existing database records preserved."
#                             ),
#                         )
#                     except Exception as mail_err:
#                         print(f"[WARN] Email notification failed: {mail_err}")

#                     current_date += timedelta(days=1)
#                     continue

#                 print(
#                     f"[INFO] Total SAP records fetched: "
#                     f"{len(all_results)} for Erdat {date_str}"
#                 )

#                 # =========================================================
#                 # PREPARE AND INSERT DATE DATA
#                 # =========================================================

#                 try:

#                     batch_rows = [
#                         self.prepare_row_data(ro)
#                         for ro in all_results
#                     ]

#                     print(
#                         f"[INFO] Records prepared for batch insert: "
#                         f"{len(batch_rows)}"
#                     )

#                     # # -----------------------------------------------------
#                     # # DELETE EXISTING DATE DATA
#                     # # -----------------------------------------------------

#                     # delete_query = """
#                     #     DELETE FROM public.bi_ir_ibpf_set
#                     #     WHERE hatchdate = %s;
#                     # """

#                     # deleted_count = self.dbase.execute_query(
#                     #     delete_query,
#                     #     (hatch_date_str,)
#                     # )

#                     # print(
#                     #     f"[INFO] Deleted {deleted_count} records "
#                     #     f"for HatchDate {hatch_date_str}"
#                     # )

#                     # -----------------------------------------------------
#                     # BULK INSERT
#                     # -----------------------------------------------------

#                     if batch_rows:

#                         self.bulk_insert_iron_layer(
#                             "bi_ir_sp_full_refresh_ibpf_set",
#                             batch_rows
#                         )

#                         print(
#                             f"[INFO] Inserted {len(batch_rows)} records "
#                             f"for SAP Erdat {date_str}"
#                         )

#                     else:

#                         print(
#                             f"[INFO] No SAP records to insert "
#                             f"for Erdat {date_str}"
#                         )

#                     successful_dates.append(str(current_date))

#                     print(
#                         f"[SUCCESS] IBPF date {current_date} "
#                         f"processed successfully."
#                     )

#                 except Exception as db_err:

#                     failure_reason = (
#                         f"IBPF processing failed for "
#                         f"{current_date}: {db_err}"
#                     )

#                     print(f"[ERROR] {failure_reason}")

#                     failed_dates.append(
#                         {
#                             "date": str(current_date),
#                             "reason": failure_reason,
#                         }
#                     )

#                     try:
#                         email_notify.send_email(
#                             filename=current_file_path,
#                             message=(
#                                 f"[ERROR] IBPF date processing failed\n"
#                                 f"Date: {current_date}\n"
#                                 f"Reason: {failure_reason}"
#                             ),
#                         )
#                     except Exception as mail_err:
#                         print(f"[WARN] Email notification failed: {mail_err}")

#                 # =========================================================
#                 # MOVE TO NEXT DATE
#                 # =========================================================

#                 current_date += timedelta(days=1)

#             # =============================================================
#             # FINAL PROCESSING SUMMARY
#             # =============================================================

#             print("\n" + "=" * 70)
#             print("[INFO] IBPF SAP EXTRACTION SUMMARY")
#             print("=" * 70)

#             print(f"[INFO] Total successful dates: {len(successful_dates)}")
#             print(f"[INFO] Total failed dates: {len(failed_dates)}")

#             if successful_dates:

#                 print("\n[SUCCESS] Successfully processed dates:")

#                 for processed_date in successful_dates:
#                     print(f"  - {processed_date}")

#             if failed_dates:

#                 print("\n[WARNING] Failed / skipped dates:")

#                 for failed in failed_dates:
#                     print(
#                         f"  - {failed['date']} | "
#                         f"{failed['reason']}"
#                     )

#             # =============================================================
#             # REFRESH GOLD LAYER
#             # =============================================================

#             if successful_dates:

#                 print("\n[INFO] Refreshing Gold Layer Procedure...")

#                 try:

#                     self.refresh_gd_layer(
#                         "bi_gd_sp_refresh_ibpf_set_hatchdate"
#                     )

#                     print(
#                         "[SUCCESS] Gold Layer procedure "
#                         "refresh completed."
#                     )

#                 except Exception as gold_err:

#                     print(
#                         f"[ERROR] Gold Layer refresh failed: "
#                         f"{gold_err}"
#                     )

#                     try:
#                         email_notify.send_email(
#                             filename=current_file_path,
#                             message=(
#                                 "[ERROR] IBPF Gold Layer refresh failed:\n"
#                                 + str(gold_err)
#                             ),
#                         )
#                     except Exception as mail_err:
#                         print(f"[WARN] Email notification failed: {mail_err}")

#                     raise

#             else:

#                 print(
#                     "[WARN] No successful dates. "
#                     "Gold Layer refresh skipped."
#                 )

#             print("\n" + "=" * 70)
#             print("[INFO] IBPF ETL JOB COMPLETED")
#             print("=" * 70)

#             print(f"[INFO] Successful dates: {len(successful_dates)}")
#             print(f"[INFO] Failed dates: {len(failed_dates)}")

#             if failed_dates:
#                 print(
#                     "[WARNING] ETL completed with skipped dates. "
#                     "Review the failures above."
#                 )
#             else:
#                 print(
#                     "[SUCCESS] All IBPF dates processed successfully."
#                 )

#         finally:

#             self.dbase.close()


# if __name__ == "__main__":

#     today = datetime.today().date()
#     current_week_start = today - timedelta(days=today.weekday())

#     db = Database()
#     db.connect()

#     try:
#         row_count = extract_count(
#             db.execute_query("SELECT COUNT(*) FROM public.bi_ir_ibpf_set;")
#         )
#         print(f"[INFO] Existing rows in bi_ir_ibpf_set: {row_count}")

#         if row_count == 0:
            
#             start_date = datetime.strptime(INITIAL_LOAD_DATE, "%Y-%m-%d").date()
#         else:
           
#             start_date = current_week_start - timedelta(weeks=1)
#     finally:
#         db.close()

   
#     end_date = current_week_start + timedelta(weeks=3) - timedelta(days=1)

#     print(f"[INFO] IBPF ETL range: {start_date} to {end_date}")

#     sap = Extraction()
#     sap.get_planned_placement(start_date, end_date)





# bulk
import requests
from requests.auth import HTTPBasicAuth
from datetime import datetime, timedelta

from database import Database
import config
from mail import ErrorNotificationService

email_notify = ErrorNotificationService()

current_file_path = "centralserver/bi_pipeline/prod/bi_pipelines_ibpfplanset.py"
url = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/IBPF_PlanSet/"

username = "10017716@abisexport.com"
password = "Reset@123"

INITIAL_LOAD_DATE = "2026-01-01"

IBPF_FIELDS_TO_EXTRACT = [
    "Plandate", "Branch", "Lgort", "Hplant", "PlanStatus", "HatchDate", "Charg", "Partner", "Zregion", "IbpfPlanQty",
    "ChicksCapacity", "Ibpf", "IbpfRejectKey", "IbpfRemark", "HetchQty", "NextScheduleOn", "Reject", "Erdat", "Erzet",
    "Ernam", "Aedat", "Aezet", "Aenam", "RejectedOn", "RejectedAt", "RejectedBy", "EcShed", "B1Qty", "Feed1Date", "B2Qty",
    "Feed2Date", "B3Qty", "Feed3Date", "B4Qty", "Feed4Date", "Grade", "FarmerAcceptance", "IbpfPlannedQty", "IbpfPriority",
    "BoxSize", "BoxQty", "LineType", "FarmerErdat", "FarmerErzet", "Notification", "Result", "Remarks", "ZoneCode", "ZoneText",
    "RegionText", "BranchText", "BICluster", "ZRegionCLuster", "EntryType",
]


def extract_count(result):
    """Normalise whatever Database.execute_query returns for SELECT COUNT(*)
    (int, (n,), [(n,)], [[n]]) into a plain int."""
    while isinstance(result, (list, tuple)):
        if not result:
            return 0
        result = result[0]
    if result is None:
        return 0
    return int(result)


class Extraction:

    def __init__(self):
        print("Initializing SAP Broiler data")
        self.dbase = Database()
        self.dbase.connect()

    @staticmethod
    def parse_date(date_str):
        if not date_str or str(date_str).strip() in ("", "00000000"):
            return None
        try:
            return datetime.strptime(str(date_str), "%Y%m%d").date()
        except ValueError:
            print(f"[WARN] Invalid date received from SAP: {date_str}")
            return None

    @staticmethod
    def parse_time(time_str):
        if not time_str or str(time_str).strip() in ("", "000000"):
            return None
        try:
            return datetime.strptime(str(time_str), "%H%M%S").time()
        except ValueError:
            print(f"[WARN] Invalid time received from SAP: {time_str}")
            return None

    @staticmethod
    def safe_float(value):
        if value is None:
            return 0.0
        value = str(value).strip()
        if value == "":
            return 0.0
        return float(value)

    # =========================================================
    # BRONZE / GOLD REFRESH
    # =========================================================

    def refresh_bz_layer(self, proc):
        try:
            self.dbase.execute_stored_procedure(proc)
        except Exception as e:
            print(f"[ERROR] Bronze refresh failed for {proc}: {e}")
            raise

    def refresh_gd_layer(self, proc):
        try:
            self.dbase.execute_stored_procedure(proc)
        except Exception as e:
            print(f"[ERROR] Gold refresh failed for {proc}: {e}")
            raise

    # =========================================================
    # PREPARE ONE SAP ROW (no DB insert here, only procedure args)
    # =========================================================

    def prepare_row_data(self, ro):
        parsed_row = {field: ro.get(field) for field in IBPF_FIELDS_TO_EXTRACT}

       
        bic_val = parsed_row.get("BICluster")
        if bic_val is None or not str(bic_val).strip():
            parsed_row["BICluster"] = parsed_row.get("Branch")

        
        cr_val = parsed_row.get("ZRegionCLuster")
        if cr_val is None or not str(cr_val).strip():
            parsed_row["ZRegionCLuster"] = parsed_row.get("Zregion")

        procedure_args = (
            self.parse_date(parsed_row["Plandate"]),
            parsed_row["Branch"],
            parsed_row["Lgort"],
            parsed_row["Hplant"],
            parsed_row["PlanStatus"],
            self.parse_date(parsed_row["HatchDate"]),
            parsed_row["Charg"],
            parsed_row["Partner"],
            parsed_row["Zregion"],
            self.safe_float(parsed_row["IbpfPlanQty"]),
            self.safe_float(parsed_row["ChicksCapacity"]),
            parsed_row["Ibpf"],
            parsed_row["IbpfRejectKey"],
            parsed_row["IbpfRemark"],
            self.safe_float(parsed_row["HetchQty"]),
            self.parse_date(parsed_row["NextScheduleOn"]),
            parsed_row["Reject"],
            self.parse_date(parsed_row["Erdat"]),
            self.parse_time(parsed_row["Erzet"]),
            parsed_row["Ernam"],
            self.parse_date(parsed_row["Aedat"]),
            self.parse_time(parsed_row["Aezet"]),
            parsed_row["Aenam"],
            self.parse_date(parsed_row["RejectedOn"]),
            self.parse_time(parsed_row["RejectedAt"]),
            parsed_row["RejectedBy"],
            parsed_row["EcShed"],
            self.safe_float(parsed_row["B1Qty"]),
            self.parse_date(parsed_row["Feed1Date"]),
            self.safe_float(parsed_row["B2Qty"]),
            self.parse_date(parsed_row["Feed2Date"]),
            self.safe_float(parsed_row["B3Qty"]),
            self.parse_date(parsed_row["Feed3Date"]),
            self.safe_float(parsed_row["B4Qty"]),
            self.parse_date(parsed_row["Feed4Date"]),
            parsed_row["Grade"],
            parsed_row["FarmerAcceptance"],
            self.safe_float(parsed_row["IbpfPlannedQty"]),
            parsed_row["IbpfPriority"],
            self.safe_float(parsed_row["BoxSize"]),
            parsed_row["BoxQty"],
            (str(parsed_row["LineType"]) if parsed_row["LineType"] else ""),
            self.parse_date(parsed_row["FarmerErdat"]),
            self.parse_time(parsed_row["FarmerErzet"]),
            parsed_row["Notification"],
            parsed_row.get("ZoneCode"),
            parsed_row.get("ZoneText"),
            parsed_row.get("RegionText"),
            parsed_row.get("BranchText"),
            parsed_row["Result"],
            parsed_row["Remarks"],
            parsed_row.get("BICluster"),
            parsed_row.get("ZRegionCLuster"),
            parsed_row.get("EntryType"),
        )

        return procedure_args

  

    def bulk_insert_iron_layer(self, proc, params_list):
        if not params_list:
            print("[INFO] No records available for batch insert.")
            return

        param_count = len(params_list[0])
        placeholders = ",".join(["%s"] * param_count)
        query = f"CALL {proc}({placeholders})"

        print(f"[INFO] Batch inserting {len(params_list)} records...")

        result = self.dbase.execute_many(query, params_list)

        if result is None:
            raise Exception(f"Batch insert failed for procedure {proc}")

        print(f"[INFO] Batch insert completed. Rows prepared: {len(params_list)}")



    # def get_planned_placement(self, bdate, edate):
    #     try:
    #         current_date = bdate

    #         while current_date <= edate:

    #             date_str = current_date.strftime("%Y%m%d")         # SAP date
    #             hatch_date_str = current_date.strftime("%Y-%m-%d")  # PostgreSQL date

    #             print(f"\n[INFO] Processing IBPF date: {current_date}")

    #             params = {
    #                 "$filter": f"(Erdat ge '{date_str}' and Erdat le '{date_str}')",
    #                 "$format": "json",
    #             }

    #             response = requests.get(
    #                 url, params=params, auth=HTTPBasicAuth(username, password)
    #             )

    #             if response.status_code != 200:
    #                 err = (
    #                     f"SAP API failed for {current_date}: "
    #                     f"{response.status_code} - {response.text}"
    #                 )
    #                 print(f"[ERROR] {err}")
    #                 email_notify.send_email(
    #                     filename=current_file_path,
    #                     message="[ERROR] IBPF SAP fetch failed:\n" + str(err),
    #                 )
    #                 raise Exception(err)

    #             data = response.json()
    #             results = data.get("d", {}).get("results", [])

    #             print(f"[INFO] SAP records fetched: {len(results)} for Erdat {date_str}")

    #             batch_rows = [self.prepare_row_data(ro) for ro in results]

    #             print(f"[INFO] Records prepared for batch insert: {len(batch_rows)}")

    #             delete_query = """
    #                 DELETE FROM public.bi_ir_ibpf_set
    #                 WHERE hatchdate = %s;
    #             """

    #             deleted_count = self.dbase.execute_query(delete_query, (hatch_date_str,))

    #             print(f"[INFO] Deleted {deleted_count} records for HatchDate {hatch_date_str}")

    #             if batch_rows:
    #                 self.bulk_insert_iron_layer("bi_ir_sp_full_refresh_ibpf_set", batch_rows)
    #                 print(f"[INFO] Inserted {len(batch_rows)} records for SAP Erdat {date_str}")
    #             else:
    #                 print(f"[INFO] No SAP records to insert for Erdat {date_str}")

    #             current_date += timedelta(days=1)

    #         print("\n[INFO] All IBPF dates processed successfully.")
    #         print("[INFO] Refreshing Gold Layer Procedure...")

    #         self.refresh_gd_layer("bi_gd_sp_refresh_ibpf_set_hatchdate")

    #         print("[INFO] Gold Layer procedure refresh completed.")
    #         print("\n[INFO] IBPF ETL job completed successfully.")

    #     except Exception as e:
    #         print(f"[ERROR] IBPF ETL failed: {e}")
    #         email_notify.send_email(
    #             filename=current_file_path,
    #             message="[ERROR] In get_planned_placement Method:\n" + str(e),
    #         )
    #         raise

    #     finally:
    #         self.dbase.close()

    def get_planned_placement(self, bdate, edate):

        successful_dates = []
        failed_dates = []

        PAGE_SIZE = 100

        try:
            current_date = bdate

            while current_date <= edate:

                date_str = current_date.strftime("%Y%m%d")
                print("\n" + "=" * 70)
                print(f"[INFO] Processing IBPF date: {current_date}")
                print("=" * 70)

                all_results = []
                skip = 0
                date_failed = False
                failure_reason = ""

                # =========================================================
                # FETCH SAP DATA WITH PAGINATION
                # =========================================================

                while True:

                    params = {
                        "$filter": (
                            f"Erdat eq '{date_str}'"
                        ),
                        "$format": "json",
                        "$top": PAGE_SIZE,
                        "$skip": skip,
                    }

                    print(
                        f"[INFO] SAP fetch | "
                        f"Erdat={date_str} | "
                        f"skip={skip} | "
                        f"top={PAGE_SIZE}"
                    )

                    try:

                        response = requests.get(
                            url,
                            params=params,
                            auth=HTTPBasicAuth(username, password),
                            timeout=(30, 180),
                        )

                    except requests.exceptions.RequestException as req_err:

                        failure_reason = (
                            f"SAP request exception for {current_date} "
                            f"skip={skip}: {req_err}"
                        )

                        print(f"[ERROR] {failure_reason}")

                        date_failed = True
                        break

                    # -----------------------------------------------------
                    # HANDLE SAP API FAILURE
                    # -----------------------------------------------------

                    if response.status_code != 200:

                        failure_reason = (
                            f"SAP API failed for {current_date} "
                            f"skip={skip}: "
                            f"{response.status_code} - {response.text[:1000]}"
                        )

                        print(f"[ERROR] {failure_reason}")

                        date_failed = True
                        break

                    # -----------------------------------------------------
                    # PARSE SAP RESPONSE
                    # -----------------------------------------------------

                    try:

                        data = response.json()

                        results = data.get("d", {}).get("results", [])

                        if not isinstance(data, dict) or not isinstance(data.get("d"), dict):
                            raise ValueError("SAP response missing expected 'd' object")

                        if "results" not in data["d"] or not isinstance(results, list):
                            raise ValueError("SAP response missing valid 'd.results' list")

                        if len(results) > PAGE_SIZE:
                            raise ValueError(
                                f"SAP returned {len(results)} records, exceeding requested page size {PAGE_SIZE}"
                            )

                    except Exception as json_err:

                        failure_reason = (
                            f"Invalid SAP response for {current_date} "
                            f"skip={skip}: {json_err}"
                        )

                        print(f"[ERROR] {failure_reason}")

                        date_failed = True
                        break

                    fetched_count = len(results)

                    print(
                        f"[INFO] SAP page fetched: "
                        f"{fetched_count} records"
                    )

                    if fetched_count == 0:
                        break

                    all_results.extend(results)
                    print(f"[INFO] Cumulative records for Erdat {date_str}: {len(all_results)}")

                    if fetched_count < PAGE_SIZE:
                        break

                    skip += PAGE_SIZE

                # =========================================================
                # SKIP FAILED DATE
                # =========================================================

                if date_failed:

                    print(
                        f"[WARN] Skipping date {current_date} "
                        f"due to SAP failure."
                    )

                    print(
                        f"[WARN] Existing PostgreSQL records "
                        f"will remain unchanged."
                    )

                    failed_dates.append(
                        {
                            "date": str(current_date),
                            "reason": failure_reason,
                        }
                    )

                    try:
                        email_notify.send_email(
                            filename=current_file_path,
                            message=(
                                f"[WARNING] IBPF SAP date skipped\n"
                                f"Date: {current_date}\n"
                                f"Reason: {failure_reason}\n"
                                f"Existing database records preserved."
                            ),
                        )
                    except Exception as mail_err:
                        print(f"[WARN] Email notification failed: {mail_err}")

                    current_date += timedelta(days=1)
                    continue

                print(
                    f"[INFO] Total SAP records fetched: "
                    f"{len(all_results)} for Erdat {date_str}"
                )

                # =========================================================
                # PREPARE AND INSERT DATE DATA
                # =========================================================

                try:

                    batch_rows = [
                        self.prepare_row_data(ro)
                        for ro in all_results
                    ]

                    print(
                        f"[INFO] Records prepared for batch insert: "
                        f"{len(batch_rows)}"
                    )

                    # # -----------------------------------------------------
                    # # DELETE EXISTING DATE DATA
                    # # -----------------------------------------------------

                    # delete_query = """
                    #     DELETE FROM public.bi_ir_ibpf_set
                    #     WHERE hatchdate = %s;
                    # """

                    # deleted_count = self.dbase.execute_query(
                    #     delete_query,
                    #     (hatch_date_str,)
                    # )

                    # print(
                    #     f"[INFO] Deleted {deleted_count} records "
                    #     f"for HatchDate {hatch_date_str}"
                    # )

                    # -----------------------------------------------------
                    # BULK INSERT
                    # -----------------------------------------------------

                    if batch_rows:

                        self.bulk_insert_iron_layer(
                            "bi_ir_sp_full_refresh_ibpf_set",
                            batch_rows
                        )

                        print(
                            f"[INFO] Inserted {len(batch_rows)} records "
                            f"for SAP Erdat {date_str}"
                        )

                    else:

                        print(
                            f"[INFO] No SAP records to insert "
                            f"for Erdat {date_str}"
                        )

                    successful_dates.append(str(current_date))

                    print(
                        f"[SUCCESS] IBPF date {current_date} "
                        f"processed successfully."
                    )

                except Exception as db_err:

                    failure_reason = (
                        f"IBPF processing failed for "
                        f"{current_date}: {db_err}"
                    )

                    print(f"[ERROR] {failure_reason}")

                    failed_dates.append(
                        {
                            "date": str(current_date),
                            "reason": failure_reason,
                        }
                    )

                    try:
                        email_notify.send_email(
                            filename=current_file_path,
                            message=(
                                f"[ERROR] IBPF date processing failed\n"
                                f"Date: {current_date}\n"
                                f"Reason: {failure_reason}"
                            ),
                        )
                    except Exception as mail_err:
                        print(f"[WARN] Email notification failed: {mail_err}")

                # =========================================================
                # MOVE TO NEXT DATE
                # =========================================================

                current_date += timedelta(days=1)

            # =============================================================
            # FINAL PROCESSING SUMMARY
            # =============================================================

            print("\n" + "=" * 70)
            print("[INFO] IBPF SAP EXTRACTION SUMMARY")
            print("=" * 70)

            print(f"[INFO] Total successful dates: {len(successful_dates)}")
            print(f"[INFO] Total failed dates: {len(failed_dates)}")

            if successful_dates:

                print("\n[SUCCESS] Successfully processed dates:")

                for processed_date in successful_dates:
                    print(f"  - {processed_date}")

            if failed_dates:

                print("\n[WARNING] Failed / skipped dates:")

                for failed in failed_dates:
                    print(
                        f"  - {failed['date']} | "
                        f"{failed['reason']}"
                    )

            # =============================================================
            # REFRESH GOLD LAYER
            # =============================================================

            if successful_dates:

                print("\n[INFO] Refreshing Gold Layer Procedure...")

                try:

                    self.refresh_gd_layer(
                        "bi_gd_sp_refresh_ibpf_set_hatchdate"
                    )

                    print(
                        "[SUCCESS] Gold Layer procedure "
                        "refresh completed."
                    )

                except Exception as gold_err:

                    print(
                        f"[ERROR] Gold Layer refresh failed: "
                        f"{gold_err}"
                    )

                    try:
                        email_notify.send_email(
                            filename=current_file_path,
                            message=(
                                "[ERROR] IBPF Gold Layer refresh failed:\n"
                                + str(gold_err)
                            ),
                        )
                    except Exception as mail_err:
                        print(f"[WARN] Email notification failed: {mail_err}")

                    raise

            else:

                print(
                    "[WARN] No successful dates. "
                    "Gold Layer refresh skipped."
                )

            print("\n" + "=" * 70)
            print("[INFO] IBPF ETL JOB COMPLETED")
            print("=" * 70)

            print(f"[INFO] Successful dates: {len(successful_dates)}")
            print(f"[INFO] Failed dates: {len(failed_dates)}")

            if failed_dates:
                print(
                    "[WARNING] ETL completed with skipped dates. "
                    "Review the failures above."
                )
            else:
                print(
                    "[SUCCESS] All IBPF dates processed successfully."
                )

        finally:

            self.dbase.close()


if __name__ == "__main__":

    today = datetime.today().date()
    current_week_start = today - timedelta(days=today.weekday())

    db = Database()
    db.connect()

    try:
        row_count = extract_count(
            db.execute_query("SELECT COUNT(*) FROM public.bi_ir_ibpf_set;")
        )
        print(f"[INFO] Existing rows in bi_ir_ibpf_set: {row_count}")

        if row_count == 0:
            
            start_date = datetime.strptime(INITIAL_LOAD_DATE, "%Y-%m-%d").date()
        else:
           
            start_date = current_week_start - timedelta(weeks=1)
    finally:
        db.close()

   
    end_date = current_week_start + timedelta(weeks=3) - timedelta(days=1)

    print(f"[INFO] IBPF ETL range: {start_date} to {end_date}")

    sap = Extraction()
    sap.get_planned_placement(start_date, end_date)