import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
import numpy as np
from database.connexion import get_connexion, liberer_connexion

def charger_donnees(ville: str = None, limit: int = 500000):
    """Charger les données depuis PostgreSQL."""
    conn = get_connexion()
    cur  = conn.cursor()

    filtre_ville = "AND v.nom = %s" if ville else ""
    params = (ville, limit) if ville else (limit,)

    cur.execute(f"""
        SELECT
            v.nom           as ville,
            v.latitude      as lat,
            v.longitude     as lon,
            m.date_heure,
            m.temperature,
            m.humidite,
            m.vent_vitesse,
            m.vent_direction,
            m.pression,
            m.precipitation,
            m.ensoleillement
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        WHERE v.pays = 'SN'
        {filtre_ville}
        ORDER BY v.nom, m.date_heure
        LIMIT %s
    """, params)

    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)

    df = pd.DataFrame(rows, columns=[
        "ville", "lat", "lon", "date_heure",
        "temperature", "humidite", "vent_vitesse",
        "vent_direction", "pression", "precipitation", "ensoleillement"
    ])

    print(f"✅ {len(df):,} lignes chargées · {df['ville'].nunique()} villes")
    return df

def creer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Créer les features pour le modèle ML."""
    df = df.copy()

    # ── 1. Conversion date ──
    df["date_heure"] = pd.to_datetime(df["date_heure"])
    df = df.sort_values(["ville", "date_heure"])

    # ── 2. Features temporelles ──
    df["heure"]      = df["date_heure"].dt.hour
    df["jour"]       = df["date_heure"].dt.day
    df["mois"]       = df["date_heure"].dt.month
    df["annee"]      = df["date_heure"].dt.year
    df["jour_semaine"] = df["date_heure"].dt.dayofweek
    df["jour_annee"] = df["date_heure"].dt.dayofyear

    # ── 3. Encodage cyclique (heure, mois) ──
    df["heure_sin"]  = np.sin(2 * np.pi * df["heure"] / 24)
    df["heure_cos"]  = np.cos(2 * np.pi * df["heure"] / 24)
    df["mois_sin"]   = np.sin(2 * np.pi * df["mois"] / 12)
    df["mois_cos"]   = np.cos(2 * np.pi * df["mois"] / 12)

    # ── 4. Saison sénégalaise ──
    def get_saison(mois):
        if mois in [7, 8, 9, 10]:    return 0  # Hivernage
        elif mois in [11, 12, 1, 2]: return 1  # Saison fraîche
        else:                         return 2  # Saison chaude

    df["saison"] = df["mois"].apply(get_saison)

    # ── 5. Jour/Nuit ──
    df["est_jour"] = ((df["heure"] >= 6) & (df["heure"] <= 18)).astype(int)

    # ── 6. Features de lag (valeurs passées) ──
    for var in ["temperature", "humidite", "vent_vitesse", "precipitation"]:
        df[f"{var}_lag1"]  = df.groupby("ville")[var].shift(1)   # J-1h
        df[f"{var}_lag6"]  = df.groupby("ville")[var].shift(6)   # J-6h
        df[f"{var}_lag24"] = df.groupby("ville")[var].shift(24)  # J-24h
        df[f"{var}_lag168"]= df.groupby("ville")[var].shift(168) # J-7j

    # ── 7. Moyennes mobiles ──
    for var in ["temperature", "humidite"]:
        df[f"{var}_moy_24h"]  = df.groupby("ville")[var].transform(
            lambda x: x.rolling(24, min_periods=1).mean())
        df[f"{var}_moy_168h"] = df.groupby("ville")[var].transform(
            lambda x: x.rolling(168, min_periods=1).mean())

    # ── 8. Cibles (ce qu'on veut prédire — J+24h à J+168h) ──
    for h in [24, 48, 72, 96, 120, 144, 168]:
        df[f"target_temp_{h}h"]  = df.groupby("ville")["temperature"].shift(-h)
        df[f"target_hum_{h}h"]   = df.groupby("ville")["humidite"].shift(-h)
        df[f"target_vent_{h}h"]  = df.groupby("ville")["vent_vitesse"].shift(-h)

    # ── 9. Supprimer les NaN ──
    df = df.dropna()

    print(f"✅ Features créées : {len(df.columns)} colonnes · {len(df):,} lignes")
    return df

def preparer_train_test(df: pd.DataFrame, target: str, test_size: float = 0.2):
    """Préparer les données pour l'entraînement."""
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler

    # Features à utiliser
    features = [
        "lat", "lon",
        "heure_sin", "heure_cos", "mois_sin", "mois_cos",
        "saison", "est_jour", "jour_annee",
        "temperature", "humidite", "vent_vitesse",
        "vent_direction", "pression", "precipitation", "ensoleillement",
        "temperature_lag1", "temperature_lag6", "temperature_lag24",
        "humidite_lag1", "humidite_lag6", "humidite_lag24",
        "vent_vitesse_lag1", "vent_vitesse_lag24",
        "temperature_moy_24h", "temperature_moy_168h",
        "humidite_moy_24h", "humidite_moy_168h"
    ]

    # Garder uniquement les features disponibles
    features = [f for f in features if f in df.columns]

    X = df[features]
    y = df[target]

    # Split temporel (pas aléatoire pour les séries temporelles)
    split_idx = int(len(df) * (1 - test_size))
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    # Normalisation
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled  = scaler.transform(X_test)

    print(f"✅ Train : {len(X_train):,} lignes · Test : {len(X_test):,} lignes")
    print(f"✅ Features : {len(features)}")

    return X_train_scaled, X_test_scaled, y_train, y_test, scaler, features

if __name__ == "__main__":
    print("=== Feature Engineering ===\n")
    df = charger_donnees(limit=100000)
    df = creer_features(df)
    print(f"\nAperçu des features :")
    print(df.head(3).to_string())
    print(f"\nColonnes : {list(df.columns)}")