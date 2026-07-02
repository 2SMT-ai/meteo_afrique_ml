import psycopg2
from psycopg2 import pool
import os
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host"    : os.getenv("POSTGRES_HOST", "localhost"),
    "port"    : os.getenv("POSTGRES_PORT", 5432),
    "database": os.getenv("POSTGRES_DB", "meteo_afrique"),
    "user"    : os.getenv("POSTGRES_USER", "serigne"),
    "password": os.getenv("POSTGRES_PASSWORD", "password123")
}

# Pool de connexions (réutilisation efficace)
_pool = None

def get_pool():
    global _pool
    if _pool is None:
        _pool = pool.SimpleConnectionPool(
            minconn=1,
            maxconn=10,
            **DB_CONFIG
        )
    return _pool

def get_connexion():
    return get_pool().getconn()

def liberer_connexion(conn):
    get_pool().putconn(conn)

def tester_connexion():
    try:
        conn = get_connexion()
        cur  = conn.cursor()
        cur.execute("SELECT version()")
        version = cur.fetchone()[0]
        cur.close()
        liberer_connexion(conn)
        print(f"✅ PostgreSQL connecté")
        print(f"   {version}")
        return True
    except Exception as e:
        print(f"❌ Erreur connexion : {e}")
        return False

if __name__ == "__main__":
    tester_connexion()