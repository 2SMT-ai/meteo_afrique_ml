import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd
import numpy as np
import joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from ml.feature_engineering import charger_donnees, creer_features, preparer_train_test

MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODELS_DIR, exist_ok=True)

def entrainer_random_forest(target: str, df: pd.DataFrame = None):
    """Entraîner un modèle Random Forest pour une cible donnée."""

    print(f"\n=== Random Forest — {target} ===")

    # Charger et préparer les données
    if df is None:
        df = charger_donnees(limit=200000)
        df = creer_features(df)

    X_train, X_test, y_train, y_test, scaler, features = preparer_train_test(df, target)

    # ── Entraînement ──
    print(f"Entraînement en cours...")
    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=15,
        min_samples_split=5,
        min_samples_leaf=2,
        n_jobs=-1,
        random_state=42
    )
    model.fit(X_train, y_train)

    # ── Évaluation ──
    y_pred = model.predict(X_test)
    mae    = mean_absolute_error(y_test, y_pred)
    rmse   = np.sqrt(mean_squared_error(y_test, y_pred))
    r2     = r2_score(y_test, y_pred)

    print(f"✅ MAE  : {mae:.3f}")
    print(f"✅ RMSE : {rmse:.3f}")
    print(f"✅ R²   : {r2:.3f}")

    # ── Sauvegarder ──
    joblib.dump(model,   os.path.join(MODELS_DIR, f"rf_{target}.pkl"))
    joblib.dump(scaler,  os.path.join(MODELS_DIR, f"scaler_{target}.pkl"))
    joblib.dump(features,os.path.join(MODELS_DIR, f"features_{target}.pkl"))
    print(f"✅ Modèle sauvegardé → models/rf_{target}.pkl")

    return model, scaler, features, {"mae": mae, "rmse": rmse, "r2": r2}

if __name__ == "__main__":
    print("=== Entraînement Random Forest — Sénégal ===\n")

    # Charger les données une seule fois
    df = charger_donnees(limit=200000)
    df = creer_features(df)

    resultats = {}

    # Entraîner pour chaque horizon J+1 à J+7
    for h in [24, 48, 72, 96, 120, 144, 168]:
        for var in ["temp", "hum", "vent"]:
            target = f"target_{var}_{h}h"
            _, _, _, metrics = entrainer_random_forest(target, df)
            resultats[target] = metrics

    # ── Résumé ──
    print("\n=== RÉSUMÉ DES PERFORMANCES ===\n")
    print(f"{'Cible':<25} {'MAE':>8} {'RMSE':>8} {'R²':>8}")
    print("-" * 55)
    for target, m in resultats.items():
        print(f"{target:<25} {m['mae']:>8.3f} {m['rmse']:>8.3f} {m['r2']:>8.3f}")