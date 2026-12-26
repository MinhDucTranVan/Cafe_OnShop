import os
import re
import json
from hashlib import sha256

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify

from models import db, User, Category, Product, Order, OrderItem, seed_initial_data
from sqlalchemy.exc import SQLAlchemyError
from auth import auth
from admin import admin_bp

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "secret_key_cafe_onshop")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///cafe_onshop.db"
)

db.init_app(app)
app.register_blueprint(auth)
app.register_blueprint(admin_bp)

with app.app_context():
    db.create_all()
    seed_initial_data()


def get_current_user() -> User | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


@app.context_processor
def inject_globals():

    # Lấy số lượng sản phẩm trong Session
    raw_cart = session.get("cart", [])

    cart_count = 0

    if isinstance(raw_cart, list):

        for item in raw_cart:

            if not isinstance(item, dict):
                continue

            try:
                quantity = int(item.get("quantity", 0))
            except (TypeError, ValueError):
                continue

            if quantity > 0:
                cart_count += quantity

    return {
        "current_user": get_current_user(),
        "cart_count": cart_count
    }


@app.template_filter("vnd")
def format_vnd(value: int) -> str:
    return f"{value:,}".replace(",", ".") + "đ"


# === NHÓM TRẠNG THÁI ĐƠN HÀNG ===

def get_order_status_group(status):

    status = (status or "").strip().lower()

    # Đơn đã hủy
    if "hủy" in status or "huỷ" in status:
        return "cancelled"

    # Đơn hoàn thành
    if (
        "hoàn thành" in status
        or "hoan thanh" in status
        or "đã giao" in status
        or "da giao" in status
    ):
        return "completed"

    # Đơn chờ xác nhận
    if "chờ" in status or "cho" in status:
        return "pending"

    # Các trạng thái còn lại
    return "processing"


@app.template_filter("order_status_group")
def order_status_group_filter(status):

    return get_order_status_group(status)


# === BẮT ĐẦU: XỬ LÝ GIỎ HÀNG ===

def make_cart_key(item):
    """
    Tạo mã nhận diện một dòng sản phẩm trong giỏ.
    Cùng sản phẩm nhưng khác tùy chỉnh sẽ có mã khác nhau.
    """

    data = [
        item["product_id"],
        item["size"],
        item["duong"],
        item["da"],
        item["topping"]
    ]

    raw_data = json.dumps(
        data,
        ensure_ascii=False,
        separators=(",", ":")
    )

    return sha256(raw_data.encode("utf-8")).hexdigest()


def clean_cart_option(value, default, max_length):
    """
    Chuẩn hóa thông tin tùy chỉnh sản phẩm.
    """

    if value is None:
        return default

    value = str(value).strip()

    if not value:
        return default

    return value[:max_length]


def get_session_cart():
    """
    Đọc và kiểm tra dữ liệu giỏ hàng trong Session.
    Không lưu giá sản phẩm trong Session.
    """

    raw_cart = session.get("cart", [])

    if not isinstance(raw_cart, list):
        raw_cart = []

    cart = []

    for item in raw_cart:

        if not isinstance(item, dict):
            continue

        try:
            product_id = int(item.get("product_id"))
            quantity = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            continue

        if quantity < 1 or quantity > 99:
            continue

        product = db.session.get(Product, product_id)

        if product is None:
            continue

        cart_item = {
            "product_id": product_id,
            "size": clean_cart_option(
                item.get("size"), "M", 10
            ),
            "duong": clean_cart_option(
                item.get("duong"), "100%", 20
            ),
            "da": clean_cart_option(
                item.get("da"), "100%", 20
            ),
            "topping": clean_cart_option(
                item.get("topping"), "Không", 100
            ),
            "quantity": quantity
        }

        cart.append(cart_item)

    # Ghi lại Session sau khi loại bỏ dữ liệu không hợp lệ
    session["cart"] = cart

    return cart


def get_cart_summary():
    """
    Tính tổng tiền và tạo dữ liệu trả về cho giao diện.
    Giá luôn được lấy từ database.
    """

    cart = get_session_cart()

    items = []
    subtotal = 0
    item_count = 0

    for item in cart:

        product = db.session.get(
            Product,
            item["product_id"]
        )

        if product is None:
            continue

        quantity = item["quantity"]
        unit_price = int(product.price or 0)

        line_total = unit_price * quantity

        subtotal += line_total
        item_count += quantity

        items.append({
            "key": make_cart_key(item),

            "product_id": product.id,
            "name": product.name,
            "image_url": product.image_url,

            "size": item["size"],
            "duong": item["duong"],
            "da": item["da"],
            "topping": item["topping"],

            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": line_total,

            "is_available": product.is_available
        })

    return {
        "success": True,
        "items": items,
        "line_count": len(items),
        "item_count": item_count,
        "subtotal": subtotal,
        "subtotal_text": format_vnd(subtotal)
    }

# === KẾT THÚC: XỬ LÝ GIỎ HÀNG ===


# === BẮT ĐẦU: TRANG CHỦ ===
@app.route("/")
def index():
    category_id = request.args.get("category_id", type=int)
    keyword = (request.args.get("q") or "").strip()

    query = Product.query.filter_by(is_available=True)
    if category_id:
        query = query.filter_by(category_id=category_id)
    if keyword:
        query = query.filter(Product.name.ilike(f"%{keyword}%"))

    products = query.order_by(Product.id.asc()).all()
    categories = Category.query.order_by(Category.id.asc()).all()
    return render_template(
        "index.html",
        products=products,
        categories=categories,
        selected_category=category_id,
        keyword=keyword,
    )
# === KẾT THÚC: TRANG CHỦ ===


# === BẮT ĐẦU: API GIỎ HÀNG ===

# Lấy thông tin giỏ hàng
@app.route("/api/cart", methods=["GET"])
def api_get_cart():

    return jsonify(get_cart_summary())


# Thêm sản phẩm vào giỏ hàng
@app.route("/api/cart/add/<int:product_id>", methods=["POST"])
def api_add_to_cart(product_id):

    product = db.session.get(Product, product_id)

    if product is None:
        return jsonify({
            "success": False,
            "error": "Không tìm thấy sản phẩm."
        }), 404

    if not product.is_available:
        return jsonify({
            "success": False,
            "error": "Sản phẩm hiện không kinh doanh."
        }), 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        data = {}

    try:
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "error": "Số lượng không hợp lệ."
        }), 400

    if quantity < 1 or quantity > 99:
        return jsonify({
            "success": False,
            "error": "Số lượng phải từ 1 đến 99."
        }), 400

    # Thông tin tùy chỉnh
    new_item = {
        "product_id": product_id,

        "size": clean_cart_option(
            data.get("size"), "M", 10
        ),

        "duong": clean_cart_option(
            data.get("duong"), "100%", 20
        ),

        "da": clean_cart_option(
            data.get("da"), "100%", 20
        ),

        "topping": clean_cart_option(
            data.get("topping"), "Không", 100
        ),

        "quantity": quantity
    }

    cart = get_session_cart()

    new_key = make_cart_key(new_item)

    existing_item = None

    # Kiểm tra sản phẩm đã tồn tại với cùng tùy chỉnh chưa
    for item in cart:

        if make_cart_key(item) == new_key:
            existing_item = item
            break

    if existing_item:

        existing_item["quantity"] = min(
            99,
            existing_item["quantity"] + quantity
        )

    else:

        cart.append(new_item)

    session["cart"] = cart

    return jsonify(get_cart_summary())


# Cập nhật số lượng sản phẩm
@app.route("/api/cart/update", methods=["POST"])
def api_update_cart():

    data = request.get_json(silent=True) or {}

    key = str(data.get("key", ""))

    try:
        quantity = int(data.get("quantity"))
    except (TypeError, ValueError):
        return jsonify({
            "success": False,
            "error": "Số lượng không hợp lệ."
        }), 400

    if not key or quantity < 1 or quantity > 99:
        return jsonify({
            "success": False,
            "error": "Thông tin cập nhật không hợp lệ."
        }), 400

    cart = get_session_cart()

    for item in cart:

        if make_cart_key(item) == key:

            item["quantity"] = quantity

            session["cart"] = cart

            return jsonify(get_cart_summary())

    return jsonify({
        "success": False,
        "error": "Không tìm thấy sản phẩm trong giỏ hàng."
    }), 404


# Xóa một sản phẩm khỏi giỏ hàng
@app.route("/api/cart/remove", methods=["POST"])
def api_remove_from_cart():

    data = request.get_json(silent=True) or {}

    key = str(data.get("key", ""))

    if not key:
        return jsonify({
            "success": False,
            "error": "Thiếu mã sản phẩm."
        }), 400

    cart = get_session_cart()

    new_cart = [
        item for item in cart
        if make_cart_key(item) != key
    ]

    if len(new_cart) == len(cart):
        return jsonify({
            "success": False,
            "error": "Không tìm thấy sản phẩm."
        }), 404

    session["cart"] = new_cart

    return jsonify(get_cart_summary())


# Xóa toàn bộ giỏ hàng
@app.route("/api/cart/clear", methods=["POST"])
def api_clear_cart():

    session["cart"] = []

    return jsonify(get_cart_summary())

# === KẾT THÚC: API GIỎ HÀNG ===


# === TRANG GIỎ HÀNG ===

@app.route("/cart")
def cart():

    cart_data = get_cart_summary()

    return render_template(
        "cart.html",
        **cart_data
    )


# === TRANG XÁC NHẬN VÀ XỬ LÝ ĐẶT HÀNG ===

@app.route("/checkout", methods=["GET", "POST"])
def checkout():

    cart_data = get_cart_summary()
    items = cart_data["items"]

    if not items:
        flash("Giỏ hàng của bạn đang trống.", "warning")
        return redirect(url_for("cart"))

    user = get_current_user()

    form_data = {
        "hoten": user.hoten if user else "",
        "sodienthoai": user.sodienthoai if user else "",
        "email": user.email if user else "",
        "diachi": user.diachi if user else "",
        "khuvuc": "Trung tâm TP. Huế",
        "ghichu": ""
    }

    errors = {}

    # ==============================
    # POST: XỬ LÝ ĐẶT HÀNG
    # ==============================

    if request.method == "POST":

        form_data = {
            "hoten": (request.form.get("hoten") or "").strip(),
            "sodienthoai": (
                request.form.get("sodienthoai") or ""
            ).strip(),
            "email": (request.form.get("email") or "").strip(),
            "diachi": (request.form.get("diachi") or "").strip(),
            "khuvuc": (request.form.get("khuvuc") or "").strip(),
            "ghichu": (request.form.get("ghichu") or "").strip()
        }

        hoten = form_data["hoten"]
        sodienthoai = form_data["sodienthoai"]
        email = form_data["email"]
        diachi = form_data["diachi"]
        khuvuc = form_data["khuvuc"]
        ghichu = form_data["ghichu"]

        # Kiểm tra thông tin
        if not hoten:
            errors["hoten"] = "Vui lòng nhập họ tên."

        elif len(hoten) > 100:
            errors["hoten"] = "Họ tên không được vượt quá 100 ký tự."

        if not re.fullmatch(r"0\d{9}", sodienthoai):
            errors["sodienthoai"] = (
                "Số điện thoại phải gồm 10 chữ số và bắt đầu bằng 0."
            )

        if email and len(email) > 100:
            errors["email"] = "Email không được vượt quá 100 ký tự."

        if not diachi:
            errors["diachi"] = "Vui lòng nhập địa chỉ nhận hàng."

        elif len(diachi) > 255:
            errors["diachi"] = "Địa chỉ không được vượt quá 255 ký tự."

        if not khuvuc:
            errors["khuvuc"] = "Vui lòng nhập khu vực giao hàng."

        elif len(khuvuc) > 50:
            errors["khuvuc"] = "Khu vực không được vượt quá 50 ký tự."

        if len(ghichu) > 1000:
            errors["ghichu"] = "Ghi chú không được vượt quá 1000 ký tự."

        # Kiểm tra lại sản phẩm và giá từ database
        order_products = []
        subtotal = 0

        for item in items:

            product = db.session.get(
                Product,
                item["product_id"]
            )

            if product is None or not product.is_available:
                errors["cart"] = (
                    "Có sản phẩm không còn kinh doanh. "
                    "Vui lòng kiểm tra lại giỏ hàng."
                )
                break

            quantity = item["quantity"]
            unit_price = int(product.price or 0)

            if quantity < 1 or quantity > 99:
                errors["cart"] = "Số lượng sản phẩm không hợp lệ."
                break

            line_total = unit_price * quantity

            subtotal += line_total

            order_products.append({
                "product": product,
                "item": item,
                "quantity": quantity,
                "unit_price": unit_price
            })

        # Nếu hợp lệ, tiến hành tạo đơn
        if not errors:

            # CHƯA CÓ QUY TẮC TÍNH PHÍ GIAO HÀNG
            # Tạm thời để 0đ, cần thống nhất với nhóm sau.
            shipping_fee = 0

            total = subtotal + shipping_fee

            try:

                # Tạo đơn hàng
                new_order = Order(
                    user_id=user.id if user else None,

                    hoten=hoten,
                    sodienthoai=sodienthoai,
                    email=email,
                    diachi=diachi,

                    hinhthuc_nhan="Giao nội thành Huế",
                    khuvuc=khuvuc,
                    ghichu=ghichu,

                    thanhtoan="Thanh toán sau khi nhận hàng",

                    tamtinh=subtotal,
                    phigiaohang=shipping_fee,
                    tongtien=total,

                    trangthai="Chờ xác nhận"
                )

                db.session.add(new_order)

                # Lưu đơn trước để nhận ID
                db.session.flush()

                # Tạo chi tiết đơn hàng
                for entry in order_products:

                    item = entry["item"]

                    order_item = OrderItem(
                        order_id=new_order.id,
                        product_id=entry["product"].id,

                        size=item["size"],
                        duong=item["duong"],
                        da=item["da"],
                        topping=item["topping"],

                        soluong=entry["quantity"],
                        dongia=entry["unit_price"]
                    )

                    db.session.add(order_item)

                # Lưu toàn bộ đơn hàng và chi tiết
                db.session.commit()

                # Nếu khách chưa đăng nhập, lưu mã đơn trong Session
                # để có thể tra cứu trên trình duyệt hiện tại.
                if not user:

                    guest_order_ids = session.get(
                        "guest_order_ids", []
                    )

                    guest_order_ids.append(new_order.id)

                    session["guest_order_ids"] = guest_order_ids[-20:]

                # Xóa giỏ hàng sau khi đặt thành công
                session["cart"] = []

                session.modified = True

                flash(
                    "Đặt hàng thành công! Cảm ơn bạn đã mua hàng.",
                    "success"
                )

                return redirect(
                    url_for(
                        "checkout_success",
                        order_id=new_order.id
                    )
                )

            except SQLAlchemyError:

                db.session.rollback()

                flash(
                    "Không thể tạo đơn hàng. Vui lòng thử lại.",
                    "danger"
                )

    return render_template(
        "checkout.html",
        items=items,
        subtotal=cart_data["subtotal"],
        form_data=form_data,
        errors=errors
    )


# === TRANG ĐẶT HÀNG THÀNH CÔNG ===

@app.route("/checkout/success/<int:order_id>")
def checkout_success(order_id):

    order = db.session.get(Order, order_id)

    if order is None:
        return redirect(url_for("index"))

    user = get_current_user()

    # Kiểm tra quyền xem đơn hàng
    is_owner = (
        user is not None
        and order.user_id == user.id
    )

    is_guest_owner = (
        order.user_id is None
        and order.id in session.get("guest_order_ids", [])
    )

    if not (is_owner or is_guest_owner):
        flash("Bạn không có quyền xem đơn hàng này.", "warning")
        return redirect(url_for("index"))

    return render_template(
        "order_success.html",
        order=order
    )


# === BẮT ĐẦU: LỊCH SỬ MUA HÀNG ===

@app.route("/orders")
def order_history():

    user = get_current_user()

    # =================================
    # 1. LẤY ĐƠN HÀNG CỦA KHÁCH
    # =================================

    if user:

        # Khách đã có tài khoản:
        # Chỉ lấy đơn hàng thuộc tài khoản đó.

        orders = Order.query.filter_by(
            user_id=user.id
        ).order_by(
            Order.ngaydat.desc()
        ).all()

    else:

        # Khách chưa đăng nhập:
        # Chỉ lấy các đơn do chính trình duyệt này tạo.

        raw_order_ids = session.get("guest_order_ids", [])

        guest_order_ids = []

        if isinstance(raw_order_ids, list):

            for order_id in raw_order_ids:

                try:
                    order_id = int(order_id)
                except (TypeError, ValueError):
                    continue

                if order_id > 0:
                    guest_order_ids.append(order_id)

        if guest_order_ids:

            orders = Order.query.filter(
                Order.user_id.is_(None),
                Order.id.in_(guest_order_ids)
            ).order_by(
                Order.ngaydat.desc()
            ).all()

        else:
            orders = []


    # =================================
    # 2. THỐNG KÊ TRẠNG THÁI
    # =================================

    status_counts = {
        "all": len(orders),
        "pending": 0,
        "processing": 0,
        "completed": 0,
        "cancelled": 0
    }

    for order in orders:

        group = get_order_status_group(order.trangthai)

        status_counts[group] += 1


    # =================================
    # 3. TỔNG SỐ LƯỢNG SẢN PHẨM
    # =================================

    total_items = sum(
        sum(item.soluong for item in order.items)
        for order in orders
    )


    return render_template(
        "order_history.html",
        orders=orders,
        status_counts=status_counts,
        total_items=total_items
    )

# === KẾT THÚC: LỊCH SỬ MUA HÀNG ===


# === BẮT ĐẦU: TRANG CÁ NHÂN ===
@app.route("/profile", methods=["GET", "POST"])
def profile():
    user = get_current_user()

    if user is None and not session.get("logged_out"):
        default_user = User.query.first()
        if default_user:
            session["user_id"] = default_user.id
            user = default_user

    if user is None:
        return render_template("profile.html", user=None, errors={}, form_data={})

    errors: dict[str, str] = {}
    form_data = {
        "hoten": user.hoten,
        "sodienthoai": user.sodienthoai,
        "diachi": user.diachi,
    }

    if request.method == "POST":
        hoten = (request.form.get("hoten") or "").strip()
        sodienthoai = (request.form.get("sodienthoai") or "").strip()
        diachi = (request.form.get("diachi") or "").strip()
        form_data = {"hoten": hoten, "sodienthoai": sodienthoai, "diachi": diachi}

        if not hoten:
            errors["hoten"] = "Vui lòng nhập họ tên."
        if not re.match(r"^0\d{9}$", sodienthoai):
            errors["sodienthoai"] = "Số điện thoại gồm 10 chữ số, bắt đầu bằng 0."

        if not errors:
            user.hoten = hoten
            user.sodienthoai = sodienthoai
            user.diachi = diachi
            db.session.commit()
            flash("Đã cập nhật thông tin tài khoản và địa chỉ nhận hàng.", "success")
            return redirect(url_for("profile"))

    return render_template(
        "profile.html", user=user, errors=errors, form_data=form_data
    )


@app.route("/logout", methods=["POST"])
def logout():
    session.pop("user_id", None)
    session["logged_out"] = True
    flash("Bạn đã đăng xuất.", "info")
    return redirect(url_for("profile"))


@app.route("/profile/reenter", methods=["POST"])
def reenter_profile():
    session.pop("logged_out", None)
    default_user = User.query.first()
    if default_user:
        session["user_id"] = default_user.id
    flash("Đã vào lại phiên tài khoản.", "success")
    return redirect(url_for("profile"))
# === KẾT THÚC: TRANG CÁ NHÂN ===


if __name__ == "__main__":
    app.run(debug=True)
