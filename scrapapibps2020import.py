import requests
import pandas as pd
import re
import mysql.connector
from time import sleep

API_KEY = "" #isi_API_KEY
YEAR = "2020"
BASE_URL = "https://webapi.bps.go.id/v1/api/dataexim/"

# ======================
# RESUME POINT
# ======================
START_FROM_HS = "01013010"
# contoh:
# START_FROM_HS = "01012900"

# ======================
# DB CONFIG UNTUK MENYIMPAN DATA HASIL SCRAPING
# ======================
db = mysql.connector.connect(
    host="",
    user="",
    password="",
    database=""
)
cursor = db.cursor()

# ======================
# LOAD HS CODE
# ======================
df_hs = pd.read_excel(
    r"C:\Users\Tegar Oktavianto\Documents\Magang\hscode_clean_BPS.xlsx",
    dtype=str
)

hs_codes = df_hs["hs_code"].dropna().str.strip().tolist()

# ======================
# RESUME LOGIC
# ======================
if START_FROM_HS:
    if START_FROM_HS in hs_codes:
        start_index = hs_codes.index(START_FROM_HS)
        hs_codes = hs_codes[start_index:]
        print(f"▶ Resume dari HS {START_FROM_HS}")
    else:
        print("⚠ HS tidak ditemukan di Excel, mulai dari awal")

print(f"TOTAL HS AKAN DIPROSES: {len(hs_codes)}")

# ======================
# BATCHING
# ======================
def chunks(lst, size=15):
    for i in range(0, len(lst), size):
        yield lst[i:i+size]

# ======================
# HELPERS
# ======================
def extract_number(text):
    m = re.search(r"\[(\d+)\]", str(text))
    return m.group(1) if m else None

def get_alpha3(country_name):
    sql = """
        SELECT Kode_Alpha3 
        FROM tbnegara 
        WHERE UPPER(Negara_ENG)=UPPER(%s)
        LIMIT 1
    """
    cursor.execute(sql, (country_name,))
    row = cursor.fetchone()
    return row[0] if row else None

# ======================
# LOOP EXPORT BULANAN
# ======================
for batch in chunks(hs_codes, 15):
    kodehs_str = ";".join(batch)

    params = {
        "sumber": 2,
        "periode": 1,
        "kodehs": kodehs_str,
        "jenishs": 2,
        "tahun": YEAR,
        "key": API_KEY
    }

    try:
        r = requests.get(BASE_URL, params=params, timeout=30)
        r.raise_for_status()
        rows = r.json().get("data", [])

        for row in rows:

            bulan = extract_number(row["bulan"])
            hscode = extract_number(row["kodehs"])

            negara_raw = row["ctr"]
            alpha3_partner = get_alpha3(negara_raw)

            nilai = row.get("value", 0)
            berat_bersih = row.get("netweight", 0)
            pelabuhan = row.get("pod")

            insert_sql = """
                INSERT INTO tbtrade (
                    Kode_Alpha3_Reporter,
                    Kode_Alpha3_Partner,
                    NamaNegara_Raw,
                    Bulan,
                    Tahun,
                    HSCode,
                    Berat_Bersih,
                    Nilai,
                    Status,
                    KodeSumber,
                    Pelabuhan
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """

            cursor.execute(insert_sql, (
                "IDN",
                alpha3_partner,
                None if alpha3_partner else negara_raw,
                bulan,
                YEAR,
                hscode,
                berat_bersih,
                nilai,
                "Import",
                1,
                pelabuhan
            ))

        db.commit()
        print(f"✅ OK batch {batch[0]} - {batch[-1]} | rows {len(rows)}")

    except Exception as e:
        print("❌ ERROR:", e)

    sleep(0.3)

print("\n🎉 SELESAI INSERT DB")
