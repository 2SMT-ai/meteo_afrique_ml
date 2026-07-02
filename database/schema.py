import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from database.connexion import get_connexion, liberer_connexion

def creer_tables():
    conn = get_connexion()
    cur  = conn.cursor()

    # Table villes
    cur.execute("""
        CREATE TABLE IF NOT EXISTS villes (
            id             SERIAL PRIMARY KEY,
            nom            VARCHAR(100) NOT NULL UNIQUE,
            pays           VARCHAR(2)   NOT NULL,
            latitude       DECIMAL(9,6) NOT NULL,
            longitude      DECIMAL(9,6) NOT NULL,
            population     INTEGER      DEFAULT 0,
            region_afrique VARCHAR(50)
        )
    """)

    # Table mesures historiques
    cur.execute("""
        CREATE TABLE IF NOT EXISTS mesures_historiques (
            id             BIGSERIAL    PRIMARY KEY,
            ville_id       INTEGER      NOT NULL REFERENCES villes(id),
            date_heure     TIMESTAMP    NOT NULL,
            temperature    DECIMAL(5,2),
            humidite       DECIMAL(5,2),
            vent_vitesse   DECIMAL(6,2),
            vent_direction DECIMAL(6,2),
            pression       DECIMAL(7,2),
            precipitation  DECIMAL(6,2),
            ensoleillement DECIMAL(7,2)
        )
    """)

    # Index pour performances
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ville_id ON mesures_historiques(ville_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_date_heure ON mesures_historiques(date_heure)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ville_date ON mesures_historiques(ville_id, date_heure)")

    conn.commit()
    cur.close()
    liberer_connexion(conn)
    print("✅ Table 'villes' créée")
    print("✅ Table 'mesures_historiques' créée")
    print("✅ Index créés")

def verifier_tables():
    conn = get_connexion()
    cur  = conn.cursor()
    cur.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public'
        ORDER BY table_name
    """)
    tables = cur.fetchall()
    print("\n--- Tables dans meteo_afrique ---")
    for t in tables:
        cur.execute(f"SELECT COUNT(*) FROM {t[0]}")
        nb = cur.fetchone()[0]
        print(f"  {t[0]:<30} {nb:>10} lignes")
    cur.close()
    liberer_connexion(conn)

if __name__ == "__main__":
    creer_tables()
    verifier_tables()

    