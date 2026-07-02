import requests
import zipfile
import pandas as pd
import os
from io import BytesIO
from tqdm import tqdm

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH  = os.path.join(DATA_PATH, "villes_afrique.csv")

PAYS_AFRIQUE = [
    "DZ","AO","BJ","BW","BF","BI","CM","CV","CF","TD",
    "KM","CG","CD","CI","DJ","EG","GQ","ER","ET","GA",
    "GM","GH","GN","GW","KE","LS","LR","LY","MG","MW",
    "ML","MR","MU","MA","MZ","NA","NE","NG","RW","ST",
    "SN","SL","SO","ZA","SS","SD","SZ","TZ","TG","TN",
    "UG","ZM","ZW","EH"
]

def telecharger_villes_pays(code_pays):
    url = f"https://download.geonames.org/export/dump/{code_pays}.zip"
    try:
        r = requests.get(url, timeout=30)
        if r.status_code != 200:
            return []
        z = zipfile.ZipFile(BytesIO(r.content))
        with z.open(f"{code_pays}.txt") as f:
            cols = [
                "geonameid","nom","asciiname","alternatenames",
                "lat","lon","feature_class","feature_code",
                "country_code","cc2","admin1","admin2","admin3","admin4",
                "population","elevation","dem","timezone","modification_date"
            ]
            df = pd.read_csv(f, sep="\t", header=None, names=cols,
                             low_memory=False, on_bad_lines="skip")
            df = df[df["feature_class"] == "P"]
            df = df[df["population"] >= 5000]
            df = df[["nom","country_code","lat","lon","population"]].copy()
            df.columns = ["ville","pays","lat","lon","population"]
            return df.to_dict("records")
    except Exception as e:
        print(f"  ⚠️  {code_pays} : {e}")
        return []

def collecter_toutes_villes():
    os.makedirs(DATA_PATH, exist_ok=True)
    toutes = []

    print(f"Téléchargement des villes — {len(PAYS_AFRIQUE)} pays africains\n")

    for code in tqdm(PAYS_AFRIQUE, desc="Pays"):
        villes = telecharger_villes_pays(code)
        toutes.extend(villes)
        print(f"  ✅ {code} : {len(villes)} villes")

    df = pd.DataFrame(toutes)
    df = df.drop_duplicates(subset=["ville","pays"])
    df = df.sort_values(["pays","population"], ascending=[True, False])
    df.to_csv(CSV_PATH, index=False, encoding="utf-8")

    print(f"\n✅ Total : {len(df)} villes exportées")
    print(f"✅ Fichier : {CSV_PATH}")

    print("\n--- Top 10 pays par nombre de villes ---")
    print(df.groupby("pays").size().sort_values(ascending=False).head(10))
    return df

if __name__ == "__main__":
    collecter_toutes_villes()