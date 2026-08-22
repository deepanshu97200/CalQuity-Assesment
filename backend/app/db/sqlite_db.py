import sqlite3
import os
from app.config import SQLITE_DB_PATH

def get_connection():
    """Returns a SQLite connection to the configured database path."""
    os.makedirs(os.path.dirname(SQLITE_DB_PATH), exist_ok=True)
    return sqlite3.connect(SQLITE_DB_PATH)

def init_db():
    """Initializes the SQLite database with required tables."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create accounts table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS accounts (
        account_id TEXT PRIMARY KEY,
        account_name TEXT,
        plan TEXT,
        status TEXT,
        csm TEXT,
        contract_file TEXT,
        premium_support INTEGER,
        notes TEXT
    )
    ''')
    
    # Create orders table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        order_id TEXT PRIMARY KEY,
        account_id TEXT,
        carrier TEXT,
        status TEXT,
        booked_at TEXT,
        pickup_window_start TEXT,
        pickup_window_end TEXT,
        pickup_actual_at TEXT,
        shipment_fee_inr REAL,
        carrier_fault INTEGER,
        customer_fault INTEGER,
        cancellation_requested_at TEXT,
        notes TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts (account_id)
    )
    ''')
    
    # Create tickets table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS tickets (
        ticket_id TEXT PRIMARY KEY,
        account_id TEXT,
        created_at TEXT,
        status TEXT,
        subject TEXT,
        description TEXT,
        channel TEXT,
        assigned_to TEXT,
        last_customer_message_at TEXT,
        historical_resolution TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts (account_id)
    )
    ''')
    
    # Create actions table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS actions (
        action_id TEXT PRIMARY KEY,
        account_id TEXT,
        type TEXT,
        payload TEXT,
        status TEXT,
        created_at TEXT,
        session_id TEXT
    )
    ''')
    
    conn.commit()
    conn.close()
