from database import get_connection
from datetime import date, timedelta
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CHART_DIR = BASE_DIR / "static" / "charts"
CHART_DIR.mkdir(parents=True, exist_ok=True)

def get_dashboard_data():
    conn = get_connection()
    revenue = conn.execute("SELECT COALESCE(SUM(final_amount),0) AS v FROM sales").fetchone()["v"]
    bills = conn.execute("SELECT COUNT(*) AS v FROM sales").fetchone()["v"]
    products = conn.execute("SELECT COUNT(*) AS v FROM products").fetchone()["v"]
    low = conn.execute("SELECT COUNT(*) AS v FROM products WHERE stock_qty<=reorder_level").fetchone()["v"]
    daily = conn.execute("""SELECT sale_date, SUM(final_amount) revenue FROM sales
                            WHERE sale_date>=? GROUP BY sale_date ORDER BY sale_date""",
                         ((date.today()-timedelta(days=6)).isoformat(),)).fetchall()
    top = conn.execute("""SELECT p.name, SUM(si.quantity) quantity
                          FROM sale_items si JOIN products p ON p.product_id=si.product_id
                          GROUP BY p.product_id ORDER BY quantity DESC LIMIT 10""").fetchall()
    category = conn.execute("""SELECT p.category, SUM(si.quantity*si.price) revenue
                               FROM sale_items si JOIN products p ON p.product_id=si.product_id
                               GROUP BY p.category ORDER BY revenue DESC""").fetchall()
    conn.close()

    daily_labels = [r["sale_date"] for r in daily]
    daily_values = [round(r["revenue"],2) for r in daily]
    top_labels = [r["name"] for r in top]
    top_values = [r["quantity"] for r in top]
    cat_labels = [r["category"] for r in category]
    cat_values = [round(r["revenue"],2) for r in category]

    plt.figure(figsize=(8,3.5))
    plt.plot(daily_labels, daily_values, marker="o")
    plt.title("Daily Revenue - Last 7 Days")
    plt.xlabel("Date"); plt.ylabel("Revenue (₹)")
    plt.xticks(rotation=25); plt.tight_layout()
    plt.savefig(CHART_DIR/"daily_sales.png"); plt.close()

    plt.figure(figsize=(8,4))
    plt.barh(top_labels[::-1], top_values[::-1])
    plt.title("Top 10 Selling Products")
    plt.xlabel("Quantity Sold"); plt.tight_layout()
    plt.savefig(CHART_DIR/"top_products.png"); plt.close()

    plt.figure(figsize=(7,4))
    if cat_values:
        plt.pie(cat_values, labels=cat_labels, autopct="%1.1f%%", startangle=90)
    else:
        plt.text(0.5,0.5,"No category sales yet",ha="center")
    plt.title("Category-wise Revenue Share")
    plt.tight_layout(); plt.savefig(CHART_DIR/"category_sales.png"); plt.close()

    return {"revenue": round(revenue,2), "bills": bills, "products": products,
            "low_stock": low, "daily_chart": "charts/daily_sales.png",
            "top_chart": "charts/top_products.png", "category_chart": "charts/category_sales.png"}

def get_sales_report(start, end):
    conn = get_connection()
    rows = conn.execute("""SELECT sale_date, COUNT(*) bills, SUM(final_amount) revenue,
                           AVG(final_amount) average_bill
                           FROM sales WHERE sale_date BETWEEN ? AND ?
                           GROUP BY sale_date ORDER BY sale_date""", (start,end)).fetchall()
    top = conn.execute("""SELECT p.name, SUM(si.quantity) quantity, SUM(si.quantity*si.price) revenue
                          FROM sale_items si JOIN products p ON p.product_id=si.product_id
                          JOIN sales s ON s.sale_id=si.sale_id
                          WHERE s.sale_date BETWEEN ? AND ?
                          GROUP BY p.product_id ORDER BY quantity DESC LIMIT 10""", (start,end)).fetchall()
    category = conn.execute("""SELECT p.category, SUM(si.quantity*si.price) revenue
                               FROM sale_items si JOIN products p ON p.product_id=si.product_id
                               JOIN sales s ON s.sale_id=si.sale_id
                               WHERE s.sale_date BETWEEN ? AND ?
                               GROUP BY p.category ORDER BY revenue DESC""", (start,end)).fetchall()
    conn.close()
    return {"rows": rows, "top": top, "category": category,
            "total_revenue": round(sum(r["revenue"] for r in rows),2),
            "total_bills": sum(r["bills"] for r in rows)}
