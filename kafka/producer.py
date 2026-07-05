import json
import os
from kafka import KafkaProducer

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")

_producer = None

def get_producer():
    global _producer
    if _producer is None:
        _producer = KafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            retries=5,
            acks="all"
        )
    return _producer

def publier_mesure(mesure: dict):
    """Envoyer une mesure dans le topic meteo-brute."""
    producer = get_producer()
    producer.send(
        topic="meteo-brute",   
        key=mesure.get("ville", "unknown"),
        value=mesure
    )

def publier_alerte(ville: str, type_alerte: str, valeur: float):
    """Envoyer une alerte météo dans meteo-alertes."""
    producer = get_producer()
    producer.send(
        topic="meteo-alertes",
        key=ville,
        value={
            "ville"      : ville,
            "type"       : type_alerte,
            "valeur"     : valeur,
            "timestamp"  : str(__import__("datetime").datetime.now())
        }
    )
    print(f"🚨 Alerte {type_alerte} pour {ville} : {valeur}")

def fermer():
    global _producer
    if _producer:
        _producer.flush()
        _producer.close()
        _producer = None