import bcrypt, pymysql

# Connect to DB
conn = pymysql.connect(host="localhost", user="root", password="vishwa@123",
                       database="resume_db", cursorclass=pymysql.cursors.DictCursor)
cur = conn.cursor()

# Create admin "admin1" with password "Admin@123"
username = "admin1"
password = "Admin@123"
hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

cur.execute("INSERT INTO admins (username, password_hash) VALUES (%s, %s)", (username, hashed))
conn.commit()
cur.close()
conn.close()

print("✅ Admin inserted: username=admin1, password=Admin@123")
