import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import json
from kafka import KafkaConsumer
from database.insertion import inserer_mesures_batch
from collecte.nettoyage import nettoyer_mesures

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")
BATCH_SIZE   = 1000

def demarrer_consumer():
    consumer = KafkaConsumer(
        "meteo-brute",
        bootstrap_servers=KAFKA_BROKER,
        group_id="meteo-consumer-group",
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
    )

    print("✅ Consumer démarré — écoute sur meteo-brute...")
    batch = []

    for message in consumer:
        mesure = message.value
        batch.append(mesure)

        # Insérer par batch de 1000
        if len(batch) >= BATCH_SIZE:
            lignes_propres = nettoyer_mesures(batch)
            inserer_mesures_batch(lignes_propres)
            print(f"✅ {len(lignes_propres):,} mesures insérées dans PostgreSQL")

            # Vérifier alertes
            for m in lignes_propres:
                if m.get("temperature") and m["temperature"] > 45:
                    from kafka.producer import publier_alerte
                    publier_alerte(m["ville"], "CHALEUR_EXTREME", m["temperature"])

            batch = []

if __name__ == "__main__":
    demarrer_consumer()