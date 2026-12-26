"""Các chức năng đăng nhập, đăng ký và quên mật khẩu."""

import re

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import or_

from models import db, User


# Blueprint gom các trang liên quan đến tài khoản vào một nhóm.
auth = Blueprint("auth", __name__)


@auth.route("/login", methods=["GET", "POST"])
def login():
    """Cho phép đăng nhập bằng email hoặc số điện thoại."""
    error = None
    identifier = ""

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        # Tìm tài khoản theo email hoặc số điện thoại.
        user = User.query.filter(
            or_(User.email == identifier.lower(), User.sodienthoai == identifier)
        ).first()

        # Mật khẩu được kiểm tra bằng hàm của model User.
        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            flash("Đăng nhập thành công.", "success")
            if user.role == "admin":
                return redirect("/admin")
            return redirect(url_for("index"))

        error = "Thông tin đăng nhập không chính xác. Vui lòng thử lại."

    return render_template("login.html", error=error, identifier=identifier)


@auth.route("/register", methods=["GET", "POST"])
def register():
    """Tạo tài khoản mới sau khi kiểm tra dữ liệu người dùng nhập."""
    errors = {}
    form_data = {"hoten": "", "email": "", "sodienthoai": ""}
    terms_checked = False

    if request.method == "POST":
        # Đọc dữ liệu từ form và bỏ khoảng trắng thừa.
        form_data = {
            "hoten": (request.form.get("hoten") or "").strip(),
            "sodienthoai": (request.form.get("sodienthoai") or "").strip(),
            "email": (request.form.get("email") or "").strip().lower(),
        }
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        terms_checked = request.form.get("agree_terms") == "yes"

        # Kiểm tra từng trường trước khi lưu vào database.
        if not form_data["hoten"]:
            errors["hoten"] = "Vui lòng nhập họ tên."

        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", form_data["email"]):
            errors["email"] = "Vui lòng nhập email hợp lệ."
        elif User.query.filter_by(email=form_data["email"]).first():
            errors["email"] = "Email này đã được đăng ký."

        if not re.fullmatch(r"0\d{9}", form_data["sodienthoai"]):
            errors["sodienthoai"] = "Số điện thoại cần gồm 10 chữ số, bắt đầu bằng 0."
        elif User.query.filter_by(sodienthoai=form_data["sodienthoai"]).first():
            errors["sodienthoai"] = "Số điện thoại này đã được đăng ký."

        if len(password) < 8:
            errors["password"] = "Mật khẩu cần có ít nhất 8 ký tự."

        if password != confirm_password:
            errors["confirm_password"] = "Mật khẩu nhập lại chưa khớp."

        if not terms_checked:
            errors["terms"] = "Bạn cần đồng ý với điều khoản sử dụng để đăng ký."

        # Chỉ tạo tài khoản khi không có lỗi.
        if not errors:
            user = User(
                hoten=form_data["hoten"],
                email=form_data["email"],
                sodienthoai=form_data["sodienthoai"],
                role="customer",
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            # Đăng nhập luôn sau khi đăng ký thành công.
            session.clear()
            session["user_id"] = user.id
            flash("Tạo tài khoản thành công.", "success")
            return redirect(url_for("index"))

    return render_template(
        "register.html",
        errors=errors,
        form_data=form_data,
        terms_checked=terms_checked,
    )


@auth.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Trang hướng dẫn khôi phục khi website chưa cấu hình gửi email."""
    if request.method == "POST":
        flash("Vui lòng liên hệ quán để được hỗ trợ đặt lại mật khẩu.", "info")
        return redirect(url_for("auth.forgot_password"))

    return render_template("forgot_password.html")
