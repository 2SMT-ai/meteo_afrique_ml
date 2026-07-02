import re

# ── Patterns de détection d'intention ──
PATTERNS = {
    "temperature": [
        r"temp[eé]rature", r"chaud", r"froid", r"degr[eé]", r"thermom[eè]tre",
        r"temperature", r"hot", r"cold", r"warm", r"heat"
    ],
    "humidite": [
        r"humidit[eé]", r"humide", r"s[eè]che?", r"pluie", r"humid", r"dry", r"wet"
    ],
    "vent": [
        r"vent", r"raf[au]le", r"souffl", r"wind", r"breeze", r"storm"
    ],
    "pression": [
        r"pression", r"barom[eè]tre", r"pressure", r"barometer"
    ],
    "precipitation": [
        r"pluie", r"pr[eé]cipit", r"pleuvoir", r"rain", r"rainfall", r"mm"
    ],
    "prediction": [
        r"pr[eé]vision", r"demain", r"semaine", r"futur", r"predict",
        r"forecast", r"tomorrow", r"next week"
    ],
    "comparaison": [
        r"compar", r"plus chaud", r"plus froid", r"diff[eé]rence",
        r"compare", r"hotter", r"colder", r"versus", r"vs"
    ],
    "historique": [
        r"histori", r"pass[eé]", r"avant", r"derni[eè]re", r"ann[eé]e",
        r"history", r"past", r"last year", r"previous"
    ],
    "stats": [
        r"moyenne", r"max", r"min", r"statistique", r"record",
        r"average", r"maximum", r"minimum", r"stats"
    ],
    "salutation": [
        r"bonjour", r"bonsoir", r"salut", r"hello", r"hi", r"hey", r"coucou"
    ],
    "aide": [
        r"aide", r"help", r"que peux.tu", r"what can you", r"comment"
    ]
}

# ── Villes africaines fréquentes ──
VILLES_COMMUNES = [
    "dakar", "abidjan", "lagos", "accra", "nairobi", "le caire", "cairo",
    "casablanca", "tunis", "alger", "addis abeba", "addis ababa",
    "johannesburg", "douala", "yaounde", "bamako", "ouagadougou",
    "niamey", "lome", "cotonou", "conakry", "freetown", "monrovia",
    "saint-louis", "ziguinchor", "thies", "kaolack", "kano", "ibadan",
    "kampala", "dar es salaam", "lusaka", "harare", "maputo", "luanda"
]

def detecter_ville(texte: str) -> str | None:
    texte_lower = texte.lower()
    for ville in VILLES_COMMUNES:
        if ville in texte_lower:
            return ville.title()
    return None

def detecter_annee(texte: str) -> str | None:
    match = re.search(r'\b(20\d{2})\b', texte)
    return match.group(1) if match else None

def detecter_langue(texte: str) -> str:
    mots_fr = ["quelle", "quel", "quoi", "comment", "est-ce", "fait-il",
               "température", "météo", "ville", "afrique", "pluie"]
    texte_lower = texte.lower()
    for mot in mots_fr:
        if mot in texte_lower:
            return "fr"
    return "en"

def detecter_intention(texte: str) -> dict:
    texte_lower = texte.lower()
    intentions  = []

    for intention, patterns in PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, texte_lower):
                intentions.append(intention)
                break

    return {
        "intentions": intentions,
        "ville"     : detecter_ville(texte),
        "annee"     : detecter_annee(texte),
        "langue"    : detecter_langue(texte),
        "texte"     : texte
    }