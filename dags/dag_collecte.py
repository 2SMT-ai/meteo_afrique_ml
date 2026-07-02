import sys, os
sys.path.insert(0, "/home/serigne/ESPACE-TRAVAIL/Projet/data_engineering/meteo_afrique_ml")

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator
from datetime import datetime, timedelta

KAFKA_BROKER = "localhost:9092"

# ── Exactement les mêmes variables que open_meteo.py ──
VARIABLES = [
    "temperature_2m",
    "relativehumidity_2m",
    "windspeed_10m",
    "winddirection_10m",
    "surface_pressure",
    "precipitation",
    "shortwave_radiation"
]

# ── Tâche 1 : Collecter toutes les villes SN via Open-Meteo ──
def collecter_temps_reel(**context):
    import requests
    import json
    from kafka import KafkaProducer
    from database.connexion import get_connexion, liberer_connexion

    # Charger toutes les villes SN depuis PostgreSQL
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT id, nom, latitude, longitude, population
        FROM villes
        WHERE pays = 'SN'
        ORDER BY population DESC
    """)
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)

    villes = [
        {
            "id" : r[0], "nom": r[1],
            "lat": float(r[2]), "lon": float(r[3])
        }
        for r in rows
    ]
    print(f"✅ {len(villes)} villes sénégalaises chargées depuis PostgreSQL")

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        retries=3,
        acks="all"
    )

    succes = 0
    for ville in villes:
        try:
            # Même API que open_meteo.py mais endpoint forecast (temps réel)
            url = "https://api.open-meteo.com/v1/forecast"
            params = {
                "latitude" : ville["lat"],
                "longitude": ville["lon"],
                "current"  : ",".join(VARIABLES),
                "timezone" : "UTC"
            }

            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                data    = r.json()
                current = data.get("current", {})

                # Même structure que open_meteo.py
                mesure = {
                    "ville_id"      : ville["id"],
                    "ville"         : ville["nom"],
                    "pays"          : "SN",
                    "date_heure"    : current.get("time"),
                    "temperature"   : current.get("temperature_2m"),
                    "humidite"      : current.get("relativehumidity_2m"),
                    "vent_vitesse"  : current.get("windspeed_10m"),
                    "vent_direction": current.get("winddirection_10m"),
                    "pression"      : current.get("surface_pressure"),
                    "precipitation" : current.get("precipitation", 0.0),
                    "ensoleillement": current.get("shortwave_radiation", 0.0)
                }

                producer.send(
                    "meteo-brute",
                    key=ville["nom"],
                    value=mesure
                )
                print(f"  🇸🇳 ✅ {ville['nom']:<25} "
                      f"temp={mesure['temperature']}°C "
                      f"hum={mesure['humidite']}% "
                      f"vent={mesure['vent_vitesse']}m/s")
                succes += 1

            else:
                print(f"  ❌ {ville['nom']} : HTTP {r.status_code}")

        except Exception as e:
            print(f"  ❌ {ville['nom']} : {e}")

    producer.flush()
    producer.close()
    print(f"\n📊 {succes}/{len(villes)} villes publiées dans Kafka meteo-brute")

# ── Tâche 2 : Consumer Kafka → PostgreSQL ──
def inserer_depuis_kafka(**context):
    import json
    from kafka import KafkaConsumer, KafkaProducer
    from database.insertion import inserer_mesures_batch

    consumer = KafkaConsumer(
        "meteo-brute",
        bootstrap_servers=KAFKA_BROKER,
        group_id="airflow-consumer-group",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        consumer_timeout_ms=20000
    )

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        value_serializer=lambda v: json.dumps(v).encode("utf-8")
    )

    lignes = []
    for message in consumer:
        mesure = message.value
        if not mesure.get("temperature"):
            continue

        # Même structure que insertion.py
        lignes.append({
            "ville_id"      : mesure["ville_id"],
            "date_heure"    : mesure["date_heure"],
            "temperature"   : mesure["temperature"],
            "humidite"      : mesure["humidite"],
            "vent_vitesse"  : mesure["vent_vitesse"],
            "vent_direction": mesure["vent_direction"],
            "pression"      : mesure["pression"],
            "precipitation" : mesure["precipitation"],
            "ensoleillement": mesure["ensoleillement"]
        })

        # ── Alertes ──
        if mesure["temperature"] and mesure["temperature"] > 45:
            producer.send("meteo-alertes", value={
                "ville"    : mesure["ville"],
                "type"     : "CHALEUR_EXTREME",
                "valeur"   : mesure["temperature"],
                "timestamp": mesure["date_heure"]
            })
            print(f"🚨 ALERTE CHALEUR : {mesure['ville']} → {mesure['temperature']}°C")

        if mesure["vent_vitesse"] and mesure["vent_vitesse"] > 30:
            producer.send("meteo-alertes", value={
                "ville"    : mesure["ville"],
                "type"     : "VENT_FORT",
                "valeur"   : mesure["vent_vitesse"],
                "timestamp": mesure["date_heure"]
            })
            print(f"🚨 ALERTE VENT : {mesure['ville']} → {mesure['vent_vitesse']} m/s")

    if lignes:
        inserer_mesures_batch(lignes)
        print(f"✅ {len(lignes)} mesures insérées dans PostgreSQL")
        print(f"   Variables : temperature · humidite · vent_vitesse · "
              f"vent_direction · pression · precipitation · ensoleillement")
    else:
        print("ℹ️  Aucune nouvelle mesure à insérer")

    producer.flush()
    producer.close()
    consumer.close()

# ── Tâche 3 : Publier données validées dans meteo-propre ──
def publier_meteo_propre(**context):
    import json
    from kafka import KafkaConsumer, KafkaProducer

    consumer = KafkaConsumer(
        "meteo-brute",
        bootstrap_servers=KAFKA_BROKER,
        group_id="propre-publisher-group",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="latest",
        consumer_timeout_ms=5000
    )

    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKER,
        value_serializer=lambda v: json.dumps(v).encode("utf-8")
    )

    nb = 0
    for message in consumer:
        mesure = message.value

        # Validation identique au nettoyage de open_meteo.py
        if (mesure.get("temperature") is not None and
            5   <= mesure["temperature"]    <= 50  and
            mesure.get("humidite") is not None and
            0   <= mesure["humidite"]       <= 100 and
            mesure.get("vent_vitesse") is not None and
            mesure["vent_vitesse"]          >= 0   and
            mesure.get("pression") is not None and
            870 <= mesure["pression"]       <= 1084):

            producer.send("meteo-propre", value=mesure)
            nb += 1

    producer.flush()
    producer.close()
    consumer.close()
    print(f"✅ {nb} mesures validées publiées dans meteo-propre")

# ── Définition du DAG ──
default_args = {
    "owner"           : "serigne",
    "retries"         : 2,
    "retry_delay"     : timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="pipeline_meteo_senegal",
    default_args=default_args,
    description="Collecte temps réel — 116 villes SN · 7 variables · Kafka → PostgreSQL",
    schedule="@hourly",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["meteo", "senegal", "kafka", "open-meteo"]
) as dag:

    t1 = PythonOperator(
        task_id="collecter_temps_reel",
        python_callable=collecter_temps_reel,
    )

    t2 = PythonOperator(
        task_id="inserer_depuis_kafka",
        python_callable=inserer_depuis_kafka,
    )

    t3 = PythonOperator(
        task_id="publier_meteo_propre",
        python_callable=publier_meteo_propre,
    )

    t1 >> t2 >> t3