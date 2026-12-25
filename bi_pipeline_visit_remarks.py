import requests
from requests.auth import HTTPBasicAuth
from datetime import date, time, datetime , timedelta
from psycopg2.extras import Json
from database import Database
# import config
from mail import ErrorNotificationService
# import config
import time as tm

email_notify = ErrorNotificationService()
current_file_path = "centralserver/bi_pipeline/prod/bi_pipeline_visit_remark_set.py"

url = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/VisitRemarksSet/"

username = "10017716@abisexport.com"
password = "Reset@123"

class Extractor:
    _ld_date =""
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
    def to_iso_date(x):
        if x is None:
            return None
        if isinstance(x, date):
            return x.isoformat()
        # if you have "20260127"
        if isinstance(x, str) and len(x) == 8 and x.isdigit():
            return datetime.strptime(x, "%Y%m%d").date().isoformat()
        return str(x)

    @staticmethod
    def to_iso_time(x):
        if x is None:
            return None
        if isinstance(x, time):
            return x.strftime("%H:%M:%S")
        s = str(x).strip()
        if ":" in s:
            return s
        if len(s) == 6 and s.isdigit():
            return f"{s[0:2]}:{s[2:4]}:{s[4:6]}"
        return None

    def execute_stored_procedure(self, procedure_name):
        try:
            with self.conn.cursor() as cur:
                cur.execute(f"CALL {procedure_name}();")
                self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            raise Exception(f"Error executing stored procedure {procedure_name}: {e}")

    
    def build_rows(self,results):
        print("[INFO] Parsing rows from API results...")
        rows = []
        for dr in results:
            rows.append({
                "lotnumber":   dr.get("Lotnumber"),
                "runningage":  dr.get("Runningage"),
                "enteredby":   dr.get("Enteredby"),
                "empname":     dr.get("EmpName"),
                "counter":     dr.get("Counter"),
                "entrydate":   self.to_iso_date(dr.get("Entrydate")),   # "YYYY-MM-DD"
                "entrytime":   self.to_iso_time(dr.get("Entrytime")),     # "HH:MM:SS"
                "visitremark": dr.get("VisitRemark"),
                "result":      bool(dr.get("Result")) if dr.get("Result") is not None else None,
                "remarks":     dr.get("Remarks"),
                "bodywt":      float(dr["BodyWt"]) if dr.get("BodyWt") not in (None, "") else None,
                "role": dr.get("Role"),
                "role_desc": dr.get("RoleDesc"),
                "org_value": dr.get("OrgValue"),
                "org_unit": dr.get("OrgUnit")
            })  
        return rows      


    def load_data(self, prevdt, results):
        # entrydate_iso = datetime.strptime(prevdt, "%Y%m%d").date()
        rows = self.build_rows(results)
        print(f"[INFO] Loading {len(rows)} rows for date {prevdt} into the database...")
        proc_args = (prevdt, Json(rows))
        if not rows:
            exit(1)
        self.dbase.execute_stored_procedure("bi_ir_sp_day_refresh_visit_remarks_jsonb", proc_args)


    def call_api(self, prevdate):
        try:
            prevdate = prevdate.strftime('%Y%m%d')
            params = {
                "$filter": f"(Entrydate eq '{prevdate}')",
                "$format": "json"
            }
            print(f"[DEBUG] Visit Remarks set api url is : {url}")
            print(f"[DEBUG] Visit Remarks set api parameters are : {params}")
           
            response = requests.get(url, params=params, auth=HTTPBasicAuth(username, password))
            
            if response.status_code == 200:
                print("[INFO] API request successful...")
                self.data = response.json()
                results = self.data.get('d', {}).get('results', [])
                
                self.load_data(prevdate, results)
                tm.sleep(10)

                self.dbase.execute_stored_procedure("bi_gd_sp_refresh_visit_set")

                print("[INFO] Refreshing Visit Analysis...")
                tm.sleep(10)

                self.dbase.execute_stored_procedure("bi_gd_sp_refresh_visit_analysis")
                print("[INFO] Refreshing Visit Analysis...")
                tm.sleep(10)
                self.dbase.execute_stored_procedure("bi_gd_sp_refresh_visit_set_generated")

            else:
                print(f"[ERROR] Error: {response.status_code} - {response.text}")
                exit(1)
            
        except Exception as e:
            print ("Error is :",e)
            email_notify.send_email(filename=current_file_path,message='[ERROR] In call_api Method:- \n' + str(e))

        finally:
            self.dbase.close()



if __name__ == "__main__":

    today_date_obj = datetime.today().date()
    last_day = today_date_obj - timedelta(days=1)
    print(f"\n[INFO {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]: Fetching Visit Remarks data for date: {last_day.strftime('%Y-%m-%d')}\n")

    sap = Extractor()   
    sap.call_api(last_day)

    print(f"\n[INFO {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]: Visit Remarks job finished successfully.\n")