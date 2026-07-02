import sys
import os
import asyncio
import aiohttp
import json
from datetime import datetime, timedelta
from kafka.producer import publier_mesure, fermer

# --- GESTION DES CHEMINS ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    from database.insertion import inserer_mesures_batch
    from database.connexion import get_connexion, liberer_connexion
except ModuleNotFoundError:
    print(f"❌ Erreur : Module 'database' introuvable.")
    sys.exit(1)

# --- CONFIGURATION ---
DATA_PATH  = os.path.join(BASE_DIR, "data")
CHECKPOINT = os.path.join(DATA_PATH, "checkpoint.json")

DATE_DEBUT = "2000-01-01"
DATE_FIN   = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")

# --- PARAMÈTRES DE SÉCURITÉ ---
NB_PARALLEL          = 1
LIMIT_PAR_JOUR       = 900
PAUSE_ENTRE_VILLES   = 10

# --- HIÉRARCHIE DES PRIORITÉS ---
PAYS_SENEGAL = ["SN"]

PAYS_AFRIQUE_OUEST = [
    "ML", "GN", "GW", "GM", "CI", "GH", "TG",
    "BJ", "NG", "NE", "BF", "LR", "SL", "CV", "MR"
]

VARIABLES = [
    "temperature_2m", "relativehumidity_2m", "windspeed_10m",
    "winddirection_10m", "surface_pressure", "precipitation",
    "shortwave_radiation"
]

# --- FONCTIONS UTILITAIRES ---
def charger_checkpoint():
    if os.path.exists(CHECKPOINT):
        try:
            with open(CHECKPOINT, "r") as f:
                return json.load(f).get("villes_traitees", [])
        except:
            return []
    return []

def sauvegarder_checkpoint(villes_traitees):
    os.makedirs(DATA_PATH, exist_ok=True)
    with open(CHECKPOINT, "w") as f:
        json.dump({"villes_traitees": villes_traitees}, f)

def get_priorite(pays):
    """
    0 = Sénégal (Cible prioritaire)
    1 = Afrique de l'Ouest
    2 = Reste de l'Afrique
    """
    if pays in PAYS_SENEGAL:
        return 0
    elif pays in PAYS_AFRIQUE_OUEST:
        return 1
    return 2

def charger_villes():
    """Charge les villes depuis PostgreSQL triées par priorité (SN > AOF > REST)."""
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT id, nom, pays, latitude, longitude
        FROM villes
        ORDER BY id
    """)
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)

    villes = [
        {
            "id"      : r[0],
            "nom"     : r[1],
            "pays"    : r[2],
            "lat"     : float(r[3]),
            "lon"     : float(r[4]),
            "priorite": get_priorite(r[2])
        }
        for r in rows
    ]

    # Tri : Sénégal d'abord, puis Ouest, puis reste
    villes.sort(key=lambda v: (v["priorite"], v["id"]))

    # Statistiques d'affichage
    sn    = [v for v in villes if v["priorite"] == 0]
    ouest = [v for v in villes if v["priorite"] == 1]
    reste = [v for v in villes if v["priorite"] == 2]
    
    print(f"\n--- Répartition de la base ---")
    print(f"   SÉNÉGAL           : {len(sn):,} villes")
    print(f"   AFRIQUE DE L'OUEST : {len(ouest):,} villes")
    print(f"   RESTE AFRIQUE     : {len(reste):,} villes")
    print(f"   TOTAL BASE        : {len(villes):,} villes")

    return villes

# --- COLLECTE ---
async def collecter_ville(session, ville, semaphore):
    async with semaphore:
        url = "https://archive-api.open-meteo.com/v1/archive"
        params = {
            "latitude"  : ville["lat"],
            "longitude" : ville["lon"],
            "start_date": DATE_DEBUT,
            "end_date"  : DATE_FIN,
            "hourly"    : ",".join(VARIABLES),
            "timezone"  : "UTC"
        }

        for tentative in range(3):
            try:
                async with session.get(
                    url, params=params,
                    timeout=aiohttp.ClientTimeout(total=300)
                ) as r:

                    if r.status == 429:
                        wait = 60 * (tentative + 1)
                        print(f"🚫 Rate limit (Attente {wait}s...)")
                        await asyncio.sleep(wait)
                        continue

                    if r.status != 200:
                        print(f"❌ Erreur {r.status} pour {ville['nom']}")
                        return None

                    data  = await r.json()
                    h     = data.get("hourly", {})
                    times = h.get("time", [])
                    if not times: return None

                    lignes = [
                        {
                            "ville_id"      : ville["id"],
                            "date_heure"    : times[i],
                            "temperature"   : h.get("temperature_2m")[i],
                            "humidite"      : h.get("relativehumidity_2m")[i],
                            "vent_vitesse"  : h.get("windspeed_10m")[i],
                            "vent_direction": h.get("winddirection_10m")[i],
                            "pression"      : h.get("surface_pressure")[i],
                            "precipitation" : h.get("precipitation")[i],
                            "ensoleillement": h.get("shortwave_radiation")[i],
                        }
                        for i in range(len(times))
                    ]

                    inserer_mesures_batch(lignes)

                    # Label de région pour le log
                    if ville["priorite"] == 0: region = "🇸 SN "
                    elif ville["priorite"] == 1: region = " OUE"
                    else: region = "🌐 AFR"

                    print(f"  {region} ✅ {ville['nom']:<25} {len(lignes):>7} lignes insérées")
                    return ville["nom"]

            except Exception as e:
                print(f"  ⚠️ {ville['nom']} : {e}")
                await asyncio.sleep(10)

        return None

# --- PIPELINE ---
async def pipeline():
    villes          = charger_villes()
    villes_traitees = charger_checkpoint()
    villes_a_faire  = [v for v in villes if v["nom"] not in villes_traitees]

    # Comptage des restants
    sn_reste    = [v for v in villes_a_faire if v["priorite"] == 0]
    ouest_reste = [v for v in villes_a_faire if v["priorite"] == 1]

    print(f"\n=== ÉTAT DE LA COLLECTE ===")
    print(f"📍 Sénégal restant         : {len(sn_reste):,} villes")
    print(f"📍 Afrique Ouest restant   : {len(ouest_reste):,} villes")
    print(f"🎯 Objectif de la session  : {min(LIMIT_PAR_JOUR, len(villes_a_faire)):,} villes\n")

    semaphore = asyncio.Semaphore(NB_PARALLEL)
    compteur  = 0

    async with aiohttp.ClientSession() as session:
        for v in villes_a_faire:
            if compteur >= LIMIT_PAR_JOUR:
                print(f"\n✨ Quota journalier atteint ({LIMIT_PAR_JOUR}).")
                break

            # Détection du changement de phase pour les logs
            if compteur > 0:
                prev_p = villes_a_faire[compteur-1]["priorite"]
                if v["priorite"] == 1 and prev_p == 0:
                    print("\n--- ✅ SÉNÉGAL TERMINÉ | Passage à l'Afrique de l'Ouest ---\n")
                elif v["priorite"] == 2 and prev_p == 1:
                    print("\n--- ✅ AFRIQUE DE L'OUEST TERMINÉE | Passage au reste ---\n")

            res = await collecter_ville(session, v, semaphore)

            if res:
                villes_traitees.append(res)
                sauvegarder_checkpoint(villes_traitees)
                compteur += 1

            await asyncio.sleep(PAUSE_ENTRE_VILLES)

    print(f"\n{'='*50}")
    print(f"💾 Total villes en base : {len(villes_traitees):,} / {len(villes):,}")
    print(f"📈 Progression globale  : {round(len(villes_traitees)/len(villes)*100, 2)}%")

if __name__ == "__main__":
    try:
        asyncio.run(pipeline())
    except KeyboardInterrupt:
        print("\n🛑 Pause. Les données déjà collectées sont sauvegardées.")