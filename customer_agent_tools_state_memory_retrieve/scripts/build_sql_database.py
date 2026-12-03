"""Create deterministic synthetic customer/order data (never overwrite by default)."""
from contextlib import closing
import argparse
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import SQL_DATABASE_PATH


def build(path, overwrite=False):
    path = Path(path)
    if path.exists() and not overwrite:
        raise FileExistsError(f'{path} already exists; use --force to replace demo data.')
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)
    tmp = path.with_suffix('.building.sqlite3')
    if tmp.exists():
        raise FileExistsError(f'Remove stale temporary file: {tmp}')
    cities = ['Ankara'] * 24 + ['İstanbul'] * 30 + ['İzmir'] * 18 + ['Bursa'] * 16 + ['Antalya'] * 12
    rng.shuffle(cities)
    try:
        with closing(sqlite3.connect(tmp)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.executescript('''CREATE TABLE customers (
              id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL,
              segment TEXT NOT NULL, registration_date DATE NOT NULL);
            CREATE TABLE orders (
              id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
              order_date DATE NOT NULL, amount REAL NOT NULL CHECK(amount >= 0));
            CREATE INDEX idx_customers_city ON customers(city);
            CREATE INDEX idx_orders_customer ON orders(customer_id);''')
            db.executemany('INSERT INTO customers VALUES (?,?,?,?,?)', [
                (i, f'Müşteri {i:03d}', city, rng.choice(['Bireysel','Premium','Kurumsal']),
                 str(date(2023,1,1)+timedelta(days=rng.randrange(730))))
                for i,city in enumerate(cities,1)])
            db.executemany('INSERT INTO orders VALUES (?,?,?,?)', [
                (i, rng.randrange(1,101), str(date(2025,1,1)+timedelta(days=rng.randrange(365))),
                 rng.randrange(5000,500000)/100) for i in range(1,501)])
        tmp.replace(path)
    finally:
        if tmp.exists(): tmp.unlink()
    return path

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    print(f'DATABASE_READY: {build(SQL_DATABASE_PATH, args.force)} | 100 customers | 500 orders')
