import random
import sqlite3

DB = "shopease.db"
COLORS = ["Green", "Blue", "Black", "Pink", "White", "Red"]
STYLES = ["Classic", "Trendy", "Elegant", "Daily", "Premium", "Festive"]

# category, type, photo keyword, how many, base price, sizes
CATALOG = [
    ("Women's Ethnic Wear", "Kurti", "kurti", 24, 349, "S,M,L,XL"),
    ("Women's Ethnic Wear", "Saree", "saree", 6, 599, ""),
    ("Women's Western Wear", "Jeans", "jeans", 24, 499, "28,30,32,34"),
    ("Women's Western Wear", "Top", "blouse", 6, 249, "S,M,L,XL"),
    ("Men's Fashion", "Shirt", "shirt", 8, 399, "S,M,L,XL"),
    ("Men's Fashion", "T-Shirt", "tshirt", 8, 249, "S,M,L,XL"),
    ("Kids Fashion", "Kids Dress", "kidswear", 8, 299, "2-3Y,4-5Y,6-7Y"),
    ("Jewellery", "Earrings", "earrings", 8, 149, ""),
    ("Beauty & Personal Care", "Lipstick", "lipstick", 8, 129, ""),
    ("Footwear", "Shoes", "shoes", 24, 449, "6,7,8,9"),
    ("Bags & Accessories", "Handbag", "handbag", 8, 399, ""),
    ("Home & Kitchen", "Cookware Set", "cookware", 8, 699, ""),
    ("Electronics", "Keyboard", "keyboard", 6, 549, ""),
    ("Electronics", "Headphones", "headphones", 6, 799, ""),
]


COLORS_LOWER = {"green", "blue", "black", "pink", "white", "red"}

IMAGE_TYPES = {
    "Kurti": "kurti", "Saree": "saree", "Jeans": "jeans", "Top": "top",
    "Shirt": "shirt", "T-Shirt": "tshirt", "Kids Dress": "kids_dress",
    "Earrings": "earrings", "Lipstick": "lipstick", "Shoes": "shoes",
    "Handbag": "handbag", "Cookware Set": "cookware_set",
    "Keyboard": "keyboard", "Headphones": "headphones",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, mobile TEXT UNIQUE, password TEXT);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, type TEXT,
  image TEXT, mrp INTEGER, price INTEGER, discount INTEGER, rating REAL, description TEXT,
  sizes TEXT, color TEXT, stock INTEGER);
CREATE TABLE IF NOT EXISTS cart(id INTEGER PRIMARY KEY, user_id INTEGER, product_id INTEGER, size TEXT, qty INTEGER);
CREATE TABLE IF NOT EXISTS wishlist(user_id INTEGER, product_id INTEGER, UNIQUE(user_id, product_id));
CREATE TABLE IF NOT EXISTS addresses(id INTEGER PRIMARY KEY, user_id INTEGER, address TEXT);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INTEGER, name TEXT, mobile TEXT,
  address TEXT, total INTEGER, payment TEXT, status TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER,
  name TEXT, price INTEGER, qty INTEGER, size TEXT);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, user_id INTEGER, product_id INTEGER,
  rating INTEGER, comment TEXT, created TEXT);
"""

def get_db():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row  # lets us write row["name"]
    return db

def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    if db.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        rows = []
        for category, kind, word, count, base, sizes in CATALOG:
            for i in range(count):
                color = random.choice(COLORS)
                name = f"{color} {STYLES[i % 6]} {kind} {i + 1}"
                price = base + random.randrange(0, 400, 10)
                discount = random.randrange(20, 65, 5)
                mrp = round(price * 100 / (100 - discount))
                image = f"https://loremflickr.com/400/500/{word}?lock={len(rows) + 1}"
                text = f"{name} from our {category} range. Comfortable, good quality and easy to use."
                rows.append((name, category, kind, image, mrp, price, discount,
                             round(random.uniform(3.4, 4.9), 1), text, sizes, color,
                             random.randint(8, 60)))
        random.shuffle(rows)  # mix categories on the homepage
        db.executemany("""INSERT INTO products(name,category,type,image,mrp,price,discount,rating,
                       description,sizes,color,stock) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", rows)
    # Refresh every saved product image using both its product type and colour.
    # This also updates products in an existing shopease.db without deleting user data.
    for product in db.execute("SELECT id, type, color FROM products").fetchall():
        image_type = IMAGE_TYPES.get(product["type"])
        color = (product["color"] or "").strip().lower()
        if image_type and color in COLORS_LOWER:
            image_path = f"/static/images/{color}_{image_type}.webp"
            db.execute("UPDATE products SET image = ? WHERE id = ?", (image_path, product["id"]))
    db.commit()
    db.close()
