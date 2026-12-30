# ShopEase

## Run on Windows (VS Code)
1. Install Python 3 (tick "Add Python to PATH").
2. Extract the ZIP, then in VS Code use File > Open Folder > ShopEase.
3. Open Terminal > New Terminal and run:

       python -m venv venv
       venv\Scripts\python -m pip install -r requirements.txt
       venv\Scripts\python app.py

4. Open http://127.0.0.1:5000 and register.

Delete shopease.db to reset all data.

## Product photos
Photos load online from loremflickr.com by keyword. They can repeat or be off-topic.
Check them and replace bad ones: save a photo in static/images and update products.image.

## Explaining it in an interview
- app.py holds the routes; database.py creates tables and sample products.
- Passwords are hashed; the session stores the logged-in user.
- `?` placeholders in SQL prevent SQL injection.
- cart, wishlist, orders and reviews link to users and products by ID.
- order_items keeps the price at purchase time.
- Future work: CSRF protection, a real payment gateway, an admin panel.

## Product images

Product images are stored locally in `static/images`. The app updates each saved product's image path at startup using both its product type and its colour (for example, a green kurti uses `green_kurti.webp`). Existing users, orders, cart and wishlist data are not deleted by this image update.
