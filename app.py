from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import datetime
from werkzeug.utils import secure_filename



app = Flask(__name__)
app.secret_key = "your_secret_key_here"

# ---------------- Database Setup ---------------- #
def get_db():
    return sqlite3.connect(
        "database.db", detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES
    )

def init_db():
    db = get_db()
    cur = db.cursor()
    # Users table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    # Items table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        starting_price REAL NOT NULL,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        end_time TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)
    # Bids table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bids (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(item_id) REFERENCES items(id),
        FOREIGN KEY(user_id) REFERENCES users(id)
    )
    """)
    db.commit()
    db.close()

# Initialize DB
init_db()

# ---------------- Helper Functions ---------------- #
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT id, name, email FROM users WHERE id=?", (uid,))
    user = cur.fetchone()
    db.close()
    if user:
        return {"id": user[0], "name": user[1], "email": user[2]}
    return None

# ---------------- Routes ---------------- #
@app.route("/")
def index():
    user = current_user()
    return render_template("base.html", user=user)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        pw_hash = generate_password_hash(password)
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users (name,email,password_hash) VALUES (?,?,?)",
                        (name,email,pw_hash))
            db.commit()
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except Exception:
            flash("Email already registered.", "danger")
        finally:
            db.close()
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT id, password_hash, name FROM users WHERE email=?", (email,))
        row = cur.fetchone()
        db.close()
        if row and check_password_hash(row[1], password):
            session["user_id"] = row[0]
            session["user_name"] = row[2]
            flash("Logged in successfully!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials!", "danger")
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    db = get_db()
    cur = db.cursor()
    cur.execute("""
    SELECT items.id, items.title, items.description, items.starting_price, items.is_active,
           items.user_id, items.end_time, users.name
    FROM items
    JOIN users ON users.id = items.user_id
    ORDER BY items.is_active DESC, items.created_at DESC
    """)
    items_raw = cur.fetchall()
    db.close()

    # Convert items to dicts
    items = []
    for i in items_raw:
        items.append({
            "id": i[0],
            "title": i[1],
            "description": i[2],
            "starting_price": i[3],
            "is_active": i[4],
            "user_id": i[5],
            "end_time": i[6],
            "seller_name": i[7]
        })
    return render_template("dashboard.html", user=user, items=items)

@app.route("/add_item", methods=["GET","POST"])
def add_item():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        starting_price = float(request.form["starting_price"])
        end_time = request.form.get("end_time") or None
        
        
        
        if end_time:
            try:
                end_time = datetime.datetime.fromisoformat(end_time)
            except:
                end_time = None
        db = get_db()
        cur = db.cursor()
        cur.execute(
            "INSERT INTO items (user_id,title,description,starting_price,end_time) VALUES (?,?,?,?,?)",
            (user["id"], title, description, starting_price, end_time)
        )
        db.commit()
        db.close()
        flash("Item added successfully!", "success")
        return redirect(url_for("dashboard"))
    return render_template("add_item.html", user=user)

@app.route("/auction/<int:item_id>")
def auction(item_id):
    user = current_user()
    db = get_db()
    cur = db.cursor()
    # Fetch item
    cur.execute("""
    SELECT items.id, items.title, items.description, items.starting_price, items.is_active,
           items.user_id, items.end_time, users.name
    FROM items
    JOIN users ON users.id = items.user_id
    WHERE items.id=?
    """, (item_id,))
    item_raw = cur.fetchone()
    if not item_raw:
        db.close()
        flash("Item not found.", "danger")
        return redirect(url_for("dashboard"))

    # Convert item to dict
    item = {
        "id": item_raw[0],
        "title": item_raw[1],
        "description": item_raw[2],
        "starting_price": item_raw[3],
        "is_active": item_raw[4],
        "user_id": item_raw[5],
        "end_time": item_raw[6],
        "seller_name": item_raw[7]
    }

    # Fetch bids
    cur.execute("""
    SELECT bids.amount, bids.created_at, users.name
    FROM bids
    JOIN users ON users.id = bids.user_id
    WHERE item_id=?
    ORDER BY amount DESC, bids.created_at ASC
    """, (item_id,))
    bids = cur.fetchall()

    # Highest bid
    cur.execute("SELECT MAX(amount) FROM bids WHERE item_id=?", (item_id,))
    highest = cur.fetchone()[0]

    db.close()
    return render_template("auction.html", user=user, item=item, bids=bids, highest=highest)

@app.route("/place_bid", methods=["POST"])
def place_bid():
    user = current_user()
    if not user:
        return jsonify({"success": False, "message": "Login required"}), 401

    item_id = request.form.get("item_id")
    amount_str = request.form.get("amount")
    
    if not amount_str:
        return jsonify({"success": False, "message": "Enter a bid amount"}), 400

    try:
        amount = float(amount_str)
    except ValueError:
        return jsonify({"success": False, "message": "Invalid bid amount"}), 400

    db = get_db()
    cur = db.cursor()

    # Get item info
    cur.execute("SELECT starting_price, is_active, end_time FROM items WHERE id=?", (item_id,))
    row = cur.fetchone()
    if not row:
        db.close()
        return jsonify({"success": False, "message": "Item not found"}), 404

    starting_price, is_active, end_time = row

    if not is_active:
        db.close()
        return jsonify({"success": False, "message": "Auction closed"}), 400

    if end_time:
        try:
            end_time_dt = datetime.datetime.fromisoformat(end_time)
            if datetime.datetime.utcnow() > end_time_dt:
                cur.execute("UPDATE items SET is_active=0 WHERE id=?", (item_id,))
                db.commit()
                db.close()
                return jsonify({"success": False, "message": "Auction ended"}), 400
        except:
            pass

    # Get current highest bid
    cur.execute("SELECT MAX(amount) FROM bids WHERE item_id=?", (item_id,))
    highest = cur.fetchone()[0]
    min_allowed = starting_price if highest is None else highest + 0.01
    if amount < min_allowed:
        db.close()
        return jsonify({"success": False, "message": f"Bid must be at least {min_allowed:.2f}"}), 400

    # Insert bid
    cur.execute("INSERT INTO bids (item_id, user_id, amount) VALUES (?,?,?)",
                (item_id, user["id"], amount))
    db.commit()

    # Return bid info for frontend
    bid_time = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    db.close()
    return jsonify({
        "success": True,
        "message": "Bid placed successfully!",
        "bid": {
            "user_name": user["name"],
            "amount": f"{amount:.2f}",
            "time": bid_time
        }
    })

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))


# ---------------- Run App ---------------- #
if __name__ == "__main__":
    app.run(debug=True)
