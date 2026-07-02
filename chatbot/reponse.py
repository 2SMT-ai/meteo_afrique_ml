import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from database.connexion import get_connexion, liberer_connexion

# ── Templates de réponses ──
TEMPLATES = {
    "fr": {
        "temperature_actuelle"  : "🌡️ La température actuelle à **{ville}** est de **{valeur}°C**.",
        "temperature_moy"       : "📊 La température moyenne à **{ville}** est de **{valeur}°C**.",
        "temperature_max"       : "🔥 La température maximale enregistrée à **{ville}** est de **{valeur}°C**.",
        "temperature_min"       : "❄️ La température minimale enregistrée à **{ville}** est de **{valeur}°C**.",
        "humidite"              : "💧 L'humidité actuelle à **{ville}** est de **{valeur}%**.",
        "vent"                  : "💨 La vitesse du vent à **{ville}** est de **{valeur} m/s**.",
        "precipitation"         : "🌧️ Les précipitations à **{ville}** sont de **{valeur} mm**.",
        "pression"              : "🔵 La pression atmosphérique à **{ville}** est de **{valeur} hPa**.",
        "comparaison"           : "⚖️ Comparaison : **{ville1}** ({val1}°C) vs **{ville2}** ({val2}°C). {conclusion}",
        "ville_inconnue"        : "❓ Je ne connais pas encore la ville **{ville}**. Essayez une grande ville africaine.",
        "donnees_manquantes"    : "📡 Pas encore de données pour **{ville}**. La collecte est en cours !",
        "salutation"            : "👋 Bonjour ! Je suis **MeteoBot**, votre assistant météo africain. Je peux vous renseigner sur la température, l'humidité, le vent et bien plus pour 6 293 villes africaines !",
        "aide"                  : "🤖 Je peux répondre à des questions comme :\n• *Quelle est la température à Dakar ?*\n• *Compare Lagos et Accra*\n• *Quelle ville est la plus chaude d'Afrique ?*\n• *Historique météo de Abidjan en 2020*",
        "plus_chaud"            : "🔥 La ville la plus chaude en ce moment est **{ville}** avec **{valeur}°C**.",
        "plus_froid"            : "❄️ La ville la plus froide en ce moment est **{ville}** avec **{valeur}°C**.",
        "inconnu"               : "🤔 Je n'ai pas compris votre question. Essayez de mentionner une ville africaine et une variable météo (température, humidité, vent...).",
    },
    "en": {
        "temperature_actuelle"  : "🌡️ The current temperature in **{ville}** is **{valeur}°C**.",
        "temperature_moy"       : "📊 The average temperature in **{ville}** is **{valeur}°C**.",
        "temperature_max"       : "🔥 The maximum recorded temperature in **{ville}** is **{valeur}°C**.",
        "temperature_min"       : "❄️ The minimum recorded temperature in **{ville}** is **{valeur}°C**.",
        "humidite"              : "💧 The current humidity in **{ville}** is **{valeur}%**.",
        "vent"                  : "💨 The wind speed in **{ville}** is **{valeur} m/s**.",
        "precipitation"         : "🌧️ Precipitation in **{ville}** is **{valeur} mm**.",
        "pression"              : "🔵 Atmospheric pressure in **{ville}** is **{valeur} hPa**.",
        "comparaison"           : "⚖️ Comparison: **{ville1}** ({val1}°C) vs **{ville2}** ({val2}°C). {conclusion}",
        "ville_inconnue"        : "❓ I don't know **{ville}** yet. Try a major African city.",
        "donnees_manquantes"    : "📡 No data yet for **{ville}**. Collection is in progress!",
        "salutation"            : "👋 Hello! I'm **MeteoBot**, your African weather assistant. I can answer questions about temperature, humidity, wind and more for 6,293 African cities!",
        "aide"                  : "🤖 I can answer questions like:\n• *What is the temperature in Dakar?*\n• *Compare Lagos and Accra*\n• *Which city is the hottest in Africa?*\n• *Weather history of Abidjan in 2020*",
        "plus_chaud"            : "🔥 The hottest city right now is **{ville}** with **{valeur}°C**.",
        "plus_froid"            : "❄️ The coldest city right now is **{ville}** with **{valeur}°C**.",
        "inconnu"               : "🤔 I didn't understand your question. Try mentioning an African city and a weather variable (temperature, humidity, wind...).",
    }
}

def get_template(langue: str, cle: str, **kwargs) -> str:
    tmpl = TEMPLATES.get(langue, TEMPLATES["fr"]).get(cle, TEMPLATES["fr"].get(cle, ""))
    return tmpl.format(**kwargs)

# ── Requêtes PostgreSQL ──
def get_derniere_mesure(ville: str) -> dict | None:
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT m.temperature, m.humidite, m.vent_vitesse,
               m.pression, m.precipitation, m.date_heure
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        WHERE LOWER(v.nom) = LOWER(%s)
        ORDER BY m.date_heure DESC
        LIMIT 1
    """, (ville,))
    row = cur.fetchone()
    cur.close()
    liberer_connexion(conn)
    if row:
        return {
            "temperature"  : row[0],
            "humidite"     : row[1],
            "vent_vitesse" : row[2],
            "pression"     : row[3],
            "precipitation": row[4],
            "date_heure"   : row[5]
        }
    return None

def get_stats_ville(ville: str, annee: str = None) -> dict | None:
    conn = get_connexion()
    cur  = conn.cursor()
    filtre_annee = f"AND EXTRACT(YEAR FROM m.date_heure) = {annee}" if annee else ""
    cur.execute(f"""
        SELECT
            ROUND(AVG(m.temperature)::numeric, 2),
            ROUND(MAX(m.temperature)::numeric, 2),
            ROUND(MIN(m.temperature)::numeric, 2),
            ROUND(AVG(m.humidite)::numeric, 2),
            ROUND(AVG(m.vent_vitesse)::numeric, 2),
            COUNT(*)
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        WHERE LOWER(v.nom) = LOWER(%s) {filtre_annee}
    """, (ville,))
    row = cur.fetchone()
    cur.close()
    liberer_connexion(conn)
    if row and row[5] > 0:
        return {
            "temp_moy" : row[0],
            "temp_max" : row[1],
            "temp_min" : row[2],
            "hum_moy"  : row[3],
            "vent_moy" : row[4],
            "nb"       : row[5]
        }
    return None

def get_ville_extreme(type_extreme: str) -> dict | None:
    conn = get_connexion()
    cur  = conn.cursor()
    ordre = "DESC" if type_extreme == "chaud" else "ASC"
    cur.execute(f"""
        SELECT v.nom, m.temperature
        FROM mesures_historiques m
        JOIN villes v ON m.ville_id = v.id
        ORDER BY m.date_heure DESC, m.temperature {ordre}
        LIMIT 1
    """)
    row = cur.fetchone()
    cur.close()
    liberer_connexion(conn)
    return {"ville": row[0], "temperature": row[1]} if row else None

def ville_existe(ville: str) -> bool:
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("SELECT 1 FROM villes WHERE LOWER(nom) = LOWER(%s)", (ville,))
    existe = cur.fetchone() is not None
    cur.close()
    liberer_connexion(conn)
    return existe

# ── Générateur de réponse principale ──
def generer_reponse(analyse: dict) -> str:
    intentions = analyse["intentions"]
    ville      = analyse["ville"]
    annee      = analyse["annee"]
    langue     = analyse["langue"]

    # Salutation
    if "salutation" in intentions:
        return get_template(langue, "salutation")

    # Aide
    if "aide" in intentions:
        return get_template(langue, "aide")

    # Comparaison entre deux villes
    if "comparaison" in intentions:
        villes = extraire_deux_villes(analyse["texte"])
        if len(villes) >= 2:
            m1 = get_derniere_mesure(villes[0])
            m2 = get_derniere_mesure(villes[1])
            if m1 and m2:
                conclusion = f"**{villes[0]}** est plus {'chaud' if langue == 'fr' else 'hot'}." \
                    if m1["temperature"] > m2["temperature"] \
                    else f"**{villes[1]}** est plus {'chaud' if langue == 'fr' else 'hot'}."
                return get_template(langue, "comparaison",
                    ville1=villes[0], val1=m1["temperature"],
                    ville2=villes[1], val2=m2["temperature"],
                    conclusion=conclusion)

    # Ville la plus chaude / froide
    texte_lower = analyse["texte"].lower()
    if any(w in texte_lower for w in ["plus chaud", "hottest", "warmest"]):
        r = get_ville_extreme("chaud")
        if r:
            return get_template(langue, "plus_chaud", ville=r["ville"], valeur=r["temperature"])

    if any(w in texte_lower for w in ["plus froid", "coldest", "coolest"]):
        r = get_ville_extreme("froid")
        if r:
            return get_template(langue, "plus_froid", ville=r["ville"], valeur=r["temperature"])

    # Questions sur une ville spécifique
    if ville:
        if not ville_existe(ville):
            return get_template(langue, "ville_inconnue", ville=ville)

        # Stats historiques
        if "historique" in intentions or "stats" in intentions or annee:
            stats = get_stats_ville(ville, annee)
            if stats:
                periode = f" en {annee}" if annee else ""
                reponse = f"📊 **{ville}{periode}** ({stats['nb']:,} mesures) :\n"
                reponse += f"• Température moyenne : **{stats['temp_moy']}°C**\n"
                reponse += f"• Max : **{stats['temp_max']}°C** · Min : **{stats['temp_min']}°C**\n"
                reponse += f"• Humidité moyenne : **{stats['hum_moy']}%**\n"
                reponse += f"• Vent moyen : **{stats['vent_moy']} m/s**"
                return reponse
            return get_template(langue, "donnees_manquantes", ville=ville)

        # Données actuelles
        mesure = get_derniere_mesure(ville)
        if not mesure:
            return get_template(langue, "donnees_manquantes", ville=ville)

        if "humidite" in intentions:
            return get_template(langue, "humidite", ville=ville, valeur=mesure["humidite"])
        if "vent" in intentions:
            return get_template(langue, "vent", ville=ville, valeur=mesure["vent_vitesse"])
        if "pression" in intentions:
            return get_template(langue, "pression", ville=ville, valeur=mesure["pression"])
        if "precipitation" in intentions:
            return get_template(langue, "precipitation", ville=ville, valeur=mesure["precipitation"])

        # Température par défaut
        return get_template(langue, "temperature_actuelle",
                            ville=ville, valeur=mesure["temperature"])

    return get_template(langue, "inconnu")

def extraire_deux_villes(texte: str) -> list:
    from chatbot.intent import VILLES_COMMUNES
    texte_lower = texte.lower()
    trouvees = []
    for ville in VILLES_COMMUNES:
        if ville in texte_lower:
            trouvees.append(ville.title())
    return trouvees[:2]