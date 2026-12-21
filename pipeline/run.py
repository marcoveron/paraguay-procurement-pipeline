import os
from dotenv import load_dotenv 
import psycopg

# read environment variables from .env file 

load_dotenv()

db_user = os.getenv("POSTGRES_USER")
db_password = os.getenv("POSTGRES_PASSWORD")
db_name = os.getenv("POSTGRES_DB")
db_host = os.getenv("POSTGRES_HOST")
db_port = os.getenv("POSTGRES_PORT")

# Connect to an existing database
with psycopg.connect(f"dbname={db_name} user={db_user} password={db_password} host={db_host} port={db_port}") as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM raw.main")
        print(cur.fetchone()[0])
