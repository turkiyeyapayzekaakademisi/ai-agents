"""Sentetik müşteri verileri ve read-only SQLite sorgu katmanı."""
import sqlite3
import time
from contextlib import closing
from pathlib import Path

DDL = '''
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    segment TEXT NOT NULL,
    registration_date TEXT NOT NULL
);
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL
);
CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    order_date TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_price_tl INTEGER NOT NULL CHECK(unit_price_tl >= 0),
    status TEXT NOT NULL CHECK(status IN ('completed','pending','cancelled'))
);
'''
CUSTOMERS = [(1,'Deniz Akın','Ankara','premium','2025-01-10'),(2,'Ece Kaya','İstanbul','standard','2025-02-15'),(3,'Mert Yıldız','Ankara','standard','2025-03-20'),(4,'Selin Demir','İzmir','premium','2025-04-12'),(5,'Arda Çelik','Bursa','standard','2025-05-04'),(6,'Elif Aydın','İstanbul','premium','2025-06-08'),(7,'Can Koç','Ankara','standard','2025-07-02'),(8,'Duru Şahin','İzmir','standard','2025-08-15')]
PRODUCTS = [(1,'Laptop','Bilgisayar'),(2,'Masaüstü','Bilgisayar'),(3,'Monitör','Aksesuar'),(4,'Klavye','Aksesuar'),(5,'Kulaklık','Aksesuar')]
ORDERS = [(101,1,1,'2026-10-01',1,40000,'completed'),(102,1,3,'2026-10-03',2,6000,'completed'),(103,2,2,'2026-10-05',1,30000,'completed'),(104,3,4,'2026-10-08',2,1500,'completed'),(105,4,1,'2026-10-10',1,42000,'completed'),(106,5,5,'2026-10-12',1,2500,'cancelled'),(107,6,3,'2026-10-15',1,6500,'completed'),(108,7,2,'2026-10-18',1,32000,'pending'),(109,8,4,'2026-10-20',1,1800,'completed'),(110,4,5,'2026-11-02',2,3000,'completed'),(111,6,1,'2026-11-05',1,41000,'completed'),(112,3,3,'2026-11-08',1,6500,'pending')]
TABLES = {'customers', 'products', 'orders'}
FUNCTIONS = {'count','sum','avg','min','max','round','total','abs','coalesce','ifnull','nullif','lower','upper','length','trim','substr','substring','date','strftime','julianday','like','glob','replace','group_concat','typeof','instr','unicode','printf','cast'}


def create_database(path):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f'{path} zaten var; mevcut veritabanı korunuyor.')
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    if tmp.exists():
        raise FileExistsError(f'Geçici dosya zaten var: {tmp}')
    try:
        with closing(sqlite3.connect(tmp)) as db, db:
            db.execute('PRAGMA foreign_keys=ON')
            db.executescript(DDL)
            db.executemany('INSERT INTO customers VALUES (?,?,?,?,?)', CUSTOMERS)
            db.executemany('INSERT INTO products VALUES (?,?,?)', PRODUCTS)
            db.executemany('INSERT INTO orders VALUES (?,?,?,?,?,?,?)', ORDERS)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_connection(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=2)
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA trusted_schema=OFF')
    return db


def database_schema(path):
    with closing(read_connection(path)) as db:
        rows = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name IN ('customers','products','orders') ORDER BY name").fetchall()
        if len(rows) != 3:
            raise ValueError('Beklenen müşteri veritabanı şeması bulunamadı.')
        # Fixed allowlist; only non-personal category values are read.
        category_columns = [('customers', 'city'), ('customers', 'segment'),
                            ('orders', 'status'), ('products', 'category'),
                            ('products', 'name')]
        notes = []
        for table, column in category_columns:
            values = db.execute(f'SELECT DISTINCT {column} FROM {table} ORDER BY {column} LIMIT 30').fetchall()
            literals = ', '.join("'" + str(v[0]).replace("'", "''") + "'" for v in values)
            notes.append(f'-- {table}.{column} actual values (case-sensitive): {literals}')
    ddl = '\n\n'.join(row[0].rstrip().rstrip(';') + ';' for row in rows)
    return ddl + '\n\n' + '\n'.join(notes)


def authorize(action, arg1, arg2, database, source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in TABLES and (database == 'main' or (database is None and arg2 == '')):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or '').lower() in FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute_readonly(path, sql, max_rows=50):
    if not sql.strip() or len(sql) > 5000:
        raise ValueError('SQL boş veya çok uzun.')
    # SQLite authorizer gerçek güvenlik sınırıdır; başlangıç kontrolü ek kısıttır.
    if sql.lstrip().split(None, 1)[0].upper() not in {'SELECT', 'WITH'}:
        raise ValueError('Yalnızca SELECT/WITH sorgularına izin verilir.')
    with closing(read_connection(path)) as db:
        db.set_authorizer(authorize)
        if hasattr(db, 'setlimit'):
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        deadline = time.monotonic() + 3
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        cursor = db.execute(sql)  # Birden fazla statement çalıştırmaz.
        columns = [c[0] for c in cursor.description]
        rows = cursor.fetchmany(max_rows + 1)
        return {'columns': columns, 'rows': [list(r) for r in rows[:max_rows]], 'truncated': len(rows) > max_rows}
