import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, render_template, jsonify, request
from database.connexion import get_connexion, liberer_connexion
from datetime import datetime, timedelta
import random

app = Flask(__name__)

@app.context_processor
def inject_now():
    return {"now": datetime.now()}

# ── Pages ──
@app.route("/")
def index():
    return render_template("carte.html")

@app.route("/carte")
def carte():
    return render_template("carte.html")

@app.route("/predictions")
def predictions():
    return render_template("predictions.html")

@app.route("/historique")
def historique():
    return render_template("historique.html")

@app.route("/comparaison")
def comparaison():
    return render_template("comparaison.html")

# ── API : liste des villes avec données ──
# ── API : liste des villes avec données ──
@app.route("/api/villes")
def api_villes():
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT
            v.nom, v.pays, v.latitude, v.longitude,
            m.temperature, m.humidite, m.vent_vitesse
        FROM villes v
        INNER JOIN LATERAL (
            SELECT temperature, humidite, vent_vitesse
            FROM mesures_historiques
            WHERE ville_id = v.id
            ORDER BY date_heure DESC
            LIMIT 1
        ) m ON true
        WHERE v.pays = 'SN'
        ORDER BY v.nom
    """)
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)
    return jsonify([{
        "nom"        : r[0],
        "pays"       : r[1],
        "lat"        : float(r[2]),
        "lon"        : float(r[3]),
        "temperature": float(r[4]) if r[4] else None,
        "humidite"   : float(r[5]) if r[5] else None,
        "vent"       : float(r[6]) if r[6] else None,
    } for r in rows])

# ── API : toutes les villes SN (menus) ──
@app.route("/api/villes/toutes")
def api_villes_toutes():
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT nom, pays, latitude, longitude
        FROM villes
        WHERE pays = 'SN'
        ORDER BY nom
    """)
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)
    return jsonify([{
        "nom" : r[0],
        "pays": r[1],
        "lat" : float(r[2]),
        "lon" : float(r[3]),
    } for r in rows])

# ── API : stats globales SN ──
@app.route("/api/stats")
def api_stats():
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT
            COUNT(DISTINCT v.id)                  as nb_villes,
            COUNT(m.id)                           as nb_mesures,
            ROUND(AVG(m.temperature)::numeric, 2) as temp_moy,
            ROUND(MAX(m.temperature)::numeric, 2) as temp_max,
            ROUND(MIN(m.temperature)::numeric, 2) as temp_min
        FROM villes v
        LEFT JOIN mesures_historiques m ON m.ville_id = v.id
        WHERE v.pays = 'SN'
    """)
    r = cur.fetchone()
    cur.close()
    liberer_connexion(conn)
    return jsonify({
        "nb_villes" : r[0],
        "nb_mesures": r[1],
        "temp_moy"  : float(r[2]) if r[2] else None,
        "temp_max"  : float(r[3]) if r[3] else None,
        "temp_min"  : float(r[4]) if r[4] else None,
    })

# ── API : données d'une ville ──
@app.route("/api/ville/<nom>")
def api_ville(nom):
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT m.date_heure, m.temperature, m.humidite,
               m.vent_vitesse, m.pression, m.precipitation
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        WHERE v.nom = %s
        ORDER BY m.date_heure DESC
        LIMIT 168
    """, (nom,))
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)
    return jsonify([{
        "date"         : str(r[0]),
        "temperature"  : float(r[1]) if r[1] else None,
        "humidite"     : float(r[2]) if r[2] else None,
        "vent_vitesse" : float(r[3]) if r[3] else None,
        "pression"     : float(r[4]) if r[4] else None,
        "precipitation": float(r[5]) if r[5] else None,
    } for r in rows])

# ── API : historique filtré ──
@app.route("/api/historique")
def api_historique():
    ville = request.args.get("ville")
    debut = request.args.get("debut", "2000-01-01")
    fin   = request.args.get("fin",   "2026-12-31")
    if not ville:
        return jsonify([])
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT m.date_heure, m.temperature, m.humidite,
               m.vent_vitesse, m.pression, m.precipitation
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        WHERE v.nom = %s
          AND m.date_heure BETWEEN %s AND %s
        ORDER BY m.date_heure DESC
        LIMIT 500
    """, (ville, debut, fin))
    rows = cur.fetchall()
    cur.close()
    liberer_connexion(conn)
    return jsonify([{
        "date"         : str(r[0]),
        "temperature"  : float(r[1]) if r[1] else None,
        "humidite"     : float(r[2]) if r[2] else None,
        "vent_vitesse" : float(r[3]) if r[3] else None,
        "pression"     : float(r[4]) if r[4] else None,
        "precipitation": float(r[5]) if r[5] else None,
    } for r in rows])

# ── API : prédictions (placeholder avant ML) ──
@app.route("/api/predictions")
def api_predictions():
    ville = request.args.get("ville")
    if not ville:
        return jsonify([])
    jours = []
    for i in range(1, 8):
        date = (datetime.now() + timedelta(days=i)).strftime("%Y-%m-%d")
        jours.append({
            "date"         : date,
            "temperature"  : round(random.uniform(20, 38), 1),
            "humidite"     : round(random.uniform(30, 80), 1),
            "vent"         : round(random.uniform(1, 8),   1),
            "precipitation": round(random.uniform(0, 5),   1),
        })
    return jsonify(jours)

# ── API : stats globales ──
# @app.route("/api/stats")
# def api_stats():
#     conn = get_connexion()
#     cur  = conn.cursor()
#     cur.execute("""
#         SELECT
#             COUNT(DISTINCT v.id)                  as nb_villes,
#             COUNT(m.id)                           as nb_mesures,
#             ROUND(AVG(m.temperature)::numeric, 2) as temp_moy,
#             ROUND(MAX(m.temperature)::numeric, 2) as temp_max,
#             ROUND(MIN(m.temperature)::numeric, 2) as temp_min
#         FROM villes v
#         LEFT JOIN mesures_historiques m ON m.ville_id = v.id
#     """)
#     r = cur.fetchone()
#     cur.close()
#     liberer_connexion(conn)
#     return jsonify({
#         "nb_villes" : r[0],
#         "nb_mesures": r[1],
#         "temp_moy"  : float(r[2]) if r[2] else None,
#         "temp_max"  : float(r[3]) if r[3] else None,
#         "temp_min"  : float(r[4]) if r[4] else None,
#     })

# Ajouter dans interface/app.py
from chatbot.chat import chat as chatbot_chat

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data    = request.get_json()
    message = data.get("message", "")
    reponse = chatbot_chat(message)
    return jsonify({"reponse": reponse})

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)