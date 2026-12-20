import random
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from database import create_tables, get_connection

def seed():
    create_tables()
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("INSERT OR IGNORE INTO users(username,password_hash,role) VALUES(?,?,?)",
                ("admin", generate_password_hash("Admin@123"), "admin"))
    cur.execute("INSERT OR IGNORE INTO users(username,password_hash,role) VALUES(?,?,?)",
                ("cashier", generate_password_hash("Cashier@123"), "cashier"))

    products = [
        ("Rice","Grains",60), ("Wheat Flour","Grains",45), ("Sugar","Grocery",50),
        ("Salt","Grocery",20), ("Milk","Dairy",30), ("Butter","Dairy",55),
        ("Cheese","Dairy",100), ("Apple","Fruits",120), ("Banana","Fruits",40),
        ("Orange","Fruits",80), ("Potato","Vegetables",30), ("Tomato","Vegetables",40),
        ("Onion","Vegetables",35), ("Carrot","Vegetables",45), ("Tea","Beverages",150),
        ("Coffee","Beverages",200), ("Juice","Beverages",80), ("Bread","Bakery",35),
        ("Biscuits","Snacks",25), ("Chips","Snacks",20)
    ]
    existing = cur.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]
    if existing == 0:
        for i in range(50):
            if i < len(products):
                name, category, price = products[i]
            else:
                name = f"Product {i+1}"
                category = random.choice(["Grocery","Fruits","Vegetables","Dairy","Snacks","Beverages"])
                price = random.randint(20, 300)
            expiry = (date.today() + timedelta(days=random.randint(5,365))).isoformat()
            cur.execute("""INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
                           VALUES(?,?,?,?,?,?)""",
                        (name, category, price, random.randint(15,100), 10, expiry))

    supplier_count = cur.execute("SELECT COUNT(*) AS n FROM suppliers").fetchone()["n"]
    if supplier_count == 0:
        for i in range(5):
            cur.execute("INSERT INTO suppliers(name,phone,email) VALUES(?,?,?)",
                        (f"Supplier {i+1}", f"987654321{i}", f"supplier{i+1}@example.com"))

    sales_count = cur.execute("SELECT COUNT(*) AS n FROM sales").fetchone()["n"]
    if sales_count == 0:
        product_ids = [r["product_id"] for r in cur.execute("SELECT product_id FROM products").fetchall()]
        cashier_id = cur.execute("SELECT user_id FROM users WHERE username='cashier'").fetchone()["user_id"]
        for _ in range(500):
            chosen = random.sample(product_ids, random.randint(1,3))
            items, total = [], 0
            for pid in chosen:
                p = cur.execute("SELECT unit_price FROM products WHERE product_id=?", (pid,)).fetchone()
                qty, price = random.randint(1,3), float(p["unit_price"])
                items.append((pid, qty, price))
                total += qty * price
            discount = round(total * 0.05, 2)
            cur.execute("""INSERT INTO sales(sale_date,sale_time,user_id,total_amount,discount,final_amount)
                           VALUES(?,?,?,?,?,?)""",
                        ((date.today()-timedelta(days=random.randint(0,179))).isoformat(),
                         "12:00:00", cashier_id, total, discount, round(total-discount,2)))
            sid = cur.lastrowid
            for pid, qty, price in items:
                cur.execute("INSERT INTO sale_items(sale_id,product_id,quantity,price) VALUES(?,?,?,?)",
                            (sid,pid,qty,price))
    conn.commit()
    conn.close()
    print("Seed complete: demo users, products, suppliers and sales are ready.")

if __name__ == "__main__":
    seed()
