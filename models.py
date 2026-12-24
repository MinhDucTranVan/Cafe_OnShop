from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Text, Integer, Boolean, ForeignKey, DateTime


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


class User(db.Model):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    hoten: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    sodienthoai: Mapped[str] = mapped_column(String(15), default="")
    diachi: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="customer")
    ngaytao: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    orders: Mapped[list["Order"]] = relationship(back_populates="user")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Category(db.Model):
    __tablename__ = "category"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")

    drinks: Mapped[list["Drink"]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )


class Drink(db.Model):
    __tablename__ = "drink"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    price: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(255), default="")
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    category_id: Mapped[int] = mapped_column(
        ForeignKey("category.id"), nullable=False
    )
    category: Mapped["Category"] = relationship(back_populates="drinks")
    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="drink")


class Order(db.Model):
    __tablename__ = "order"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"), nullable=True)
    hoten: Mapped[str] = mapped_column(String(100), nullable=False)
    sodienthoai: Mapped[str] = mapped_column(String(15), nullable=False)
    email: Mapped[str] = mapped_column(String(100), default="")
    diachi: Mapped[str] = mapped_column(String(255), nullable=False)
    hinhthuc_nhan: Mapped[str] = mapped_column(
        String(50), default="Giao nội thành Huế"
    )
    khuvuc: Mapped[str] = mapped_column(String(50), default="Trung tâm TP. Huế")
    ghichu: Mapped[str] = mapped_column(Text, default="")
    thanhtoan: Mapped[str] = mapped_column(
        String(50), default="Thanh toán sau khi nhận hàng"
    )

    tamtinh: Mapped[int] = mapped_column(Integer, default=0)
    phigiaohang: Mapped[int] = mapped_column(Integer, default=0)
    tongtien: Mapped[int] = mapped_column(Integer, default=0)
    trangthai: Mapped[str] = mapped_column(String(50), default="Chờ xác nhận")
    ngaydat: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped["User | None"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(db.Model):
    __tablename__ = "order_item"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("order.id"), nullable=False)
    drink_id: Mapped[int] = mapped_column(ForeignKey("drink.id"), nullable=False)

    size: Mapped[str] = mapped_column(String(10), default="M")
    duong: Mapped[str] = mapped_column(String(20), default="100%")
    da: Mapped[str] = mapped_column(String(20), default="100%")
    topping: Mapped[str] = mapped_column(String(100), default="Không")
    soluong: Mapped[int] = mapped_column(Integer, nullable=False)
    dongia: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    drink: Mapped["Drink"] = relationship(back_populates="order_items")


def seed_initial_data() -> None:
    if not User.query.filter_by(email="admin@cafeonshop.vn").first():
        admin = User(
            hoten="Quản trị Cafe_OnShop",
            email="admin@cafeonshop.vn",
            sodienthoai="0901234567",
            diachi="12 Lê Lợi, Phú Hội, TP. Huế",
            role="admin",
        )
        admin.set_password("admin123")
        db.session.add(admin)

    if not Category.query.first():
        category_specs = [
            ("Cà phê truyền thống", "Cà phê phin đậm đà & đặc sản Huế"),
            ("Cà phê máy (Espresso)", "Espresso, Americano, Latte, Cappuccino"),
            ("Cold Brew", "Cà phê ủ lạnh thanh mượt ít đắng"),
            ("Bạc xỉu & Sữa tươi", "Béo thơm sữa tươi hòa quyện cà phê"),
            ("Trà trái cây", "Trà ủ lạnh kết hợp trái cây tươi"),
            ("Trà sen & Đặc sản Huế", "Hương vị trà cố đô thanh tao"),
            ("Trà sữa truyền thống", "Trà sữa béo dịu dễ uống"),
            ("Trà sữa Ô Long", "Trà Ô Long rang đậm vị"),
            ("Matcha & Trà xanh", "Bột trà xanh Nhật Bản nguyên chất"),
            ("Đá xay (Freeze)", "Thức uống đá xay mát lạnh"),
            ("Nước ép trái cây", "Nước ép tươi nguyên chất mỗi ngày"),
            ("Sinh tố", "Sinh tố trái cây mịn béo bổ dưỡng"),
            ("Sữa chua & Yakult", "Chua ngọt thanh mát tốt cho tiêu hóa"),
            ("Cacao & Chocolate", "Đậm vị cacao và socola Bỉ"),
            ("Bánh ngọt (Cake)", "Bánh kem lạnh ăn kèm cà phê"),
            ("Bánh mì & Croissant", "Bánh nướng nóng giòn mỗi sáng"),
            ("Bánh quy & Pastry", "Bánh ngọt nhỏ dùng cùng trà chiều"),
            ("Đồ ăn vặt mặn", "Món nhâm nhi cay giòn vui miệng"),
            ("Hạt & Ăn vặt nhẹ", "Các loại hạt rang thơm bùi"),
            ("Combo Tiết Kiệm", "Combo đồ uống + bánh/ăn vặt giá hời"),
        ]
        categories = {
            name: Category(name=name, description=desc)
            for name, desc in category_specs
        }
        db.session.add_all(categories.values())
        db.session.flush()

        sample_items = [
            Drink(name="Cà phê Muối Huế", price=35000, image_url="/static/images/ca-phe.jpg", description="Đặc sản cố đô với kem muối béo mặn hòa quyện cà phê phin.", category=categories["Cà phê truyền thống"]),
            Drink(name="Cà phê Sữa Đá", price=29000, image_url="/static/images/ca-phe.jpg", description="Cà phê rang xay đậm vị kết hợp sữa đặc truyền thống.", category=categories["Cà phê truyền thống"]),
            Drink(name="Americano Đá", price=39000, image_url="/static/images/espresso-latte.jpg", description="Espresso pha nước lọc mát lạnh, hậu vị sạch.", category=categories["Cà phê máy (Espresso)"]),
            Drink(name="Latte Nóng", price=45000, image_url="/static/images/espresso-latte.jpg", description="Espresso đánh bọt sữa tươi mịn màng.", category=categories["Cà phê máy (Espresso)"]),
            Drink(name="Cold Brew Cam Sả", price=49000, image_url="/static/images/cold-brew.jpg", description="Cà phê ủ lạnh 18 giờ cùng cam vàng và hương sả.", category=categories["Cold Brew"]),
            Drink(name="Bạc Xỉu Đá", price=35000, image_url="/static/images/bac-xiu.jpg", description="Nhiều sữa tươi thanh mát, thoảng hương cà phê.", category=categories["Bạc xỉu & Sữa tươi"]),
            Drink(name="Trà Đào Cam Sả", price=45000, image_url="/static/images/tra-trai-cay.jpg", description="Trà đen ủ lạnh thơm hương sả cùng đào miếng giòn.", category=categories["Trà trái cây"]),
            Drink(name="Trà Vải Hoa Hồng", price=47000, image_url="/static/images/tra-trai-cay.jpg", description="Trà thơm hương hoa hồng kèm trái vải ngọt thanh.", category=categories["Trà trái cây"]),
            Drink(name="Trà Sen Vàng Huế", price=49000, image_url="/static/images/tra-sen.jpg", description="Hương sen Tịnh Tâm thanh mát kết hợp lớp kem sữa dịu nhẹ.", category=categories["Trà sen & Đặc sản Huế"]),
            Drink(name="Trà Cung Đình Đá", price=32000, image_url="/static/images/tra-sen.jpg", description="Thảo mộc cung đình Huế giải nhiệt thanh lọc.", category=categories["Trà sen & Đặc sản Huế"]),
            Drink(name="Trà Sữa Trân Châu Đường Đen", price=45000, image_url="/static/images/tra-sua-duong-den.jpg", description="Trà sữa truyền thống kèm trân châu đường đen dẻo thơm.", category=categories["Trà sữa truyền thống"]),
            Drink(name="Trà Sữa Ô Long Nướng", price=48000, image_url="/static/images/tra-sua.jpg", description="Trà Ô Long rang thơm nồng cùng sữa tươi thanh béo.", category=categories["Trà sữa Ô Long"]),
            Drink(name="Matcha Latte", price=52000, image_url="/static/images/matcha.jpg", description="Bột trà xanh Nhật Bản đánh mịn với sữa tươi.", category=categories["Matcha & Trà xanh"]),
            Drink(name="Freeze Trà Xanh", price=55000, image_url="/static/images/freeze-tra-xanh.jpg", description="Trà xanh đá xay mịn phủ lớp kem tươi béo ngậy.", category=categories["Đá xay (Freeze)"]),
            Drink(name="Nước Ép Cam Tươi", price=39000, image_url="/static/images/nuoc-ep-cam.jpg", description="Cam sành vắt tươi 100% giàu vitamin C.", category=categories["Nước ép trái cây"]),
            Drink(name="Sinh Tố Bơ Sáp", price=48000, image_url="/static/images/matcha.jpg", description="Bơ sáp Đắk Lắk xay mịn cùng sữa đặc béo ngậy.", category=categories["Sinh tố"]),
            Drink(name="Sữa Chua Đánh Đá Việt Quất", price=42000, image_url="/static/images/tra-sua.jpg", description="Sữa chua nhà làm kết hợp mứt việt quất chua ngọt.", category=categories["Sữa chua & Yakult"]),
            Drink(name="Cacao Sữa Nóng", price=38000, image_url="/static/images/cacao-nong.jpg", description="Cacao nguyên chất đậm đà ấm bụng cho ngày mưa Huế.", category=categories["Cacao & Chocolate"]),
            Drink(name="Tiramisu Cà Phê", price=45000, image_url="/static/images/banh-ngot.jpg", description="Bánh kem phô mai mềm mịn thấm vị espresso đậm đà.", category=categories["Bánh ngọt (Cake)"]),
            Drink(name="Bánh Phô Mai Cháy", price=49000, image_url="/static/images/banh-ngot.jpg", description="Basque Burnt Cheesecake béo ngậy, tan mềm trong miệng.", category=categories["Bánh ngọt (Cake)"]),
            Drink(name="Croissant Bơ Tỏi", price=38000, image_url="/static/images/banh-ngot.jpg", description="Bánh sừng bò ngàn lớp nướng giòn thơm bơ tỏi.", category=categories["Bánh mì & Croissant"]),
            Drink(name="Cookie Socola Chip", price=25000, image_url="/static/images/banh-ngot.jpg", description="Bánh quy bơ nướng giòn rụm nhiều socola chip.", category=categories["Bánh quy & Pastry"]),
            Drink(name="Khô Gà Lá Chanh", price=32000, image_url="/static/images/an-vat.jpg", description="Khô gà xé sợi cay nhẹ thơm mùi lá chanh giòn rụm.", category=categories["Đồ ăn vặt mặn"]),
            Drink(name="Hạt Hướng Dương Vị Dừa", price=22000, image_url="/static/images/an-vat.jpg", description="Hạt hướng dương rang thơm bùi, hợp nhâm nhi cùng trà.", category=categories["Hạt & Ăn vặt nhẹ"]),
            Drink(name="Combo Sáng Cố Đô", price=65000, image_url="/static/images/banh-ngot.jpg", description="1 Cà phê Muối Huế + 1 Croissant Bơ Tỏi tiết kiệm hơn.", category=categories["Combo Tiết Kiệm"]),
        ]
        db.session.add_all(sample_items)

    db.session.commit()
