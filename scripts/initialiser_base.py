from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg
from configuration import url_postgres
with psycopg.connect(url_postgres(), connect_timeout=10) as base:
    base.execute(Path(__file__).resolve().parents[1].joinpath('schema.sql').read_text())
print('Schéma PGVector initialisé.')
