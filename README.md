# Cafe_OnShop

## Hướng dẫn cài đặt

### 1. Tải mã nguồn về máy
Mở terminal và chạy lệnh sau để tải dự án về:
```bash
git clone https://github.com/MinhDucTranVan/Cafe_OnShop.git
cd Cafe_OnShop
```

### 2. Tạo và kích hoạt môi trường ảo (`venv`)
Tạo môi trường ảo để tránh xung đột thư viện:
```bash
python -m venv venv
```

Kích hoạt môi trường ảo:
* **Windows (PowerShell):**
  ```powershell
  venv\Scripts\Activate.ps1
  ```
  *(Lưu ý: Nếu PowerShell báo lỗi chặn chạy script, hãy chạy lệnh `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` rồi kích hoạt lại).*

### 3. Cài đặt thư viện
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

* **Khi cài thêm thư viện mới:** Nhớ xuất lại danh sách thư viện để người khác có thể cài đặt:
  ```bash
  pip freeze > requirements.txt
  ```