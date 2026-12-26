from datetime import datetime
from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import func, or_

from models import Category, Order, OrderItem, Product, User, db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ORDER_STATUSES = [
    "Chờ xác nhận",
    "Đang pha chế",
    "Đang giao",
    "Hoàn thành",
    "Đã hủy",
]
USER_ROLES = ["customer", "admin"]


def get_admin_user() -> User | None:
    user_id = session.get("user_id")
    user = db.session.get(User, user_id) if user_id else None
    return user if user and user.role == "admin" else None


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_admin_user() is None:
            flash("Vui lòng đăng nhập bằng tài khoản quản trị để tiếp tục.", "warning")
            return redirect(url_for("admin.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def _get_or_redirect(model, obj_id, message, endpoint):
    obj = db.session.get(model, obj_id)
    if obj is None:
        flash(message, "danger")
        return None, redirect(url_for(endpoint))
    return obj, None


def _distinct(col):
    return [r[0] for r in db.session.query(col).distinct().all() if r[0]]


def _breakdown(col, exclude_cancelled=True):
    query = db.session.query(
        col,
        func.count(Order.id).label("order_count"),
        func.coalesce(func.sum(Order.tongtien), 0).label("revenue"),
    )
    if exclude_cancelled:
        query = query.filter(Order.trangthai != "Đã hủy")
    return query.group_by(col).order_by(func.count(Order.id).desc()).all()


@admin_bp.context_processor
def inject_admin_globals():
    return {
        "admin_user": get_admin_user(),
        "order_statuses": ORDER_STATUSES,
        "user_roles": USER_ROLES,
        "current_datetime": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
    }


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_admin_user() is not None:
        return redirect(url_for("admin.dashboard"))

    error, email = None, ""
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not email or not password:
            error = "Vui lòng nhập đầy đủ email và mật khẩu."
        else:
            user = User.query.filter(func.lower(User.email) == email).first()
            if not user or not user.check_password(password):
                error = "Email hoặc mật khẩu không chính xác."
            elif user.role != "admin":
                error = "Tài khoản này không có quyền truy cập trang quản trị."
            else:
                session["user_id"] = user.id
                session.pop("logged_out", None)
                flash("Đăng nhập trang quản trị thành công.", "success")
                next_url = request.args.get("next") or ""
                if next_url.startswith("/admin") and not next_url.startswith("/admin/login"):
                    return redirect(next_url)
                return redirect("/admin")

    return render_template("admin/login.html", error=error, email=email)


@admin_bp.route("/logout", methods=["POST"])
def logout():
    session.pop("user_id", None)
    session["logged_out"] = True
    flash("Đã đăng xuất khỏi trang quản trị.", "info")
    return redirect(url_for("auth.login"))


# === 1. DASHBOARD ===
@admin_bp.route("", strict_slashes=False)
@admin_bp.route("/", strict_slashes=False)
@admin_required
def dashboard():
    q = db.session.query
    not_cancelled = Order.trangthai != "Đã hủy"

    total_orders = q(func.count(Order.id)).scalar() or 0
    pending_orders = q(func.count(Order.id)).filter(Order.trangthai == "Chờ xác nhận").scalar() or 0
    total_revenue = q(func.coalesce(func.sum(Order.tongtien), 0)).filter(not_cancelled).scalar() or 0
    total_products = q(func.count(Product.id)).scalar() or 0
    available_products = q(func.count(Product.id)).filter(Product.is_available.is_(True)).scalar() or 0
    total_categories = q(func.count(Category.id)).scalar() or 0
    total_users = q(func.count(User.id)).scalar() or 0

    recent_orders = Order.query.order_by(Order.ngaydat.desc(), Order.id.desc()).limit(6).all()

    popular_products = (
        q(
            Product,
            func.coalesce(func.sum(OrderItem.soluong), 0).label("sold_qty"),
            func.coalesce(func.sum(OrderItem.soluong * OrderItem.dongia), 0).label("revenue"),
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(not_cancelled)
        .group_by(Product.id)
        .order_by(func.sum(OrderItem.soluong).desc())
        .limit(5)
        .all()
    )

    category_summaries = (
        q(Category.id, Category.name, func.count(Product.id).label("product_count"))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id, Category.name)
        .order_by(func.count(Product.id).desc(), Category.name.asc())
        .all()
    )
    max_cat_count = max((row.product_count for row in category_summaries), default=1) or 1

    # Doanh thu 6 tháng gần nhất
    now = datetime.now()
    base = now.year * 12 + now.month - 1
    month_keys = [(y, m + 1) for offset in range(5, -1, -1) for y, m in [divmod(base - offset, 12)]]

    monthly_rows = (
        q(
            func.strftime("%Y-%m", Order.ngaydat).label("ym"),
            func.coalesce(func.sum(Order.tongtien), 0).label("revenue"),
            func.count(Order.id).label("order_count"),
        )
        .filter(not_cancelled)
        .group_by("ym")
        .all()
    )
    revenue_map = {r.ym: (int(r.revenue or 0), int(r.order_count or 0)) for r in monthly_rows}

    monthly_chart = [
        {"label": f"T{m:02d}/{str(y)[-2:]}", "revenue": rev, "orders": cnt}
        for y, m in month_keys
        for rev, cnt in [revenue_map.get(f"{y:04d}-{m:02d}", (0, 0))]
    ]
    max_rev = max((item["revenue"] for item in monthly_chart), default=0)
    for item in monthly_chart:
        if max_rev > 0 and item["revenue"] > 0:
            item["height_pct"] = max(2, round(item["revenue"] / max_rev * 100, 1))
        else:
            item["height_pct"] = 0

    return render_template(
        "admin/dashboard.html",
        active_page="dashboard",
        total_orders=total_orders,
        pending_orders=pending_orders,
        total_revenue=total_revenue,
        total_products=total_products,
        available_products=available_products,
        total_categories=total_categories,
        total_users=total_users,
        recent_orders=recent_orders,
        popular_products=popular_products,
        category_summaries=category_summaries,
        max_cat_count=max_cat_count,
        monthly_chart=monthly_chart,
        max_monthly_rev=max_rev,
        mid_monthly_rev=round(max_rev / 2) if max_rev > 0 else 0,
        has_monthly_revenue=max_rev > 0,
    )


# === 2. ORDERS ===
@admin_bp.route("/orders")
@admin_required
def orders():
    keyword = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    fulfillment = (request.args.get("fulfillment") or "").strip()
    payment = (request.args.get("payment") or "").strip()

    query = Order.query
    if keyword:
        pattern = f"%{keyword}%"
        conditions = [
            Order.hoten.ilike(pattern),
            Order.sodienthoai.ilike(pattern),
            Order.email.ilike(pattern),
            Order.diachi.ilike(pattern),
        ]
        if keyword.isdigit():
            conditions.append(Order.id == int(keyword))
        query = query.filter(or_(*conditions))
    if status:
        query = query.filter(Order.trangthai == status)
    if fulfillment:
        query = query.filter(Order.hinhthuc_nhan == fulfillment)
    if payment:
        query = query.filter(Order.thanhtoan == payment)

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(Order.ngaydat.desc(), Order.id.desc()).paginate(
        page=page, per_page=10, error_out=False
    )

    return render_template(
        "admin/orders.html",
        active_page="orders",
        orders=pagination.items,
        pagination=pagination,
        keyword=keyword,
        selected_status=status,
        selected_fulfillment=fulfillment,
        selected_payment=payment,
        all_statuses=list(dict.fromkeys(ORDER_STATUSES + _distinct(Order.trangthai))),
        fulfillments=_distinct(Order.hinhthuc_nhan),
        payments=_distinct(Order.thanhtoan),
    )


@admin_bp.route("/orders/<int:order_id>", methods=["GET", "POST"])
@admin_required
def order_detail(order_id: int):
    order, err = _get_or_redirect(Order, order_id, "Không tìm thấy đơn hàng.", "admin.orders")
    if err:
        return err

    if request.method == "POST":
        new_status = (request.form.get("trangthai") or "").strip()
        if new_status not in ORDER_STATUSES:
            flash("Trạng thái đơn hàng không hợp lệ.", "danger")
            return redirect(url_for("admin.order_detail", order_id=order.id))
        order.trangthai = new_status
        db.session.commit()
        flash(f"Đã cập nhật trạng thái đơn #{order.id} thành '{new_status}'.", "success")
        return redirect(url_for("admin.orders"))

    return render_template("admin/order_detail.html", active_page="orders", order=order)


# === 3. PRODUCTS ===
@admin_bp.route("/products")
@admin_required
def products():
    keyword = (request.args.get("q") or "").strip()
    category_id = request.args.get("category_id", type=int)
    availability = (request.args.get("availability") or "").strip()

    query = Product.query
    if keyword:
        query = query.filter(Product.name.ilike(f"%{keyword}%"))
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if availability in ("available", "unavailable"):
        query = query.filter(Product.is_available.is_(availability == "available"))

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(Product.id.desc()).paginate(page=page, per_page=12, error_out=False)

    return render_template(
        "admin/products.html",
        active_page="products",
        products=pagination.items,
        pagination=pagination,
        categories=Category.query.order_by(Category.name.asc()).all(),
        keyword=keyword,
        selected_category=category_id,
        availability=availability,
    )


def _validate_product_form(form, product_id: int | None = None):
    data = {
        "name": (form.get("name") or "").strip(),
        "price": (form.get("price") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "image_url": (form.get("image_url") or "").strip(),
        "category_id": (form.get("category_id") or "").strip(),
        "is_available": form.get("is_available") == "on",
    }
    errors: dict[str, str] = {}
    price, category_id = 0, None

    if not data["name"]:
        errors["name"] = "Vui lòng nhập tên sản phẩm."
    else:
        existing = Product.query.filter(func.lower(Product.name) == data["name"].lower()).first()
        if existing and existing.id != product_id:
            errors["name"] = "Tên sản phẩm đã tồn tại."

    if not data["price"]:
        errors["price"] = "Vui lòng nhập giá bán."
    elif not data["price"].isdigit():
        errors["price"] = "Giá bán phải là số nguyên không âm (VND)."
    else:
        price = int(data["price"])

    if not data["category_id"].isdigit():
        errors["category_id"] = "Vui lòng chọn danh mục."
    else:
        category_id = int(data["category_id"])
        if db.session.get(Category, category_id) is None:
            errors["category_id"] = "Danh mục không tồn tại."

    parsed = {**data, "price": price, "category_id": category_id}
    return data, parsed, errors


@admin_bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_create():
    categories = Category.query.order_by(Category.name.asc()).all()
    form_data = {"name": "", "price": "", "description": "", "image_url": "", "category_id": "", "is_available": True}
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data, parsed, errors = _validate_product_form(request.form)
        if not errors:
            product = Product(**parsed)
            db.session.add(product)
            db.session.commit()
            flash(f"Đã thêm sản phẩm '{product.name}'.", "success")
            return redirect(url_for("admin.products"))

    return render_template(
        "admin/product_form.html",
        active_page="products",
        mode="create",
        product=None,
        categories=categories,
        form_data=form_data,
        errors=errors,
    )


@admin_bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id: int):
    product, err = _get_or_redirect(Product, product_id, "Không tìm thấy sản phẩm.", "admin.products")
    if err:
        return err

    categories = Category.query.order_by(Category.name.asc()).all()
    form_data = {
        "name": product.name,
        "price": str(product.price),
        "description": product.description or "",
        "image_url": product.image_url or "",
        "category_id": str(product.category_id),
        "is_available": product.is_available,
    }
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data, parsed, errors = _validate_product_form(request.form, product_id=product.id)
        if not errors:
            for key, value in parsed.items():
                setattr(product, key, value)
            db.session.commit()
            flash(f"Đã cập nhật sản phẩm '{product.name}'.", "success")
            return redirect(url_for("admin.products"))

    return render_template(
        "admin/product_form.html",
        active_page="products",
        mode="edit",
        product=product,
        categories=categories,
        form_data=form_data,
        errors=errors,
    )


@admin_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id: int):
    product, err = _get_or_redirect(Product, product_id, "Không tìm thấy sản phẩm.", "admin.products")
    if err:
        return err

    if product.order_items:
        flash(
            f"Không thể xóa '{product.name}' vì đã có trong lịch sử đơn hàng. Hãy chuyển sang trạng thái Ngừng bán.",
            "warning",
        )
        return redirect(url_for("admin.products"))

    name = product.name
    db.session.delete(product)
    db.session.commit()
    flash(f"Đã xóa sản phẩm '{name}'.", "success")
    return redirect(url_for("admin.products"))


# === 4. CATEGORIES ===
def _validate_category_form(form, category_id: int | None = None):
    data = {
        "name": (form.get("name") or "").strip(),
        "description": (form.get("description") or "").strip(),
    }
    errors: dict[str, str] = {}
    if not data["name"]:
        errors["name"] = "Vui lòng nhập tên danh mục."
    else:
        existing = Category.query.filter(func.lower(Category.name) == data["name"].lower()).first()
        if existing and existing.id != category_id:
            errors["name"] = "Tên danh mục đã tồn tại."
    return data, errors


@admin_bp.route("/categories")
@admin_required
def categories():
    page = request.args.get("page", 1, type=int)
    pagination = (
        db.session.query(Category, func.count(Product.id).label("product_count"))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.id.asc())
        .paginate(page=page, per_page=10, error_out=False)
    )
    return render_template(
        "admin/categories.html",
        active_page="categories",
        category_rows=pagination.items,
        pagination=pagination,
    )


@admin_bp.route("/categories/new", methods=["GET", "POST"])
@admin_required
def category_create():
    form_data, errors = {"name": "", "description": ""}, {}
    if request.method == "POST":
        form_data, errors = _validate_category_form(request.form)
        if not errors:
            category = Category(**form_data)
            db.session.add(category)
            db.session.commit()
            flash(f"Đã thêm danh mục '{category.name}'.", "success")
            return redirect(url_for("admin.categories"))

    return render_template(
        "admin/category_form.html",
        active_page="categories",
        mode="create",
        category=None,
        form_data=form_data,
        errors=errors,
    )


@admin_bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def category_edit(category_id: int):
    category, err = _get_or_redirect(Category, category_id, "Không tìm thấy danh mục.", "admin.categories")
    if err:
        return err

    form_data = {"name": category.name, "description": category.description or ""}
    errors: dict[str, str] = {}
    if request.method == "POST":
        form_data, errors = _validate_category_form(request.form, category_id=category.id)
        if not errors:
            category.name, category.description = form_data["name"], form_data["description"]
            db.session.commit()
            flash(f"Đã cập nhật danh mục '{category.name}'.", "success")
            return redirect(url_for("admin.categories"))

    return render_template(
        "admin/category_form.html",
        active_page="categories",
        mode="edit",
        category=category,
        form_data=form_data,
        errors=errors,
    )


@admin_bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def category_delete(category_id: int):
    category, err = _get_or_redirect(Category, category_id, "Không tìm thấy danh mục.", "admin.categories")
    if err:
        return err

    name, product_count = category.name, len(category.products)
    db.session.delete(category)
    db.session.commit()
    flash(f"Đã xóa danh mục '{name}' cùng {product_count} sản phẩm liên quan.", "success")
    return redirect(url_for("admin.categories"))


# === 5. USERS ===
@admin_bp.route("/users")
@admin_required
def users():
    keyword = (request.args.get("q") or "").strip()
    role = (request.args.get("role") or "").strip()

    query = User.query
    if keyword:
        pattern = f"%{keyword}%"
        query = query.filter(or_(User.hoten.ilike(pattern), User.email.ilike(pattern), User.sodienthoai.ilike(pattern)))
    if role in USER_ROLES:
        query = query.filter(User.role == role)

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(User.ngaytao.desc(), User.id.desc()).paginate(page=page, per_page=10, error_out=False)
    order_counts = dict(
        db.session.query(Order.user_id, func.count(Order.id))
        .filter(Order.user_id.is_not(None))
        .group_by(Order.user_id)
        .all()
    )

    return render_template(
        "admin/users.html",
        active_page="users",
        users=pagination.items,
        pagination=pagination,
        order_counts=order_counts,
        keyword=keyword,
        selected_role=role,
    )


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def user_update_role(user_id: int):
    user, err = _get_or_redirect(User, user_id, "Không tìm thấy tài khoản.", "admin.users")
    if err:
        return err

    new_role = (request.form.get("role") or "").strip()
    if new_role not in USER_ROLES:
        flash("Vai trò không hợp lệ.", "danger")
        return redirect(url_for("admin.users"))

    current_admin = get_admin_user()
    if current_admin and user.id == current_admin.id and new_role != "admin":
        flash("Bạn không thể tự hạ quyền quản trị của chính mình.", "warning")
        return redirect(url_for("admin.users"))

    user.role = new_role
    db.session.commit()
    flash(f"Đã cập nhật vai trò của '{user.hoten}' thành '{new_role}'.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def user_delete(user_id: int):
    user, err = _get_or_redirect(User, user_id, "Không tìm thấy tài khoản.", "admin.users")
    if err:
        return err

    current_admin = get_admin_user()
    if current_admin and user.id == current_admin.id:
        flash("Bạn không thể tự xóa tài khoản đang đăng nhập.", "warning")
        return redirect(url_for("admin.users"))

    # Ngắt liên kết đơn hàng (Order.user_id cho phép null) để giữ lịch sử đơn
    Order.query.filter_by(user_id=user.id).update({"user_id": None})
    name = user.hoten
    db.session.delete(user)
    db.session.commit()
    flash(f"Đã xóa tài khoản '{name}'.", "success")
    return redirect(url_for("admin.users"))


# === 6. REPORTS ===
@admin_bp.route("/reports")
@admin_required
def reports():
    q = db.session.query
    not_cancelled = Order.trangthai != "Đã hủy"

    total_orders = q(func.count(Order.id)).scalar() or 0
    non_cancelled_orders = q(func.count(Order.id)).filter(not_cancelled).scalar() or 0
    total_revenue = q(func.coalesce(func.sum(Order.tongtien), 0)).filter(not_cancelled).scalar() or 0
    avg_order_value = int(total_revenue / non_cancelled_orders) if non_cancelled_orders else 0
    total_items_sold = (
        q(func.coalesce(func.sum(OrderItem.soluong), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .filter(not_cancelled)
        .scalar()
        or 0
    )

    top_products = (
        q(
            Product.name,
            Category.name.label("category_name"),
            func.coalesce(func.sum(OrderItem.soluong), 0).label("sold_qty"),
            func.coalesce(func.sum(OrderItem.soluong * OrderItem.dongia), 0).label("revenue"),
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Category, Category.id == Product.category_id)
        .filter(not_cancelled)
        .group_by(Product.id, Product.name, Category.name)
        .order_by(func.sum(OrderItem.soluong * OrderItem.dongia).desc())
        .limit(10)
        .all()
    )

    return render_template(
        "admin/reports.html",
        active_page="reports",
        total_orders=total_orders,
        non_cancelled_orders=non_cancelled_orders,
        total_revenue=total_revenue,
        avg_order_value=avg_order_value,
        total_items_sold=total_items_sold,
        status_rows=_breakdown(Order.trangthai, exclude_cancelled=False),
        fulfillment_rows=_breakdown(Order.hinhthuc_nhan),
        payment_rows=_breakdown(Order.thanhtoan),
        top_products=top_products,
    )