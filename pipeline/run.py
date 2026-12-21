import os
from dotenv import load_dotenv 
import psycopg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YEAR = "2025"
TABLES = ["main", "awards", "awards_suppliers", "parties"]
EXPECTED_COUNTS = {
    "raw.main": 10876,
    "raw.awards": 16545,
    "raw.awards_suppliers": 16549,
    "raw.parties": 59128,
    "marts.top_suppliers": 3113,
    "marts.top_buyers": 332,
}

# read environment variables from .env file 

load_dotenv()

db_user = os.getenv("POSTGRES_USER")
db_password = os.getenv("POSTGRES_PASSWORD")
db_name = os.getenv("POSTGRES_DB")
db_host = os.getenv("POSTGRES_HOST")
db_port = os.getenv("POSTGRES_PORT")

def run_sql_file(conn, path):
    with open(path, 'r') as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
        conn.commit()

def load_csv(conn, table, path):
    print(f"Loading {path.name} into raw.{table}")
    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE raw.{table}")
        with open(path, "rb") as f:
            with cur.copy(f"COPY raw.{table} FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
                copy.write(f.read())
            conn.commit()

def check_counts(conn):
    for table, expected_count in EXPECTED_COUNTS.items():
        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()[0]
            if count != expected_count:
                raise ValueError(f"Count mismatch for {table}: expected {expected_count}, got {count}")
            else:
                print(f"Count check passed for {table}: {count} rows")

def main():
    # Connect to the database
    directories = [ROOT / "sql/staging", ROOT / "sql/marts"]
    with psycopg.connect(f"dbname={db_name} user={db_user} password={db_password} host={db_host} port={db_port}") as conn:
        # Run the SQL file to create the raw schema
        run_sql_file(conn, ROOT / "sql/raw/03_raw_schema_generated.sql")
        # Load CSV files into the raw schema
        for table in TABLES:
            load_csv(conn, table, ROOT / "data" / YEAR / f"{table}.csv")
        # Run the SQL files in the staging and marts directories
        for directory in directories:
            for sql_file in sorted(Path(directory).glob("*.sql")):
                print(f"Running SQL file: {sql_file}")
                run_sql_file(conn, sql_file)
        # Check the counts of the tables
        check_counts(conn)

if __name__ == "__main__":
    main()  