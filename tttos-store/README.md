# TTTOS Store

Kho gói riêng của TTTOS, chạy SONG SONG và TÁCH RIÊNG với Javis Store (dòng "TTTOS Store" dưới "Javis Store").

- `index.json`: danh mục (390 gói `tttos.*`, mỗi gói có `goc` = mã gốc ở Javis Store, token ước tính, mức tốn, câu hỏi mẫu)
- `dist/`: các tệp gói .zip (kèm .json mô tả từng gói)
- `quan-ly.json`: sổ quản lý (nhãn, bộ chế độ, khoá kho, nguồn Tìm gói mới, lịch quét, chỗ sao lưu)
- `tim-moi.json`: kết quả Tìm gói mới gần nhất
- `plugin/tttos-store/`: bản gốc plugin (chép vào server/plugins bằng `gan-lai-tttos.bat`)
- `tools/dung_kho.py`: dựng lại toàn bộ kho từ Javis Store (không tốn token AI)
- `tools/gan_lai.py` + `gan-lai-tttos.bat`: gắn lại sau khi cập nhật Javis
- `day-len-github.bat`: đẩy kho lên repo GitHub riêng tư

Cấu hình Javis: `server/settings.json` → `packs.tttos_stores` = `["tttos-store/index.json"]`.
