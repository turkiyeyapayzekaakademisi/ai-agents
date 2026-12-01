from config import CUSTOMER_DB
from knowledge.customer_db import create_database, CUSTOMERS, PRODUCTS, ORDERS

if __name__ == '__main__':
    if CUSTOMER_DB.exists():
        print(f'Mevcut DB korunuyor: {CUSTOMER_DB}')
    else:
        create_database(CUSTOMER_DB)
        print(f'[SQLITE] {CUSTOMER_DB} | {len(CUSTOMERS)} müşteri, {len(PRODUCTS)} ürün, {len(ORDERS)} sipariş')
