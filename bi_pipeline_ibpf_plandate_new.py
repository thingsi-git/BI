import os
import sys
import time
from datetime import date, datetime, timedelta

import requests
import psycopg2
from psycopg2.extras import execute_values
from requests.auth import HTTPBasicAuth

API_URL = "https://ibg-btp-prd-ibg-btp-prd-dashboard.cfapps.ap11.hana.ondemand.com/DashBoard/IBPF_PlanReportSet"
API_USER = os.environ.get("IBPF_API_USER", "10017716@abisexport.com")
API_PASS = os.environ.get("IBPF_API_PASS", "Reset@123")

START_DATE = date(2026, 12, 1)
LOOKBACK_DAYS = 3

SUSPECT_SERVER_LIMIT = 500

RETRIES = 3
LOCK_KEY = 90210011

DB = {
    "host": os.environ.get("IBPF_DB_HOST", "127.0.0.1"),
    "database": os.environ.get("IBPF_DB_NAME", "ibg_naruto"),
    "user": os.environ.get("IBPF_DB_USER", "postgres"),
    "password": os.environ.get("IBPF_DB_PASSWORD", "Nmnv@12021976"),
    "port": int(os.environ.get("IBPF_DB_PORT", 5432))
}

TABLE = "public.bi_ir_ibpf_plandate"


COLUMNS = [
    ("Plandate", "plandate", "d"),
    ("Branch", "branch", "s"),
    ("Lgort", "lgort", "s"),
    ("Hplant", "hplant", "s"),
    ("PlanStatus", "plan_status", "s"),
    ("HatchDate", "hatch_date", "d"),
    ("Charg", "charg", "s"),
    ("Partner", "partner", "s"),
    ("Zregion", "zregion", "s"),
    ("IbpfPlanQty", "ibpf_plan_qty", "n"),
    ("ChicksCapacity", "chicks_capacity", "n"),
    ("Ibpf", "ibpf", "s"),
    ("IbpfRejectKey", "ibpf_reject_key", "s"),
    ("IbpfRemark", "ibpf_remark", "s"),
    ("HetchQty", "hetch_qty", "n"),
    ("NextScheduleOn", "next_schedule_on", "d"),
    ("Reject", "reject", "s"),
    ("Erdat", "erdat", "d"),
    ("Erzet", "erzet", "t"),
    ("Ernam", "ernam", "s"),
    ("Aedat", "aedat", "d"),
    ("Aezet", "aezet", "t"),
    ("Aenam", "aenam", "s"),
    ("RejectedOn", "rejected_on", "d"),
    ("RejectedAt", "rejected_at", "t"),
    ("RejectedBy", "rejected_by", "s"),
    ("EcShed", "ec_shed", "s"),
    ("B1Qty", "b1_qty", "n"),
    ("Feed1Date", "feed1_date", "d"),
    ("B2Qty", "b2_qty", "n"),
    ("Feed2Date", "feed2_date", "d"),
    ("B3Qty", "b3_qty", "n"),
    ("Feed3Date", "feed3_date", "d"),
    ("B4Qty", "b4_qty", "n"),
    ("Feed4Date", "feed4_date", "d"),
    ("Grade", "grade", "s"),
    ("FarmerAcceptance", "farmer_acceptance", "s"),
    ("IbpfPlannedQty", "ibpf_planned_qty", "n"),
    ("IbpfPriority", "ibpf_priority", "s"),
    ("BoxSize", "box_size", "i"),
    ("BoxQty", "box_qty", "i"),
    ("LineType", "line_type", "i"),
    ("FarmerErdat", "farmer_erdat", "d"),
    ("FarmerErzet", "farmer_erzet", "t"),
    ("Notification", "notification", "i"),
    ("ZoneCode", "zone_code", "s"),
    ("ZoneText", "zone_text", "s"),
    ("RegionText", "region_text", "s"),
    ("BranchText", "branch_text", "s"),
    ("BICluster", "bi_cluster", "s"),
    ("ZRegionCLuster", "zregion_cluster", "s"),
    ("EntryType", "entry_type", "s")
]

DB_COLS = [col[1] for col in COLUMNS]


def conv(value, data_type):

    if value is None:
        return None

    value = str(value).strip()

    if value == "":
        return None

    if data_type == "s":
        return value

    if data_type == "d":
        if value == "00000000":
            return None
        return datetime.strptime(value, "%Y%m%d").date()

    if data_type == "t":
        if value == "000000":
            return None
        return datetime.strptime(value.zfill(6), "%H%M%S").time()

    if data_type == "n":
        return float(value)

    if data_type == "i":
        return int(float(value))

    return value


def to_row(record):

    return tuple(
        conv(record.get(api_key), data_type)
        for api_key, _, data_type in COLUMNS
    )


def extract_page(body):

    total = None

    if isinstance(body, dict) and "d" in body:
        data = body["d"]
        if isinstance(data, dict):
            if data.get("__count") is not None:
                total = int(data["__count"])
            return data.get("results", []), total
        return data, total

    if isinstance(body, dict) and "value" in body:
        if body.get("@odata.count") is not None:
            total = int(body["@odata.count"])
        return body["value"], total

    if isinstance(body, list):
        return body, total

    raise ValueError("Unexpected API response format")


def api_get(session, params):

    last_error = None

    for attempt in range(1, RETRIES + 1):

        try:

            response = session.get(
                API_URL,
                params=params,
                timeout=(15, 600)
            )

            response.raise_for_status()

            return response.json()

        except (requests.RequestException, ValueError) as e:

            last_error = e

            print(f"   API error (attempt {attempt}/{RETRIES}): {e}")

            if attempt < RETRIES:
                time.sleep(5 * attempt)

    raise RuntimeError(f"API failed after {RETRIES} attempts: {last_error}")


def fetch_day(session, day):

    params = {
        "$format": "json",
        "$filter": f"Plandate eq '{day.strftime('%Y%m%d')}'",
        "$inlinecount": "allpages"
    }

    records, expected = extract_page(api_get(session, params))

    if expected is not None:

        if len(records) != expected:
            raise RuntimeError(
                f"{day}: API count={expected} but only {len(records)} rows received. "
                f"The server is limiting the response, this day was not inserted."
            )

    else:

        if len(records) == SUSPECT_SERVER_LIMIT:
            raise RuntimeError(
                f"{day}: API returned exactly {SUSPECT_SERVER_LIMIT} rows and no total "
                f"count, the data may be truncated. This day was not inserted."
            )

    return records, expected


def load_day(conn, insert_sql, day, records):

    with conn.cursor() as cur:

        cur.execute(
            f"DELETE FROM {TABLE} WHERE plandate = %s",
            (day,)
        )

        deleted = cur.rowcount

        rows = [to_row(record) for record in records]

        execute_values(
            cur,
            insert_sql,
            rows,
            page_size=len(rows)
        )

        cur.execute(
            f"SELECT COUNT(*) FROM {TABLE} WHERE plandate = %s",
            (day,)
        )

        db_count = cur.fetchone()[0]

    if db_count != len(records):
        raise RuntimeError(
            f"{day}: DB count {db_count} != fetched {len(records)}"
        )

    conn.commit()

    return deleted, len(rows)


def main():

    session = requests.Session()

    session.auth = HTTPBasicAuth(
        API_USER,
        API_PASS
    )

    session.headers.update({
        "Accept": "application/json"
    })

    conn = psycopg2.connect(**DB)

    total_fetched = 0
    total_deleted = 0
    total_inserted = 0
    total_failed = 0
    exit_code = 0

    try:

        with conn.cursor() as cur:

            cur.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_KEY,))

            if not cur.fetchone()[0]:
                print("Another pipeline instance is already running, exiting")
                conn.rollback()
                return 0

        today = date.today()

        with conn.cursor() as cur:

            cur.execute(f"SELECT MAX(plandate) FROM {TABLE}")

            last_day = cur.fetchone()[0]

        conn.commit()

        from_date = (
            max(last_day - timedelta(days=LOOKBACK_DAYS), START_DATE)
            if last_day
            else START_DATE
        )

        if from_date > today:
            print("No data available for the selected date range")
            return 0

        print(f"Range: {from_date} to {today}")

        insert_sql = f"""
            INSERT INTO {TABLE}
            ({', '.join(DB_COLS)})
            VALUES %s
        """

        day = from_date

        while day <= today:

            fetched = 0
            deleted = 0
            inserted = 0
            failed = 0
            error = None

            try:

                records, expected = fetch_day(session, day)

                fetched = len(records)

                if records:
                    deleted, inserted = load_day(
                        conn,
                        insert_sql,
                        day,
                        records
                    )

            except Exception as e:

                conn.rollback()

                deleted = 0
                inserted = 0
                failed = fetched
                error = e
                exit_code = 1

            total_fetched += fetched
            total_deleted += deleted
            total_inserted += inserted
            total_failed += failed

            line = (
                f"{day} | fetched={fetched} | deleted={deleted} | "
                f"inserted={inserted} | failed={failed}"
            )

            if error is not None:
                line += f" | ERROR: {error}"

            print(line)

            if error is not None:
                break

            day += timedelta(days=1)

        print(
            f"TOTAL | fetched={total_fetched} | deleted={total_deleted} | "
            f"inserted={total_inserted} | failed={total_failed}"
        )

    finally:

        try:
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s)", (LOCK_KEY,))
            conn.commit()
        except Exception:
            pass

        session.close()
        conn.close()

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
