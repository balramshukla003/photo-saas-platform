#!/usr/bin/env python3
"""
PhotoPrint — User Creator Console Tool
=======================================
Creates a new user + license in MySQL directly.
No GUI. Runs in terminal.

Requirements:
    pip install bcrypt mysql-connector-python

Usage:
    python create_user.py
"""

import sys
import uuid
import datetime

# ── Dependency check ──────────────────────────────────────────────────────────
try:
    import bcrypt
except ImportError:
    print("\n[ERROR] bcrypt not installed. Run: pip install bcrypt")
    sys.exit(1)

try:
    import mysql.connector
except ImportError:
    print("\n[ERROR] mysql-connector-python not installed. Run: pip install mysql-connector-python")
    sys.exit(1)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def separator(char="─", width=50):
    print(char * width)


def prompt(label, default=None, required=True, secret=False):
    """Read input from console with optional default and validation."""
    import getpass
    suffix = f" [{default}]" if default else ""
    display = f"{label}{suffix}: "
    while True:
        value = getpass.getpass(display) if secret else input(display)
        value = value.strip()
        if not value and default:
            return default
        if not value and required:
            print(f"  ✗  {label} is required. Please enter a value.")
            continue
        return value


def prompt_int(label, default=12, min_val=1, max_val=120):
    """Read integer from console."""
    while True:
        raw = input(f"{label} [{default}]: ").strip()
        if not raw:
            return default
        try:
            val = int(raw)
            if val < min_val or val > max_val:
                print(f"  ✗  Enter a number between {min_val} and {max_val}.")
                continue
            return val
        except ValueError:
            print(f"  ✗  Invalid number. Please try again.")


def prompt_choice(label, choices, default=None):
    """Read a choice from a list."""
    options = " / ".join(choices)
    suffix  = f" [{default}]" if default else f" [{choices[0]}]"
    while True:
        raw = input(f"{label} ({options}){suffix}: ").strip().lower()
        if not raw:
            return default or choices[0]
        if raw in choices:
            return raw
        print(f"  ✗  Choose one of: {options}")


def hash_password(plain_text, rounds=11):
    """Hash password using BCrypt."""
    salt   = bcrypt.gensalt(rounds=rounds)
    hashed = bcrypt.hashpw(plain_text.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_text, hashed):
    """Verify BCrypt password."""
    return bcrypt.checkpw(plain_text.encode("utf-8"), hashed.encode("utf-8"))


def generate_license_key(plan, year):
    """Generate a unique license key."""
    short_id = str(uuid.uuid4()).replace("-", "").upper()[:8]
    return f"PP-{plan[:3].upper()}-{year}-{short_id}"


# ─────────────────────────────────────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────────────────────────────────────

def get_db_config():
    """Prompt for MySQL connection details."""
    print("\n  Database Connection")
    separator("·")
    host     = prompt("  Host",     default="localhost")
    port_raw = input("  Port [3306]: ").strip()
    port     = int(port_raw) if port_raw else 3306
    database = prompt("  Database",  default="photoprint")
    user     = prompt("  DB User",   default="root")
    password = prompt("  DB Password", default ="InnoTech@123")
    return {
        "host":     host,
        "port":     port,
        "database": database,
        "user":     user,
        "password": password,
        "charset":  "utf8mb4",
    }


def connect_db(config):
    """Connect to MySQL and return connection."""
    try:
        conn = mysql.connector.connect(**config)
        return conn
    except mysql.connector.Error as e:
        print(f"\n  [ERROR] Could not connect to MySQL: {e}")
        print("  Check your host, port, username and password.")
        sys.exit(1)


def email_exists(cursor, email):
    cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
    return cursor.fetchone() is not None


def insert_user(cursor, user_id, email, password_hash, full_name):
    cursor.execute("""
        INSERT INTO users (id, email, password_hash, full_name, is_active, created_at, updated_at)
        VALUES (%s, %s, %s, %s, 1, NOW(), NOW())
    """, (user_id, email, password_hash, full_name))


def insert_license(cursor, license_id, user_id, license_key, plan, months):
    cursor.execute("""
        INSERT INTO licenses (id, user_id, license_key, is_active, plan, issued_at, expires_at)
        VALUES (%s, %s, %s, 1, %s, NOW(), DATE_ADD(NOW(), INTERVAL %s MONTH))
    """, (license_id, user_id, license_key, plan, months))


def fetch_user_with_license(cursor, user_id):
    cursor.execute("""
        SELECT
            u.id, u.email, u.full_name, u.is_active, u.created_at,
            l.license_key, l.plan, l.issued_at, l.expires_at
        FROM users u
        JOIN licenses l ON l.user_id = u.id
        WHERE u.id = %s
        ORDER BY l.expires_at DESC
        LIMIT 1
    """, (user_id,))
    return cursor.fetchone()


# ─────────────────────────────────────────────────────────────────────────────
# MAIN FLOW
# ─────────────────────────────────────────────────────────────────────────────

def collect_user_details():
    """Collect new user details from console."""
    print("\n  New User Details")
    separator("·")

    full_name = prompt("  Full Name")
    email     = prompt("  Email")

    # Validate basic email format
    if "@" not in email or "." not in email.split("@")[-1]:
        print("  ✗  Invalid email format.")
        sys.exit(1)

    password  = prompt("  Password", secret=True)

    # Confirm password
    confirm = prompt("  Confirm Password", secret=True)
    if password != confirm:
        print("\n  ✗  Passwords do not match. Exiting.")
        sys.exit(1)

    # Password strength warning (not blocking)
    if len(password) < 8:
        print("  ⚠  Warning: Password is shorter than 8 characters.")

    print("\n  License Details")
    separator("·")
    plan   = prompt_choice("  Plan", ["standard", "premium"], default="standard")
    months = prompt_int("  License duration (months)", default=12, min_val=1, max_val=120)

    return full_name, email, password, plan, months


def print_summary(user_id, license_id, email, full_name, plan, months, license_key, password_hash):
    """Print a clean summary after successful insert."""
    expiry = datetime.datetime.now() + datetime.timedelta(days=months * 30)

    separator("═")
    print("  ✓  User created successfully!")
    separator("═")
    print(f"  User ID       : {user_id}")
    print(f"  Full Name     : {full_name}")
    print(f"  Email         : {email}")
    print(f"  Plan          : {plan}")
    print(f"  License Key   : {license_key}")
    print(f"  License ID    : {license_id}")
    print(f"  Expires ~     : {expiry.strftime('%d %b %Y')}")
    separator("─")
    print(f"  BCrypt Hash   : {password_hash[:30]}...")
    separator("═")


def print_sql_output(user_id, license_id, email, full_name, password_hash, plan, months, license_key):
    """Print the raw SQL for reference / manual use."""
    print("\n  Generated SQL (for reference)")
    separator("─")
    print(f"""
  INSERT INTO users (id, email, password_hash, full_name, is_active, created_at, updated_at)
  VALUES (
      '{user_id}',
      '{email}',
      '{password_hash}',
      '{full_name}',
      1, NOW(), NOW()
  );

  INSERT INTO licenses (id, user_id, license_key, is_active, plan, issued_at, expires_at)
  VALUES (
      '{license_id}',
      '{user_id}',
      '{license_key}',
      1,
      '{plan}',
      NOW(),
      DATE_ADD(NOW(), INTERVAL {months} MONTH)
  );
    """)


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def main():
    separator("═")
    print("  PhotoPrint — User Creator")
    print("  DB First · BCrypt · MySQL")
    separator("═")

    # ── Step 1: DB connection details ─────────────────────────────────────
    db_config = get_db_config()

    # ── Step 2: Connect ───────────────────────────────────────────────────
    print("\n  Connecting to MySQL...")
    conn   = connect_db(db_config)
    cursor = conn.cursor()
    print("  ✓  Connected.\n")

    # ── Step 3: Collect user details ──────────────────────────────────────
    full_name, email, password, plan, months = collect_user_details()

    # ── Step 4: Check duplicate ───────────────────────────────────────────
    if email_exists(cursor, email):
        print(f"\n  ✗  Email '{email}' is already registered. Exiting.")
        cursor.close()
        conn.close()
        sys.exit(1)

    # ── Step 5: Hash password ─────────────────────────────────────────────
    print("\n  Hashing password (BCrypt work factor 11)...")
    password_hash = hash_password(password, rounds=11)

    # Verify hash immediately
    if not verify_password(password, password_hash):
        print("  ✗  Hash verification failed. Exiting.")
        sys.exit(1)
    print("  ✓  Hash verified.")

    # ── Step 6: Generate IDs and license key ─────────────────────────────
    user_id     = str(uuid.uuid4())
    license_id  = str(uuid.uuid4())
    license_key = generate_license_key(plan, datetime.datetime.now().year)

    # ── Step 7: Confirm before insert ────────────────────────────────────
    print()
    separator("─")
    print("  Review before saving:")
    separator("·")
    print(f"  Name          : {full_name}")
    print(f"  Email         : {email}")
    print(f"  Plan          : {plan}")
    print(f"  Duration      : {months} month(s)")
    print(f"  License Key   : {license_key}")
    separator("─")

    confirm = input("\n  Confirm and save to database? (yes/no) [yes]: ").strip().lower()
    if confirm not in ("yes", "y", ""):
        print("\n  Cancelled. No changes made.")
        cursor.close()
        conn.close()
        sys.exit(0)

    # ── Step 8: Insert into DB ────────────────────────────────────────────
    try:
        insert_user(cursor, user_id, email, password_hash, full_name)
        insert_license(cursor, license_id, user_id, license_key, plan, months)
        conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        print(f"\n  ✗  Database error: {e}")
        cursor.close()
        conn.close()
        sys.exit(1)

    # ── Step 9: Print summary ─────────────────────────────────────────────
    print_summary(user_id, license_id, email, full_name, plan, months, license_key, password_hash)

    # ── Step 10: Optionally print SQL ─────────────────────────────────────
    show_sql = input("\n  Show generated SQL? (yes/no) [no]: ").strip().lower()
    if show_sql in ("yes", "y"):
        print_sql_output(user_id, license_id, email, full_name, password_hash, plan, months, license_key)

    cursor.close()
    conn.close()
    print("\n  Done. You can now log in with these credentials.\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Interrupted. No changes made.\n")
        sys.exit(0)
