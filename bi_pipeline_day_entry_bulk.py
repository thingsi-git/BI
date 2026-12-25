import config
import requests
from requests.auth import HTTPBasicAuth
from psycopg2.extras import Json
from datetime import datetime, timedelta
from time import perf_counter, sleep
import random

from database import Database
from mail import ErrorNotificationService


API_URL = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/DayEntrySet"

SAP_USR = "10017716@abisexport.com"
SAP_PAS = "Reset@123"

# Fallback / first run date
LAST_RUNNING_DATE = "20250201"

DAY_ENTRY_JSONB_SP = "bi_ir_sp_day_refresh_day_entry_jsonb"

# API tuning
MAX_RETRIES =  3
TIMEOUT = (10, 240)

# Debug controls
DEBUG = False
DEBUG_SAMPLE_ROWS = 2

DAY_ENTRY_FIELDS = [
            "Branch", "BranchName", "Lgort", "lgort_name", "Lotnumber", "Runningage", "Entrydate", "Entrytime", "Enteredby", 
            "Mortalitystandard", "Mortality", "Mortalityphotograph", "Feedstandard", "B1feedconsumption", "B1feedstock", 
            "B2feedconsumption", "B2feedstock", "B3feedconsumption", "B3feedstock", "Feedstockphotograph", "Waterstandard", 
            "Waterconsumption", "Bodyweightstandard", "Bodyweight", "Bodyweightphotograph", "B1feederStock", "B2feederStock", 
            "B3feederStock", "UnplannedFeedchange", "EntryLatitude", "EntryLongitude", "ApprovedDate", "ApprovedTime", 
            "ApprovedBy", "ConfirmationNumber", "ConfirmationCounter", "DeletionFlag", "PostingRemarks", "UserType", "Result", 
            "Remarks","ApprovalFlag","B4feedconsumption","B4feedstock","B4feederStock"
            ]

email_notify = ErrorNotificationService()
current_file_path = "centralserver/bi_pipeline/prod/bi_pipeline_day_entry_bulk.py"


def to_str(v):
    if v is None:
        return None
    s = str(v).strip()
    return s if s != "" else None

def to_float(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        s = v.strip()
        if s == "" or s.lower() in ("null", "none"):
            return None
        if s.endswith("-"):
            s = "-" + s[:-1].strip()
        s = s.replace(",", "")
        try:
            return float(s)
        except Exception:
            return None
    try:
        return float(v)
    except Exception:
        return None

def to_int(v):
    f = to_float(v)
    if f is None:
        return None
    try:
        return int(f)
    except Exception:
        return None

def to_bool(v):
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "x", "1", "yes", "y"):
        return True
    if s in ("false", "0", "no", "n"):
        return False
    return bool(v)


class Extractor:
    def __init__(self):
        self.auth = HTTPBasicAuth(SAP_USR, SAP_PAS)
        self.session = requests.Session()
        self.db = Database()
        self.db.connect()

        self.success_dates = []
        self.failed_dates = []
        self.day_stats = []

    def close(self):
        try:
            self.session.close()
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass

    def to_iso_datetime(self, dt_obj):
        if dt_obj is None:
            return None
        if isinstance(dt_obj, datetime):
            return dt_obj.isoformat(sep=" ")
        return str(dt_obj)

    def parse_iso_time(self, iso_time):
        """
        Parses ISO 8601 duration strings like:
        PT13H00M05S
        PT2H
        PT45M
        PT30S

        Returns timedelta or None.
        """
        if iso_time is None:
            return None

        s = str(iso_time).strip()
        if not s:
            return None

        try:
            if not s.startswith("PT"):
                return None

            hours = 0
            minutes = 0
            seconds = 0

            if "H" in s:
                hours = int(s[2:s.index("H")])

            if "M" in s:
                start = s.index("H") + 1 if "H" in s else 2
                minutes = int(s[start:s.index("M")])

            if "S" in s:
                if "M" in s:
                    start = s.index("M") + 1
                elif "H" in s:
                    start = s.index("H") + 1
                else:
                    start = 2
                seconds = int(s[start:s.index("S")])

            return timedelta(hours=hours, minutes=minutes, seconds=seconds)
        except Exception:
            return None

    def combine_date_and_time(self, date_str, time_str):
        """
        Safer combination:
        - returns None if date is invalid/missing
        - returns date-only datetime if time is missing/invalid
        """
        ds = to_str(date_str)
        if not ds or ds == "00000000":
            return None

        try:
            base_date = datetime.strptime(ds, "%Y%m%d")
        except Exception:
            return None

        td = self.parse_iso_time(time_str)
        if td is None:
            return base_date

        return base_date + td

    def get_next_day(self):
        """
        Reads latest entrydatetime from target table and starts from 3 days before it.
        Falls back to LAST_RUNNING_DATE if table is empty.
        """
        print("[INFO] Determining start date from latest loaded data...")
        try:
            result = self.db.execute_query(
                """
                SELECT entrydatetime
                FROM public.bi_ir_day_entry_set
                WHERE entrydatetime IS NOT NULL
                ORDER BY entrydatetime DESC
                LIMIT 1;
                """
            )
            if result:
                latest_entrydatetime = result[0][0]
                next_day = latest_entrydatetime - timedelta(days=45)
                next_day_str = next_day.strftime("%Y%m%d")
                print(f"[INFO] Latest entrydatetime: {latest_entrydatetime}")
                print(f"[INFO] Starting from: {next_day_str}")
                return next_day_str

            print("[INFO] No prior rows found. Using fallback start date.")
            return LAST_RUNNING_DATE

        except Exception as e:
            print(f"[WARN] Failed to determine next day from DB: {e}")
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In get_next_day Method:- \n' + str(e)
            )
            return LAST_RUNNING_DATE

    def fetch_day_with_retry(self, date_obj):
        date_str = date_obj.strftime("%Y%m%d")
        params = {
            "$filter": f"Entrydate eq '{date_str}'",
            "$format": "json"
        }

        last_err = None
        total_api_time = 0.0

        for attempt in range(MAX_RETRIES + 1):
            api_start = perf_counter()
            try:
                resp = self.session.get(API_URL, params=params, auth=self.auth, timeout=TIMEOUT)
                api_end = perf_counter()
                total_api_time += (api_end - api_start)
            except Exception as e:
                api_end = perf_counter()
                total_api_time += (api_end - api_start)
                last_err = f"EXCEPTION: {e}"

                if attempt == MAX_RETRIES:
                    return None, total_api_time, last_err

                sleep((2 ** attempt) + random.random())
                continue

            if resp.status_code == 200:
                return resp, total_api_time, None

            if resp.status_code in (429, 502, 503, 504):
                last_err = f"HTTP_{resp.status_code}: {(resp.text or '')[:300]}"
                if attempt == MAX_RETRIES:
                    return resp, total_api_time, last_err
                sleep((2 ** attempt) + random.random())
                continue

            last_err = f"HTTP_{resp.status_code}: {(resp.text or '')[:300]}"
            return resp, total_api_time, last_err

        return None, total_api_time, last_err or "Unknown failure"

    def transform_day_data(self, results, run_date):
        """
        Transform all API rows for one day into JSON-safe dicts.
        """
        t0 = perf_counter()
        rows = []
        bad = 0
        logged = 0

        for idx, dr in enumerate(results, start=1):
            try:
                raw = {field: dr.get(field) for field in DAY_ENTRY_FIELDS}

                row = {
                    "branch": to_str(raw.get("Branch")),
                    "branchname": to_str(raw.get("BranchName")),
                    "lgort": to_str(raw.get("Lgort")),
                    "lgort_name": to_str(raw.get("lgort_name")),
                    "lotnumber": to_str(raw.get("Lotnumber")),
                    "runningage": to_int(raw.get("Runningage")),
                    "entrydatetime": self.to_iso_datetime(self.combine_date_and_time(raw.get("Entrydate"), raw.get("Entrytime"))),
                    "enteredby": to_str(raw.get("Enteredby")),
                    "mortalitystandard": to_float(raw.get("Mortalitystandard")),
                    "mortality": to_float(raw.get("Mortality")),
                    "mortalityphotograph": to_str(raw.get("Mortalityphotograph")),
                    "feedstandard": to_float(raw.get("Feedstandard")),
                    "b1feedconsumption": to_float(raw.get("B1feedconsumption")),
                    "b1feedstock": to_float(raw.get("B1feedstock")),
                    "b2feedconsumption": to_float(raw.get("B2feedconsumption")),
                    "b2feedstock": to_float(raw.get("B2feedstock")),
                    "b3feedconsumption": to_float(raw.get("B3feedconsumption")),
                    "b3feedstock": to_float(raw.get("B3feedstock")),
                    "feedstockphotograph": to_str(raw.get("Feedstockphotograph")),
                    "waterstandard": to_float(raw.get("Waterstandard")),
                    "waterconsumption": to_float(raw.get("Waterconsumption")),
                    "bodyweightstandard": to_float(raw.get("Bodyweightstandard")),
                    "bodyweight": to_float(raw.get("Bodyweight")),
                    "bodyweightphotograph": to_str(raw.get("Bodyweightphotograph")),
                    "b1feederstock": to_float(raw.get("B1feederStock")),
                    "b2feederstock": to_float(raw.get("B2feederStock")),
                    "b3feederstock": to_float(raw.get("B3feederStock")),
                    "unplannedfeedchange": to_str(raw.get("UnplannedFeedchange")),
                    "entrylatitude": to_float(raw.get("EntryLatitude")),
                    "entrylongitude": to_float(raw.get("EntryLongitude")),
                    "approveddatetime": self.to_iso_datetime(self.combine_date_and_time(raw.get("ApprovedDate"), raw.get("ApprovedTime"))),
                    "approvedby": to_str(raw.get("ApprovedBy")),
                    "confirmationnumber": to_str(raw.get("ConfirmationNumber")),
                    "confirmationcounter": to_str(raw.get("ConfirmationCounter")),
                    "deletionflag": to_str(raw.get("DeletionFlag")),
                    "postingremarks": to_str(raw.get("PostingRemarks")),
                    "usertype": to_str(raw.get("UserType")),
                    "result": to_bool(raw.get("Result")),
                    "remarks": to_str(raw.get("Remarks")),
                    "approvalflag": (
                        str(raw.get("ApprovalFlag")).lower()
                        if raw.get("ApprovalFlag") is not None
                        else None
                    ),
                    "b4feedconsumption": to_float(raw.get("B4feedconsumption")),
                    "b4feedstock": to_float(raw.get("B4feedstock")),
                    "b4feederstock": to_float(raw.get("B4feederStock")),
                }
                if not row["lotnumber"]:
                    bad += 1
                    continue

                rows.append(row)

            except Exception as e:
                bad += 1
                if logged < 3:
                    logged += 1
                    print(f"[PARSE-ERR] date={run_date} row#{idx}: {e}")

        t1 = perf_counter()

        if DEBUG and rows:
            print(f"[DEBUG] Sample transformed rows for {run_date}:")
            for sample in rows[:DEBUG_SAMPLE_ROWS]:
                print(sample)

        return rows, (t1 - t0), bad

    def load_day_jsonb(self, date_obj, rows):
        """
        One DB call per day.
        The stored procedure is expected to:
        - delete that day's data
        - insert all rows from JSONB
        """
        db_start = perf_counter()
        try:
            ok = self.db.execute_stored_procedure(
                DAY_ENTRY_JSONB_SP,
                (date_obj.strftime("%Y%m%d"), Json(rows))
            )
            db_end = perf_counter()
            return ok, (db_end - db_start), None
        except Exception as e:
            try:
                self.db.connection.rollback()
            except Exception:
                pass
            db_end = perf_counter()
            return False, (db_end - db_start), str(e)

    def process_one_day(self, date_obj):
        day_str = date_obj.strftime("%Y-%m-%d")
        print(f"\n[INFO] Processing day: {day_str}")

        resp, api_secs, api_err = self.fetch_day_with_retry(date_obj)
        if resp is None:
            self.failed_dates.append(day_str)
            self.day_stats.append({
                "date": day_str,
                "status": "API_FAIL",
                "fetched": 0,
                "inserted": 0,
                "api_secs": api_secs,
                "parse_secs": 0.0,
                "db_secs": 0.0,
                "error": api_err,
            })
            print(f"[DAY {day_str}] status=API_FAIL fetched=0 inserted=0 API={api_secs:.2f}s")
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In process_one_day Method:- \nAPI_FAIL for date ' + day_str + '\n' + str(api_err)
            )
            return

        if resp.status_code != 200:
            self.failed_dates.append(day_str)
            self.day_stats.append({
                "date": day_str,
                "status": f"API_{resp.status_code}",
                "fetched": 0,
                "inserted": 0,
                "api_secs": api_secs,
                "parse_secs": 0.0,
                "db_secs": 0.0,
                "error": api_err,
            })
            print(f"[DAY {day_str}] status=API_{resp.status_code} fetched=0 inserted=0 API={api_secs:.2f}s")
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In process_one_day Method:- \nAPI_' + str(resp.status_code) + ' for date ' + day_str + '\n' + str(api_err)
            )
            return

        data = resp.json()
        results = data.get("d", {}).get("results", [])
        fetched = len(results)

        rows, parse_secs, bad = self.transform_day_data(results, day_str)
        inserted = len(rows)

        ok, db_secs, db_err = self.load_day_jsonb(date_obj, rows)

        status = "OK" if ok else "DB_FAIL"
        if ok:
            self.success_dates.append(day_str)
        else:
            self.failed_dates.append(day_str)

        self.day_stats.append({
            "date": day_str,
            "status": status,
            "fetched": fetched,
            "inserted": inserted,
            "bad_rows": bad,
            "api_secs": api_secs,
            "parse_secs": parse_secs,
            "db_secs": db_secs,
            "error": db_err,
        })

        print(
            f"[DAY {day_str}] status={status} "
            f"fetched={fetched} inserted={inserted} bad={bad} "
            f"API={api_secs:.2f}s PARSE={parse_secs:.2f}s DB={db_secs:.2f}s"
        )

        if db_err:
            print(f"[DAY {day_str}] DB error: {db_err}")
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In process_one_day Method:- \nDB_FAIL for date ' + day_str + '\n' + str(db_err)
            )

    def refresh_upper_layers(self, proc):
        try:
            db = Database()
            db.connect()
            db.execute_stored_procedure(proc)
        except Exception as e:
            print(f"Couldn't refresh with sp {proc}, error: {e}")
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In refresh_upper_layers Method:- \nFailed stored procedure ' + str(proc) + '\n' + str(e)
            )
        finally:
            db.close()

    def run(self):
        overall_start = perf_counter()

        start_day_str = self.get_next_day()
        run_date_obj = datetime.strptime(start_day_str, "%Y%m%d")
        today_date = datetime.today().date()

        print(f"[INFO] Starting day-entry ETL from {run_date_obj.date()} to {today_date}")

        while run_date_obj.date() <= today_date:
            self.process_one_day(run_date_obj)
            run_date_obj = run_date_obj + timedelta(days=1)

        overall_end = perf_counter()
        overall_secs = overall_end - overall_start

        total_api = sum(x["api_secs"] for x in self.day_stats)
        total_parse = sum(x["parse_secs"] for x in self.day_stats)
        total_db = sum(x["db_secs"] for x in self.day_stats)

        print("\n================ DAY ENTRY ETL SUMMARY ================")
        print(f"Successful dates : {len(self.success_dates)}")
        print(f"Failed dates     : {len(self.failed_dates)}")
        print(f"Total API time   : {total_api:.2f}s")
        print(f"Total Parse time : {total_parse:.2f}s")
        print(f"Total DB time    : {total_db:.2f}s")
        print(f"Overall runtime  : {overall_secs:.2f}s")
        print("=======================================================\n")

        if self.success_dates:
            print("[INFO] Success dates:")
            print(", ".join(self.success_dates))

        if self.failed_dates:
            print("[WARN] Failed dates:")
            print(", ".join(self.failed_dates))
            email_notify.send_email(
                filename=current_file_path,
                message='[ERROR] In run Method:- \nFailed dates: ' + ", ".join(self.failed_dates)
            )

        print("[INFO] ETL job done. Sleeping for 10 seconds...")
        sleep(10)
        print("[INFO] Refreshing 'bi_gd_day_entry_rtg' table")
        self.refresh_upper_layers("bi_gd_sp_refresh_day_entry_rtg")

        print("[INFO] 'bi_gd_day_entry_rtg' table refreshed. Sleeping for 10 seconds...")
        sleep(10)
        print("[INFO] Refreshing 'bi_gd_day_entry_x' table")
        self.refresh_upper_layers("bi_gd_sp_refresh_day_entry_x")

        print("[INFO] 'bi_gd_day_entry_x' table refreshed. Sleeping for 10 seconds...")
        sleep(10)
        print("[INFO] Refreshing 'insert_sp_refresh_gd_miss_rec_age_visit_age' table")
        self.refresh_upper_layers("insert_sp_refresh_gd_miss_rec_age_visit_age")

        return {
            "success_dates": self.success_dates,
            "failed_dates": self.failed_dates,
            "day_stats": self.day_stats,
            "overall_runtime_secs": overall_secs,
        }


if __name__ == "__main__":
    etl = Extractor()
    try:
        etl.run()
    except Exception as e:
        email_notify.send_email(
            filename=current_file_path,
            message='[ERROR] In __main__ Block:- \n' + str(e)
        )
        raise
    finally:
        etl.close()


