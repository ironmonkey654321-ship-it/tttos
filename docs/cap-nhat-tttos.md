# Cập nhật TTTOS lên bản mới

Mọi bản TTTOS đều lấy bản mới từ kho GitHub `ironmonkey654321-ship-it/tttos`, nhánh `main`.
Giao diện TTTOS không còn nút Cập nhật, nên cập nhật bằng lệnh theo đúng cách đã cài.

Cập nhật xong, mở lại trang TTTOS và bấm **Ctrl+F5** một lần để trình duyệt bỏ bản cũ.

## Bản có trong lần cập nhật 02/12/2026

- Thanh bên chỉ còn **một dòng TTTOS Store**. Dòng kho gốc đã ẩn.
- Mọi lối mở kho (thanh bên, menu linh vật, nút Store ở trang khác) đều vào TTTOS Store, có nút Quản lý TTTOS và Tìm gói mới.

## 1. VPS chạy Docker theo mẫu `/opt/tttos` (có file `/opt/tttos-update.sh`)

```sh
sh /opt/tttos-update.sh
```

Script tự cất bản đang chạy thành image `tttos:truoc-cap-nhat`, kéo mã mới, build và chạy lại.
Đừng chạy `git pull` trần trong `/opt/tttos`.

Quay lại bản trước nếu lỗi:

```sh
cd /opt/tttos
docker tag tttos:truoc-cap-nhat tttos:latest
docker compose -f docker-compose.hostinger.yml -f tttos.override.yml up -d
```

## 2. Linux hoặc VPS cài bằng `install.sh` (dịch vụ `tttos.service`)

```sh
cd <thư mục cài TTTOS>
./update.sh
```

Cài bằng Docker (`docker compose`) trong thư mục đó thì chạy `./update.sh docker`.

## 3. Windows cài bằng `git clone` (thư mục có `setup.bat`)

Mở PowerShell trong thư mục cài TTTOS:

```powershell
.\stop-javis.bat
git pull --ff-only
.\setup.bat
```

`setup.bat` cài lại thư viện nếu có thay đổi rồi chạy TTTOS. Chỉ tắt đúng bản TTTOS của thư mục này,
không đụng bản khác nếu cài chung máy.

## Kiểm sau khi cập nhật

1. Mở `http://<máy>:<cổng>/health` (VPS: `https://<tên miền>/health`), phải trả về trạng thái ok.
2. Đăng nhập TTTOS, nhìn thanh bên: chỉ còn một dòng **TTTOS Store**.
3. Bấm vào, thấy nút **Quản lý TTTOS** và **Tìm gói mới**.

## Khi `git pull` báo xung đột

Thường do đã sửa tay file trong thư mục cài. Cất bản sửa rồi kéo lại:

```sh
git stash
git pull --ff-only
```
