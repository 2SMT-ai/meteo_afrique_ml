import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
from psycopg2.extras import execute_values
from database.connexion import get_connexion, liberer_connexion

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data")
CSV_PATH  = os.path.join(DATA_PATH, "villes_afrique.csv")

def inserer_villes():
    df = pd.read_csv(CSV_PATH)

    # Nettoyer les codes pays — garder uniquement 2 caractères
    df["pays"] = df["pays"].astype(str).str.strip().str[:2]
    df = df[df["pays"].str.len() == 2]

    # Nettoyer les noms de villes trop longs
    df["ville"] = df["ville"].astype(str).str.strip().str[:100]

    conn = get_connexion()
    cur  = conn.cursor()

    donnees = [
        (row["ville"], row["pays"], row["lat"], row["lon"], int(row["population"]))
        for _, row in df.iterrows()
    ]

    execute_values(cur, """
        INSERT INTO villes (nom, pays, latitude, longitude, population)
        VALUES %s
        ON CONFLICT (nom) DO NOTHING
    """, donnees)

    conn.commit()
    nb = cur.rowcount
    cur.close()
    liberer_connexion(conn)
    print(f"✅ {nb} villes insérées dans PostgreSQL")

def inserer_mesures_batch(lignes):
    if not lignes:
        return
    conn = get_connexion()
    cur  = conn.cursor()
    execute_values(cur, """
        INSERT INTO mesures_historiques (
            ville_id, date_heure, temperature, humidite,
            vent_vitesse, vent_direction, pression,
            precipitation, ensoleillement
        ) VALUES %s
    """, [
        (
            l["ville_id"],    l["date_heure"],
            l["temperature"], l["humidite"],
            l["vent_vitesse"],l["vent_direction"],
            l["pression"],    l["precipitation"],
            l["ensoleillement"]
        )
        for l in lignes
    ])
    conn.commit()
    nb = cur.rowcount
    cur.close()
    liberer_connexion(conn)
    return nb

def get_ville_id(nom):
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("SELECT id FROM villes WHERE nom = %s", (nom,))
    row = cur.fetchone()
    cur.close()
    liberer_connexion(conn)
    return row[0] if row else None

def stats():
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM villes")
    nb_villes = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM mesures_historiques")
    nb_mesures = cur.fetchone()[0]
    cur.close()
    liberer_connexion(conn)
    print(f"\n--- Stats PostgreSQL ---")
    print(f"Villes    : {nb_villes:,}")
    print(f"Mesures   : {nb_mesures:,}")

if __name__ == "__main__":
    inserer_villes()
    stats()