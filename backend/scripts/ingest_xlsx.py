import os
import sys
import pandas as pd
import numpy as np

# Add the backend root to the sys.path so we can import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.sqlite_db import get_connection, init_db

def ingest_xlsx():
    """Reads ParcelPilot_Assessment_Data.xlsx and loads into SQLite."""
    # Ensure database tables exist
    init_db()
    
    data_file = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'ParcelPilot_Assessment_Data.xlsx')
    if not os.path.exists(data_file):
        print(f"Error: {data_file} not found.")
        sys.exit(1)
        
    conn = get_connection()
    
    # Process accounts
    print("Loading accounts...")
    accounts_df = pd.read_excel(data_file, sheet_name='accounts')
    # Replace NaN with None (which translates to SQL NULL)
    accounts_df = accounts_df.replace({np.nan: None})
    accounts_df.to_sql('accounts', conn, if_exists='append', index=False)
    
    # Process orders
    print("Loading orders...")
    orders_df = pd.read_excel(data_file, sheet_name='orders')
    orders_df = orders_df.replace({np.nan: None})
    orders_df.to_sql('orders', conn, if_exists='append', index=False)
    
    # Process tickets
    print("Loading tickets...")
    tickets_df = pd.read_excel(data_file, sheet_name='tickets')
    tickets_df = tickets_df.replace({np.nan: None})
    tickets_df.to_sql('tickets', conn, if_exists='append', index=False)
    
    # Validate row counts
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM accounts')
    accounts_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM orders')
    orders_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM tickets')
    tickets_count = cursor.fetchone()[0]
    
    print(f"Ingestion complete!")
    print(f"accounts: {accounts_count}")
    print(f"orders: {orders_count}")
    print(f"tickets: {tickets_count}")
    
    conn.close()

if __name__ == '__main__':
    ingest_xlsx()
