from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response
from werkzeug.security import check_password_hash
from functools import wraps
from datetime import date, datetime, timedelta
from database import create_tables, get_connection
import csv, io
from reports import get_dashboard_data, get_sales_report

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
create_tables()

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator

@app.context_processor
def inject_globals():
    return {"today": date.today().isoformat()}

@app.route("/")
def home():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        conn = get_connection()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    data = get_dashboard_data()
    return render_template("dashboard.html", data=data)

@app.route("/products")
@login_required
def products():
    q = request.args.get("q","").strip()
    category = request.args.get("category","").strip()
    conn = get_connection()
    sql = "SELECT * FROM products WHERE name LIKE ?"
    params = [f"%{q}%"]
    if category:
        sql += " AND category=?"
        params.append(category)
    sql += " ORDER BY name"
    rows = conn.execute(sql, params).fetchall()
    categories = conn.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
    conn.close()
    return render_template("products.html", products=rows, categories=categories, q=q, selected_category=category)

@app.route("/products/add", methods=["GET","POST"])
@roles_required("admin")
def add_product():
    if request.method == "POST":
        try:
            name = request.form["name"].strip()
            category = request.form["category"].strip()
            price = float(request.form["unit_price"])
            stock = int(request.form["stock_qty"])
            reorder = int(request.form["reorder_level"])
            expiry = request.form.get("expiry_date") or None
            if not name or not category or price < 0 or stock < 0 or reorder < 0:
                raise ValueError
            conn = get_connection()
            conn.execute("""INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
                            VALUES(?,?,?,?,?,?)""", (name,category,price,stock,reorder,expiry))
            conn.commit(); conn.close()
            flash("Product added successfully.", "success")
            return redirect(url_for("products"))
        except (ValueError, KeyError):
            flash("Please enter valid product details.", "error")
    return render_template("product_form.html", product=None)

@app.route("/products/<int:pid>/edit", methods=["GET","POST"])
@roles_required("admin")
def edit_product(pid):
    conn = get_connection()
    product = conn.execute("SELECT * FROM products WHERE product_id=?", (pid,)).fetchone()
    if not product:
        conn.close(); flash("Product not found.", "error"); return redirect(url_for("products"))
    if request.method == "POST":
        try:
            values = (request.form["name"].strip(), request.form["category"].strip(),
                      float(request.form["unit_price"]), int(request.form["stock_qty"]),
                      int(request.form["reorder_level"]), request.form.get("expiry_date") or None, pid)
            if not values[0] or not values[1] or values[2] < 0 or values[3] < 0 or values[4] < 0:
                raise ValueError
            conn.execute("""UPDATE products SET name=?,category=?,unit_price=?,stock_qty=?,
                            reorder_level=?,expiry_date=? WHERE product_id=?""", values)
            conn.commit(); conn.close()
            flash("Product updated.", "success")
            return redirect(url_for("products"))
        except (ValueError, KeyError):
            flash("Please enter valid product details.", "error")
    conn.close()
    return render_template("product_form.html", product=product)

@app.route("/products/<int:pid>/delete", methods=["POST"])
@roles_required("admin")
def delete_product(pid):
    conn = get_connection()
    used = conn.execute("SELECT COUNT(*) AS n FROM sale_items WHERE product_id=?", (pid,)).fetchone()["n"]
    if used:
        flash("This product has sales history and cannot be deleted. Set its stock to zero instead.", "error")
    else:
        conn.execute("DELETE FROM products WHERE product_id=?", (pid,))
        conn.commit(); flash("Product deleted.", "success")
    conn.close()
    return redirect(url_for("products"))

@app.route("/billing", methods=["GET","POST"])
@roles_required("admin","cashier")
def billing():
    conn = get_connection()
    if request.method == "POST":
        try:
            ids = request.form.getlist("product_id[]")
            quantities = request.form.getlist("quantity[]")
            discount_pct = float(request.form.get("discount", 0))
            if not ids or len(ids) != len(quantities) or not 0 <= discount_pct <= 100:
                raise ValueError("Invalid bill details")
            requested = {}
            for pid_raw, qty_raw in zip(ids, quantities):
                pid, qty = int(pid_raw), int(qty_raw)
                if qty <= 0: raise ValueError("Quantity must be positive")
                requested[pid] = requested.get(pid, 0) + qty
            conn.execute("BEGIN")
            line_items, total = [], 0.0
            for pid, qty in requested.items():
                product = conn.execute("SELECT * FROM products WHERE product_id=?", (pid,)).fetchone()
                if not product: raise ValueError("A selected product does not exist.")
                if qty > product["stock_qty"]:
                    raise ValueError(f"Not enough stock for {product['name']}. Available: {product['stock_qty']}")
                price = float(product["unit_price"])
                line_items.append((product, qty, price))
                total += qty * price
            discount = round(total * discount_pct / 100, 2)
            final = round(total - discount, 2)
            now = datetime.now()
            cur = conn.execute("""INSERT INTO sales(sale_date,sale_time,user_id,total_amount,discount,final_amount)
                                  VALUES(?,?,?,?,?,?)""",
                               (now.date().isoformat(), now.strftime("%H:%M:%S"),
                                session["user_id"], total, discount, final))
            sale_id = cur.lastrowid
            for product, qty, price in line_items:
                conn.execute("INSERT INTO sale_items(sale_id,product_id,quantity,price) VALUES(?,?,?,?)",
                             (sale_id, product["product_id"], qty, price))
                conn.execute("UPDATE products SET stock_qty=stock_qty-? WHERE product_id=?",
                             (qty, product["product_id"]))
            conn.commit()
            conn.close()
            return redirect(url_for("bill", sale_id=sale_id))
        except (ValueError, TypeError) as e:
            conn.rollback(); conn.close()
            flash(str(e) or "Invalid bill.", "error")
            return redirect(url_for("billing"))
    products = conn.execute("SELECT * FROM products WHERE stock_qty>0 ORDER BY name").fetchall()
    conn.close()
    return render_template("billing.html", products=products)

@app.route("/bill/<int:sale_id>")
@login_required
def bill(sale_id):
    conn = get_connection()
    sale = conn.execute("""SELECT s.*,u.username FROM sales s LEFT JOIN users u ON s.user_id=u.user_id
                           WHERE s.sale_id=?""", (sale_id,)).fetchone()
    items = conn.execute("""SELECT p.name,si.quantity,si.price,(si.quantity*si.price) AS line_total
                            FROM sale_items si JOIN products p ON p.product_id=si.product_id
                            WHERE si.sale_id=?""", (sale_id,)).fetchall()
    conn.close()
    if not sale: return "Bill not found", 404
    return render_template("bill.html", sale=sale, items=items)

@app.route("/alerts")
@login_required
def alerts():
    conn = get_connection()
    low = conn.execute("SELECT * FROM products WHERE stock_qty<=reorder_level ORDER BY stock_qty").fetchall()
    expiring = conn.execute("""SELECT * FROM products WHERE expiry_date IS NOT NULL
                               AND expiry_date BETWEEN ? AND ? ORDER BY expiry_date""",
                            (date.today().isoformat(), (date.today()+timedelta(days=15)).isoformat())).fetchall()
    conn.close()
    return render_template("alerts.html", low=low, expiring=expiring)

@app.route("/reports")
@roles_required("admin")
def reports():
    start = request.args.get("start", (date.today()-timedelta(days=30)).isoformat())
    end = request.args.get("end", date.today().isoformat())
    data = get_sales_report(start, end)
    return render_template("reports.html", data=data, start=start, end=end)

@app.route("/export/products.csv")
@roles_required("admin")
def export_products():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM products ORDER BY product_id").fetchall()
    conn.close()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["product_id","name","category","unit_price","stock_qty","reorder_level","expiry_date"])
    for r in rows: writer.writerow(list(r))
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = "attachment; filename=products.csv"
    response.headers["Content-Type"] = "text/csv"
    return response

@app.route("/import/products", methods=["POST"])
@roles_required("admin")
def import_products():
    file = request.files.get("file")
    if not file or not file.filename.lower().endswith(".csv"):
        flash("Please select a CSV file.", "error")
        return redirect(url_for("products"))
    try:
        stream = io.StringIO(file.stream.read().decode("utf-8-sig"))
        reader = csv.DictReader(stream)
        conn = get_connection()
        count = 0
        for row in reader:
            name = row["name"].strip()
            category = row["category"].strip()
            price, stock = float(row["unit_price"]), int(row["stock_qty"])
            reorder = int(row.get("reorder_level") or 10)
            expiry = row.get("expiry_date") or None
            if not name or not category or price < 0 or stock < 0 or reorder < 0:
                raise ValueError
            conn.execute("""INSERT INTO products(name,category,unit_price,stock_qty,reorder_level,expiry_date)
                            VALUES(?,?,?,?,?,?)""", (name,category,price,stock,reorder,expiry))
            count += 1
        conn.commit(); conn.close()
        flash(f"Imported {count} products.", "success")
    except Exception:
        flash("CSV import failed. Check the column names and values.", "error")
    return redirect(url_for("products"))

if __name__ == "__main__":
    app.run(debug=True)
