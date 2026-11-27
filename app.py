
import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "change-this-development-key"
)

db_url = os.environ.get("DATABASE_URL", "sqlite:///ecommerce.db")

app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Azure MySQL secure TLS connection
if db_url.startswith("mysql"):
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "connect_args": {
            "ssl_ca": "/app/DigiCertGlobalRootG2.crt.pem",
            "ssl_verify_cert": True,
            "ssl_verify_identity": True
        }
    }

db = SQLAlchemy(app)


# DATABASE TABLES

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="customer", nullable=False)


class Store(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(20), nullable=False)
    brand = db.Column(db.String(80), default="")
    price = db.Column(db.Float, nullable=False)
    store_id = db.Column(db.Integer, db.ForeignKey("store.id"), nullable=False)
    specifications = db.Column(db.Text, default="")
    image_url = db.Column(db.String(500), default="")


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Float, nullable=False)
    payment_method = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(30), default="Placed")


# LOGIN AND ACCESS CONTROL

def current_user():
    if "user_id" not in session:
        return None
    return db.session.get(User, session["user_id"])


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in first.")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user().role not in roles:
                return "Access denied", 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator


# CUSTOMER ROUTES

@app.route("/")
def home():
    stores = Store.query.order_by(Store.id).all()
    products = Product.query.order_by(Product.id.desc()).all()
    return render_template(
        "index.html",
        stores=stores,
        products=products,
        user=current_user()
    )
@app.route("/store/<int:store_id>")
def store_products(store_id):
    store = db.session.get(Store, store_id)

    if not store:
        return "Store not found", 404

    products = Product.query.filter_by(
        store_id=store_id
    ).order_by(Product.id.desc()).all()

    return render_template(
        "store.html",
        store=store,
        products=products,
        user=current_user()
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if User.query.filter_by(email=email).first():
            flash("Email already registered.")
        else:
            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role="customer"
            )
            db.session.add(user)
            db.session.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(
            email=request.form["email"].strip().lower()
        ).first()

        if user and check_password_hash(
            user.password_hash, request.form["password"]
        ):
            session["user_id"] = user.id
            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# SHOPPING CART

@app.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required
def cart_add(product_id):
    product = db.session.get(Product, product_id)

    if not product:
        return "Product not found", 404

    cart = session.get("cart", {})
    key = str(product_id)
    cart[key] = int(cart.get(key, 0)) + 1
    session["cart"] = cart

    flash("Added to cart.")
    return redirect(url_for("home"))


@app.route("/cart")
@login_required
def cart():
    items = []
    total = 0

    for pid, qty in session.get("cart", {}).items():
        product = db.session.get(Product, int(pid))

        if product:
            line = product.price * int(qty)
            items.append((product, int(qty), line))
            total += line

    return render_template("cart.html", items=items, total=total)


# CHECKOUT AND ORDERS

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    cart_data = session.get("cart", {})

    if not cart_data:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))

    payment = request.form.get(
        "payment_method", "Cash on Delivery"
    )

    if payment not in ["Cash on Delivery", "Demo UPI", "Demo Card"]:
        return "Invalid payment method", 400

    for pid, qty in cart_data.items():
        product = db.session.get(Product, int(pid))

        if product:
            db.session.add(
                Order(
                    user_id=current_user().id,
                    product_name=product.name,
                    quantity=int(qty),
                    total=product.price * int(qty),
                    payment_method=payment
                )
            )

    db.session.commit()
    session["cart"] = {}

    flash("Demo order placed successfully.")
    return redirect(url_for("orders"))


@app.route("/orders")
@login_required
def orders():
    records = Order.query.filter_by(
        user_id=current_user().id
    ).order_by(Order.id.desc()).all()

    return render_template("orders.html", orders=records)


# EMPLOYEE PRODUCT MANAGEMENT

@app.route("/employee/products", methods=["GET", "POST"])
@role_required("employee", "admin")
def manage_products():
    if request.method == "POST":
        product = Product(
            name=request.form["name"],
            category=request.form["category"],
            brand=request.form.get("brand", ""),
            price=float(request.form["price"]),
            store_id=int(request.form["store_id"]),
            specifications=request.form.get("specifications", ""),
            image_url=request.form.get("image_url", "")
        )

        db.session.add(product)
        db.session.commit()
        flash("Product added.")

    return render_template(
        "manage_products.html",
        products=Product.query.all(),
        stores=Store.query.all()
    )


# ADMIN

@app.route("/admin")
@role_required("admin")
def admin():
    return (
        f"Admin dashboard: {User.query.count()} users, "
        f"{Product.query.count()} products, "
        f"{Order.query.count()} orders."
    )


# DATABASE INITIALIZATION

@app.cli.command("init-db")
def init_db():
    db.create_all()

    for name in ["Hyderabad", "Bengaluru", "Chennai", "Mumbai", "Delhi"]:
        if not Store.query.filter_by(name=name).first():
            db.session.add(Store(name=name))

    db.session.commit()

    admin_email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL")
    admin_password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD")

    if admin_email and admin_password:
        if not User.query.filter_by(email=admin_email).first():
            db.session.add(
                User(
                    name="Administrator",
                    email=admin_email,
                    password_hash=generate_password_hash(admin_password),
                    role="admin"
                )
            )
            db.session.commit()

    print("Database initialized. Five stores are ready.")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
