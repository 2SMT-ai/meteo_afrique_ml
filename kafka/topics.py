from kafka.admin import KafkaAdminClient, NewTopic
import os

KAFKA_BROKER = os.getenv("KAFKA_BROKER", "localhost:9092")

TOPICS = [
    NewTopic(name="meteo-brute",   num_partitions=3, replication_factor=1),
    NewTopic(name="meteo-propre",  num_partitions=3, replication_factor=1),
    NewTopic(name="meteo-alertes", num_partitions=1, replication_factor=1),
]

def creer_topics():
    client = KafkaAdminClient(bootstrap_servers=KAFKA_BROKER)
    try:
        client.create_topics(TOPICS, validate_only=False)
        print("✅ Topics créés : meteo-brute · meteo-propre · meteo-alertes")
    except Exception as e:
        print(f"ℹ️  Topics déjà existants : {e}")
    finally:
        client.close()

if __name__ == "__main__":
    creer_topics()