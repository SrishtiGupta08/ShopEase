from datetime import date
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from database import CATALOG, COLORS, get_db, init_db

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
init_db()

CATEGORIES = list(dict.fromkeys(row[0] for row in CATALOG))
TYPES = [row[1] for row in CATALOG]
SIZES = list(dict.fromkeys(s for row in CATALOG for s in row[5].split(",") if s))
SORTS = {"relevance": ("Relevance", "id"), "low": ("Price: Low to High", "price"),
         "high": ("Price: High to Low", "price DESC"), "new": ("New Arrivals", "id DESC"),
         "rated": ("Top Rated", "rating DESC")}

# ---------- helpers ----------
def query(sql, args=()):
    """Run a SELECT and return all rows."""
    return g.db.execute(sql, args).fetchall()

def run(sql, args=()):
    """Run INSERT / UPDATE / DELETE and save."""
    cur = g.db.execute(sql, args)
    g.db.commit()
    return cur.lastrowid

def get_product(pid):
    rows = query("SELECT * FROM products WHERE id=?", (pid,))
    if not rows:
        abort(404)
    return rows[0]

def back():
    return redirect(request.referrer or url_for("home"))

@app.before_request
def open_db_and_check_login():
    g.db = get_db()
    if request.endpoint not in ("login", "register", "static") and "user_id" not in session:
        return redirect(url_for("register"))

@app.teardown_request
def close_db(error):
    if "db" in g:
        g.db.close()

@app.context_processor
def shared_data():
    return {"categories": CATEGORIES, "types": TYPES}

# ---------- login ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        mobile = request.form["mobile"].strip()
        password = request.form["password"]
        if not name or len(mobile) != 10 or not mobile.isdigit() or len(password) < 6:
            flash("Enter your name, a 10-digit mobile number and a password of 6+ characters.")
        elif query("SELECT id FROM users WHERE mobile=?", (mobile,)):
            flash("This mobile number is already registered. Please log in.")
        else:
            uid = run("INSERT INTO users(name,mobile,password) VALUES(?,?,?)",
                      (name, mobile, generate_password_hash(password)))
            session.update(user_id=uid, name=name, mobile=mobile)
            return redirect(url_for("home"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        users = query("SELECT * FROM users WHERE mobile=?", (request.form["mobile"].strip(),))
        if users and check_password_hash(users[0]["password"], request.form["password"]):
            u = users[0]
            session.update(user_id=u["id"], name=u["name"], mobile=u["mobile"])
            return redirect(url_for("home"))
        flash("Wrong mobile number or password.")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# ---------- shopping ----------
@app.route("/")
def home():
    sections, shown = [], []
    for title, order in [("Trending products", "discount DESC"), ("Best sellers", "stock"),
                         ("Top rated", "rating DESC"), ("New arrivals", "id DESC"),
                         ("Products for you", "RANDOM()")]:
        marks = ",".join("?" * len(shown)) or "0"
        rows = query(f"SELECT * FROM products WHERE id NOT IN ({marks}) ORDER BY {order} LIMIT 6", shown)
        shown += [r["id"] for r in rows]
        sections.append((title, rows))
    return render_template("home.html", sections=sections)

@app.route("/products")
def products():
    a = request.args
    where, args = ["1=1"], []
    q = a.get("q", "").strip()
    if q:
        # match the start of a word, so "men" does not match "Women"
        word = "% " + (q.rstrip("sS") or q) + "%"
        where.append("(' '||name LIKE ? OR ' '||category LIKE ?)")
        args += [word, word]
    for field, condition in [("category", "category=?"), ("color", "color=?"),
                             ("min", "price>=?"), ("max", "price<=?"),
                             ("rating", "rating>=?"), ("discount", "discount>=?")]:
        value = a.get(field, "")
        if value:
            where.append(condition)
            args.append(float(value) if field in ("min", "max", "rating", "discount") and value.replace(".", "", 1).isdigit() else value)
    if a.get("size"):
        where.append("','||sizes||',' LIKE ?")
        args.append(f"%,{a['size']},%")
    order = SORTS.get(a.get("sort"), SORTS["relevance"])[1]
    items = query(f"SELECT * FROM products WHERE {' AND '.join(where)} ORDER BY {order}", args)
    related = []
    if q and items:
        ids = [r["id"] for r in items]
        marks = ",".join("?" * len(ids))
        related = query(f"SELECT * FROM products WHERE category=? AND id NOT IN ({marks}) LIMIT 6",
                        [items[0]["category"]] + ids)
    return render_template("products.html", items=items, related=related, q=q,
                           sorts=SORTS, sizes=SIZES, colors=COLORS)

@app.route("/product/<int:pid>")
def detail(pid):
    p = get_product(pid)
    similar = query("SELECT * FROM products WHERE type=? AND id!=? LIMIT 6", (p["type"], pid))
    reviews = query("""SELECT r.*, u.name FROM reviews r JOIN users u ON u.id=r.user_id
                    WHERE product_id=? ORDER BY r.id DESC""", (pid,))
    return render_template("detail.html", p=p, similar=similar, reviews=reviews)

@app.route("/review/<int:pid>", methods=["POST"])
def review(pid):
    get_product(pid)
    rating = request.form.get("rating", 0, type=int)
    comment = request.form.get("comment", "").strip()
    if 1 <= rating <= 5 and comment:
        run("INSERT INTO reviews(user_id,product_id,rating,comment,created) VALUES(?,?,?,?,?)",
            (session["user_id"], pid, rating, comment, str(date.today())))
        run("""UPDATE products SET rating=(SELECT ROUND(AVG(rating),1) FROM reviews
            WHERE product_id=?) WHERE id=?""", (pid, pid))
    return redirect(url_for("detail", pid=pid))

# ---------- wishlist ----------
@app.route("/wishlist")
def wishlist():
    items = query("""SELECT p.* FROM wishlist w JOIN products p ON p.id=w.product_id
                  WHERE w.user_id=?""", (session["user_id"],))
    return render_template("saved.html", page="wishlist", items=items)

@app.route("/wishlist/<action>/<int:pid>", methods=["POST"])
def change_wishlist(action, pid):
    get_product(pid)
    if action == "add":
        run("INSERT OR IGNORE INTO wishlist VALUES(?,?)", (session["user_id"], pid))
        flash("Added to wishlist.")
    else:
        run("DELETE FROM wishlist WHERE user_id=? AND product_id=?", (session["user_id"], pid))
    return back()

# ---------- cart ----------
def cart_rows(item=None):
    sql = """SELECT c.id AS cid, c.qty, c.size, p.* FROM cart c
          JOIN products p ON p.id=c.product_id WHERE c.user_id=?"""
    args = [session["user_id"]]
    if item:
        sql += " AND c.id=?"
        args.append(item)
    return query(sql, args)

@app.route("/cart")
def cart():
    items = cart_rows()
    total = sum(i["price"] * i["qty"] for i in items)
    subtotal = sum(i["mrp"] * i["qty"] for i in items)
    return render_template("saved.html", page="cart", items=items, total=total, subtotal=subtotal)

@app.route("/cart/add/<int:pid>", methods=["POST"])
def add_to_cart(pid):
    p = get_product(pid)
    size = request.form.get("size", "")
    if p["sizes"] and size not in p["sizes"].split(","):
        flash("Choose a size first.")
        return redirect(url_for("detail", pid=pid))
    qty = max(1, request.form.get("qty", 1, type=int))
    found = query("SELECT * FROM cart WHERE user_id=? AND product_id=? AND size=?",
                  (session["user_id"], pid, size))
    if found:
        cid = found[0]["id"]
        run("UPDATE cart SET qty=? WHERE id=?", (min(found[0]["qty"] + qty, p["stock"]), cid))
    else:
        cid = run("INSERT INTO cart(user_id,product_id,size,qty) VALUES(?,?,?,?)",
                  (session["user_id"], pid, size, min(qty, p["stock"])))
    if request.form.get("from_wishlist"):
        run("DELETE FROM wishlist WHERE user_id=? AND product_id=?", (session["user_id"], pid))
    if request.form.get("buy"):
        return redirect(url_for("checkout", item=cid))
    flash("Added to cart.")
    return redirect(url_for("cart"))

@app.route("/cart/<action>/<int:cid>", methods=["POST"])
def change_cart(action, cid):
    mine = (cid, session["user_id"])
    if action == "plus":
        run("""UPDATE cart SET qty=qty+1 WHERE id=? AND user_id=?
            AND qty < (SELECT stock FROM products WHERE id=cart.product_id)""", mine)
    elif action == "minus":
        run("UPDATE cart SET qty=qty-1 WHERE id=? AND user_id=? AND qty>1", mine)
    else:
        run("DELETE FROM cart WHERE id=? AND user_id=?", mine)
    return redirect(url_for("cart"))

# ---------- checkout and orders ----------
@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    uid = session["user_id"]
    item = request.args.get("item", type=int)
    items = cart_rows(item)
    if not items:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))
    total = sum(i["price"] * i["qty"] for i in items)
    if request.method == "POST":
        chosen = query("SELECT * FROM addresses WHERE id=? AND user_id=?",
                       (request.form.get("address_id"), uid))
        payment = request.form.get("payment")
        if not chosen or payment not in ("Cash on Delivery", "UPI Demo", "Online Demo"):
            flash("Save and select an address, then choose a payment option.")
        elif any(i["qty"] > i["stock"] for i in items):
            flash("Some items do not have enough stock.")
        else:
            status = "Placed" if payment == "Cash on Delivery" else "Placed (demo payment)"
            oid = run("""INSERT INTO orders(user_id,name,mobile,address,total,payment,status,created)
                      VALUES(?,?,?,?,?,?,?,?)""", (uid, session["name"], session["mobile"],
                      chosen[0]["address"], total, payment, status, str(date.today())))
            for i in items:
                run("INSERT INTO order_items(order_id,product_id,name,price,qty,size) VALUES(?,?,?,?,?,?)",
                    (oid, i["id"], i["name"], i["price"], i["qty"], i["size"]))
                run("UPDATE products SET stock=stock-? WHERE id=?", (i["qty"], i["id"]))
                run("DELETE FROM cart WHERE id=?", (i["cid"],))
            flash(f"Order confirmed! Your order ID is SE{oid:05d}.")
            return redirect(url_for("orders"))
    addresses = query("SELECT * FROM addresses WHERE user_id=?", (uid,))
    return render_template("checkout.html", items=items, total=total, addresses=addresses)

@app.route("/address", methods=["POST"])
def save_address():
    text = request.form.get("address", "").strip()
    aid = request.form.get("id")
    if text and aid:
        run("UPDATE addresses SET address=? WHERE id=? AND user_id=?", (text, aid, session["user_id"]))
    elif text:
        run("INSERT INTO addresses(user_id,address) VALUES(?,?)", (session["user_id"], text))
    return back()

@app.route("/orders")
def orders():
    result = []
    for o in query("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (session["user_id"],)):
        result.append((o, query("SELECT * FROM order_items WHERE order_id=?", (o["id"],))))
    return render_template("orders.html", orders=result)

if __name__ == "__main__":
    app.run(debug=True)
