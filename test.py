import psycopg2

conn = psycopg2.connect(
    host="localhost", database="base_ops", user="saad", password="123"
)
print("Connected!")
