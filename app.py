import os
import re

from flask import Flask, render_template, request, redirect, url_for, session, flash

from models import db, User, Category, Product, seed_initial_data

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "secret_key_cafe_onshop")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "sqlite:///cafe_onshop.db"
)

db.init_app(app)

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
    return {"current_user": get_current_user()}


@app.template_filter("vnd")
def format_vnd(value: int) -> str:
    return f"{value:,}".replace(",", ".") + "đ"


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
