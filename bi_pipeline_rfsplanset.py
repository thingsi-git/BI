import requests
from requests.auth import HTTPBasicAuth
import json
from datetime import datetime, timedelta
import time
from database import Database
# import config
from mail import ErrorNotificationService
import os

email_notify = ErrorNotificationService()
current_file_path = "centralserver/bi_pipeline/prod/bi_pipelines_rfsplanset.py"

url = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/LiftingImportSet/"

username = "10017716@abisexport.com"
password = "Reset@123"
RFS_DEL_QUERY = "TRUNCATE TABLE bi_ir_rfs_set"

RFS_FIELDS_TO_EXTRACT = [
                "Charg", "Ersda", "Zprior", "StatusUpdon", "Zregion", "Branch", "Lgort", "Partner", "FarmerName", "FarmerRegion", 
                "ZmeanAge", "ChicksConsumed", "ChickMort", "PlacedQty", "BodyWeight", "TWeight", "Fieldfcr", "EcShed", "ShedText", 
                "BrZlmg", "BrRlmg", "BrArmg", "BrTsmg", "TDate", "TTime", "TQuanEa", "TQuanKg", "Erzet", "Ernam", "TobeSoldTon", 
                "TobeSoldEa", "RemainQty", "RemainTon", "ThMenge", "ThMenge1", "ThMenge2", "ThMenge3", "OldErzet", "OldErnam", 
                "OldTobeSoldTon", "OldTobeSoldEa", "ReasonType", "FarmerConfirmation", "ActBw", "CdAppicableCheck", "PitaraIndicator", 
                "OldBmRfsTon", "OldBmRfsEa", "Lifting_reason", "Ddtext", "Result", "Remarks","PRIOR_TEXT","ZoneCode","ZoneText","RegionText",
                "BranchText","BICluster","ZRegionCluster"
            ]

class Extraction:
    def __init__(self):
        self.dbase = Database()
        self.dbase.connect()

    @staticmethod
    def parse_date(date_str):
        if not date_str or str(date_str).strip() in ("", "00000000"):
            return None
        try:
            return datetime.strptime(date_str, "%Y%m%d").date()
        except ValueError:
            print(f"[WARN] Invalid time format received from SAP: {date_str}")
            return None

    @staticmethod
    def parse_time(time_str):
        if not time_str or str(time_str).strip() in ("", "000000"):
            return None
        try:
            return datetime.strptime(time_str, "%H%M%S").time()
        except ValueError:
            print(f"[WARN] Invalid time format received from SAP: {time_str}")
            return None

    @staticmethod
    def parse_iso_time(iso_time):
        """
        Parses an ISO 8601 time string (e.g., 'PT13H00M05S') into a timedelta object.
        """
        hours = int(iso_time[2 : iso_time.index("H")]) if "H" in iso_time else 0
        minutes = (
            int(iso_time[iso_time.index("H") + 1 : iso_time.index("M")])
            if "M" in iso_time
            else 0
        )
        seconds = (
            int(iso_time[iso_time.index("M") + 1 : iso_time.index("S")])
            if "S" in iso_time
            else 0
        )
        return timedelta(hours=hours, minutes=minutes, seconds=seconds)


    def combine_date_and_time(self, date_str, time_str):
        """
        Combines a date string and an ISO 8601 time string into a datetime object.
        """
        date = datetime.strptime(date_str, "%Y%m%d")
        time_delta = self.parse_iso_time(time_str) 
        return date + time_delta 

    def truncate_table(self):
        try:
            r = self.dbase.execute_query(RFS_DEL_QUERY)
            return r
        except Exception as e:
            print("[ERROR] Truncating table:", e)
            return None

    def refresh_bz_layer(self, proc):
        print(f"[INFO] Refreshing bz layer...")
        try:
            self.dbase.execute_stored_procedure(proc)
        except Exception as e:
            print(f"Error while refreshing bz layer using {proc}: {e}")
            raise


    def refresh_iron_layer(self, proc, proc_args):
        print(f"[INFO] Inserting data into iron layer...")
        try:
            self.dbase.execute_stored_procedure(proc, proc_args)
        except Exception as e:
            print(f"Error while refreshing iron layer using {proc}: {e}")
            raise


    def refresh_gd_layer(self, proc):
        print("[INFO] Refreshing gold layer...")
        try:
            self.dbase.execute_stored_procedure(proc)
        except Exception as e:
            print(f"Error while refreshing gold layer using {proc}: {e}")
            raise


    def parse_row_data(self, ro):
        """
        Processes the JSON data and inserts it into the database using the 'upsert_ready_for_sale' stored procedure.
        """
        print("[INFO] Processing collection data...")
        result = None
        try:
            # Fields to extract from the JSON input
            fields_to_extract = RFS_FIELDS_TO_EXTRACT

            # Parse and extract the required fields
            parsed_row = {field: ro.get(field) for field in fields_to_extract}

            bic_val = parsed_row.get("BICluster")
            if bic_val is None or not str(bic_val).strip():
                parsed_row["BICluster"] = parsed_row.get("Branch")

            # cr_val = parsed_row.get("ZRegionCLuster")
            # if cr_val is None or not str(cr_val).strip():
            #     parsed_row["ZRegionCLuster"] = parsed_row.get("Zregion")

            cr_val = parsed_row.get("ZRegionCluster")
            if cr_val is None or not str(cr_val).strip():
                parsed_row["ZRegionCluster"] = parsed_row.get("Zregion")

            # Prepare arguments for the stored procedure
            procedure_args = (
                parsed_row["Charg"],
                self.parse_date(parsed_row["Ersda"]),
                parsed_row["Zprior"],
                self.parse_date(parsed_row["StatusUpdon"]),
                parsed_row["Zregion"],
                parsed_row["Branch"],
                parsed_row["Lgort"],
                parsed_row["Partner"],
                parsed_row["FarmerName"],
                parsed_row["FarmerRegion"],
                parsed_row["ZmeanAge"],
                parsed_row["ChicksConsumed"],
                parsed_row["ChickMort"],
                parsed_row["PlacedQty"],
                float(parsed_row["BodyWeight"]) if parsed_row["BodyWeight"] else None,
                float(parsed_row["TWeight"]) if parsed_row["TWeight"] else None,
                float(parsed_row["Fieldfcr"]) if parsed_row["Fieldfcr"] else None,
                parsed_row["EcShed"],
                parsed_row["ShedText"],
                parsed_row["BrZlmg"],
                parsed_row["BrRlmg"],
                parsed_row["BrArmg"],
                parsed_row["BrTsmg"],
                self.parse_date(parsed_row["TDate"]),
                self.parse_time(parsed_row["TTime"]),
                parsed_row["TQuanEa"],
                float(parsed_row["TQuanKg"]) if parsed_row["TQuanKg"] else None,
                self.parse_time(parsed_row["Erzet"]),
                parsed_row["Ernam"],
                float(parsed_row["TobeSoldTon"]) if parsed_row["TobeSoldTon"] else None,
                parsed_row["TobeSoldEa"],
                parsed_row["RemainQty"],
                float(parsed_row["RemainTon"]) if parsed_row["RemainTon"] else None,
                # parsed_row["ThMenge"],
                # parsed_row["ThMenge1"],
                # parsed_row["ThMenge2"],
                # parsed_row["ThMenge3"],
                int(parsed_row["ThMenge"]) if parsed_row["ThMenge"] else None,
                int(parsed_row["ThMenge1"]) if parsed_row["ThMenge1"] else None,
                int(parsed_row["ThMenge2"]) if parsed_row["ThMenge2"] else None,
                int(parsed_row["ThMenge3"]) if parsed_row["ThMenge3"] else None,
                self.parse_time(parsed_row["OldErzet"]),
                parsed_row["OldErnam"],
                (
                    float(parsed_row["OldTobeSoldTon"])
                    if parsed_row["OldTobeSoldTon"]
                    else None
                ),
                parsed_row["OldTobeSoldEa"],
                parsed_row["ReasonType"],
                parsed_row["FarmerConfirmation"],
                float(parsed_row["ActBw"]) if parsed_row["ActBw"] else None,
                parsed_row["CdAppicableCheck"],
                parsed_row["PitaraIndicator"],
                float(parsed_row["OldBmRfsTon"]) if parsed_row["OldBmRfsTon"] else None,
                parsed_row["OldBmRfsEa"],
                parsed_row["Lifting_reason"],
                parsed_row["Ddtext"],
                parsed_row["Result"],
                parsed_row["Remarks"],
                parsed_row["PRIOR_TEXT"],
                parsed_row.get("ZoneCode"),
                parsed_row.get("ZoneText"),
                parsed_row.get("RegionText"),
                parsed_row.get("BranchText"),
                parsed_row.get("BICluster"),
                parsed_row.get("ZRegionCluster")
            )

            self.refresh_iron_layer("bi_ir_sp_full_refresh_rfs_set", procedure_args)

        except Exception as e:
            print(f"[ERROR {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Error while processing data:", e)
            email_notify.send_email(filename=current_file_path, message='[ERROR] In Parse Row Data Method:- \n' + str(e))
            raise

    def get_ready_for_sale(self, bdate, edate):
        
        print(f"\n[INFO {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]: Fetching RFS data for date: {today.strftime('%Y-%m-%d')}")
        try:
            # Convert the date objects to string format (YYYYMMDD)
            start_date_str = bdate.strftime("%Y%m%d")
            # start_date_str = "20260514"
            print(f"[DEBUG] Start date for API filter: {start_date_str}")
            end_date_str = edate.strftime("%Y%m%d")
            # end_date_str = "20260514"
            print(f"[DEBUG] End date for API filter: {end_date_str}")

            params = {
                "$filter": f"(Ersda ge '{start_date_str}' and Ersda le '{end_date_str}')",
                "$format": "json",
            }

            print(f"[DEBUG] RFS plan set api url is : {url}")
            print(f"[DEBUG] RFS plan set api parameters are : {params}")

            response = requests.get(
                url, params=params, auth=HTTPBasicAuth(username, password)
            )
            if response.status_code == 200:
                print("[INFO] API request successful...")
                self.data = response.json()

                # Lets call the delete stored procedure here
                self.truncate_table()

                results = self.data.get("d", {}).get("results", [])
                print(f"[INFO] Total records fetched from SAP RFS set: {len(results)}")
                count = 0
                for ro in results:
                    self.parse_row_data(ro)
                    count += 1
                    # exit(1)

                print(f"\n[INFO] Inserted {count} records into iron layer. Sleeping for 10 seconds...")
               
                time.sleep(10)

                self.refresh_bz_layer("bi_bz_sp_upsert_rfs_set")

                print(f"\n[INFO] Completed refreshing bronze layer. Sleeping for 15 seconds...")
                time.sleep(15)
                
                self.dbase.refresh_materialized_view("mv_rfs_set")
                print(f"\n[INFO] Refreshed Materialized View.")
                time.sleep(15)

                self.refresh_gd_layer("public.bi_gd_sp_refresh_rfs_set")

                print("\n[INFO] Refreshed Gold Layer successfully.")
            else:
                err=f"Error: {response.status_code} - {response.text}"
                print(err)
                email_notify.send_email(filename=current_file_path, message='[ERROR] In Get Ready For Sale Method:- \n' + str(err))
                exit(1)
        except Exception as e:
            print("Error is :", e)
            email_notify.send_email(filename=current_file_path, message='[ERROR] In Get Ready For Sale Method:- \n' + str(e))


if __name__ == "__main__":
    print("-----------------------------------------------------------------------  Starting ETL Pipeline RFS Plan Set ------------------------------------------------------------------------------")
    
    sap = Extraction()
    today = datetime.today().date()
    sap.get_ready_for_sale(today, today)
    sap.dbase.close()

    print(f"\n[INFO {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]: RFS ETL job finished successfully.\n")

