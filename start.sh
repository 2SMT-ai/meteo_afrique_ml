#!/bin/bash

echo "🚀 Démarrage de MeteoSenegal ML..."
echo ""

# ── 1. PostgreSQL ──
echo "1️⃣  Démarrage PostgreSQL..."
sudo pg_ctlcluster 16 main start
sleep 3
echo "✅ PostgreSQL démarré"
echo ""

# ── 2. Activer le venv ──
echo "2️⃣  Activation du venv..."
source /home/serigne/ESPACE-TRAVAIL/Projet/data_engineering/meteo_afrique_ml/venv/bin/activate
echo "✅ Venv activé"
echo ""

# ── 3. Docker (Kafka + Kafka UI + Flask) ──
echo "3️⃣  Démarrage Docker..."
cd /home/serigne/ESPACE-TRAVAIL/Projet/data_engineering/meteo_afrique_ml
docker compose up -d kafka kafka-ui flask
sleep 5
echo "✅ Docker démarré"
echo ""

# ── 4. Airflow dans un screen ──
echo "4️⃣  Démarrage Airflow..."
screen -dmS airflow_meteo bash -c "
    source /home/serigne/ESPACE-TRAVAIL/Projet/data_engineering/meteo_afrique_ml/venv/bin/activate
    export AIRFLOW_HOME=/home/serigne/airflow
    export AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=postgresql+psycopg2://serigne:password123@localhost:5432/meteo_afrique
    export AIRFLOW__CORE__EXECUTOR=LocalExecutor
    export AIRFLOW__CORE__LOAD_EXAMPLES=False
    export AIRFLOW__CORE__DAGS_FOLDER=/home/serigne/ESPACE-TRAVAIL/Projet/data_engineering/meteo_afrique_ml/dags
    airflow standalone
"
sleep 5
echo "✅ Airflow démarré dans screen 'airflow_meteo'"
echo ""

# ── 5. Vérification finale ──
echo "5️⃣  Vérification..."
echo ""
echo "--- PostgreSQL ---"
pg_lsclusters
echo ""
echo "--- Docker ---"
docker compose ps
echo ""
echo "--- Screens actifs ---"
screen -ls
echo ""
echo "============================================"
echo "✅ MeteoSenegal ML est prêt !"
echo ""
echo "🌐 Flask     → http://localhost:5000"
echo "⚡ Airflow   → http://localhost:8080"
echo "📨 Kafka UI  → http://localhost:8090"
echo "============================================"
