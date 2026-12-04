# run this one-off in Python terminal
import bcrypt
import mysql.connector

password  = "12345678"   # type exact password here
salt      = bcrypt.gensalt(rounds=11, prefix=b"2a")
new_hash  = bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

print(f"New hash  : {new_hash}")
print(f"Length    : {len(new_hash)}")
print(f"Verify    : {bcrypt.checkpw(password.encode('utf-8'), new_hash.encode('utf-8'))}")

# Then update in MySQL
conn   = mysql.connector.connect(host="localhost", user="root", password="InnoTech@123", database="photoprint")
cursor = conn.cursor()
cursor.execute("UPDATE users SET password_hash = %s WHERE email = %s", 
               (new_hash, "admin@photoprint.com"))
conn.commit()
print(f"Updated rows: {cursor.rowcount}")
cursor.close()
conn.close()