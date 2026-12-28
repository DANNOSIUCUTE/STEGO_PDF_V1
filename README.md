# STEGO_PDF_V1 — PDF Steganography Tool

Công cụ giấu tin trong tệp PDF (**PDF Steganography**) có giao diện đồ họa (PyQt5), nhúng và trích xuất tệp bí mật bằng cách tận dụng cấu trúc cây đối tượng (Document Catalog) của định dạng PDF.

> **Đồ án môn học:** An toàn và phục hồi dữ liệu  
> **Đơn vị:** Khoa Công nghệ Thông tin — Trường Đại học Khoa học Tự nhiên, ĐHQG-HCM  
> **Tác giả:** Trần Lê Bảo Duy (22127089 — 22MMT)  
> **Báo cáo chi tiết:** Xem tệp [`report.pdf`](./report.pdf)

---

## 1. Tổng quan

### Cấu trúc cơ bản của tệp PDF

| Thành phần | Vai trò |
| :--- | :--- |
| **Header** | Xác định phiên bản PDF |
| **Body** | Chứa các đối tượng (`page`, `font`, `stream`, `dictionary`, ...) |
| **Cross-reference table (`xref`)** | Bảng ánh xạ đối tượng → vị trí byte |
| **Trailer** | Con trỏ dẫn đến `Root` object |

### Bài toán & Giải pháp

- **Vấn đề:** Gửi tệp bí mật (mã nguồn, tài liệu nhạy cảm, ...) dưới dạng `.zip` hoặc `.exe` dễ bị hệ thống kiểm duyệt chặn; còn tệp đính kèm (attachment) chuẩn của PDF sẽ hiện biểu tượng kẹp giấy ngay trên trình đọc.
- **Giải pháp:** Nhúng dữ liệu bí mật vào sâu trong cấu trúc nội tại của tệp PDF thông thường dưới dạng **Stream Object** nén `zlib`.
  - Người dùng mở tệp bằng trình đọc PDF chuẩn (Adobe Acrobat, Foxit, ...) chỉ thấy nội dung văn bản vỏ bọc, không ảnh hưởng bố cục (layout) và không xuất hiện cảnh báo.
  - Người nhận dùng công cụ chuyên dụng này để liệt kê, trích xuất hoặc xóa tệp ẩn bên trong.

---

## 2. Cơ chế hoạt động (The "Trick")

Thay vì chỉnh sửa bit màu (LSB) trong ảnh hay khoảng trắng trong văn bản như steganography truyền thống, công cụ tận dụng đặc tả cấu trúc cây của PDF để tạo vùng lưu trữ ẩn:

- **Vị trí lưu trữ:** `/Root -> /Names -> /Stego` (mảng tùy chỉnh trong Document Catalog).
- **Cấu trúc payload trong mỗi `pikepdf.Stream`:**

```text
[STEGO_SIGNATURE] + [0x0A] + [JSON HEADER] + [0x0A] + [ZLIB BLOB]
```

Trong đó:
- `STEGO_SIGNATURE`: Chuỗi chữ ký nhận diện `STEGO_PDF_V1`.
- `JSON HEADER`: Metadata chứa `signature`, `filename`, `size` (kích thước gốc), và cờ `deleted`.
- `ZLIB BLOB`: Dữ liệu nhị phân của tệp gốc đã nén bằng `zlib`.

### Tác động của các thao tác

- **Hide File (`embed_file`)**: Đọc tệp, nén `zlib`, đóng gói payload vào `pikepdf.Stream` và gắn vào mảng `/Stego` (tự tạo `/Names` và `/Stego` nếu chưa tồn tại). Không sửa nội dung trang hay tài nguyên gốc.
- **Extract File (`extract_file`)**: Tìm bản ghi chưa bị đánh dấu xóa, giải nén `zlib` và ghi ra thư mục đích mà không làm thay đổi tệp PDF.
- **Delete File (`delete_file`)**: Thực hiện **xóa logic** bằng cách đặt `deleted = True` và ghi lại stream (dữ liệu nhị phân vẫn còn trong tệp).
- **Save PDF (`save`)**: Ưu tiên lưu chế độ `incremental` khi ghi đè lên chính tệp gốc nhằm giảm thay đổi và hạn chế rủi ro hỏng tệp (có nhánh fallback nếu phiên bản `pikepdf` không hỗ trợ tham số `incremental`).

---

## 3. Cấu trúc mã nguồn

```text
.
├── pdf_stego_gui.py   # Mã nguồn chính (xử lý PDF Steganography & giao diện PyQt5)
├── report.pdf         # Báo cáo chi tiết đồ án
└── README.md          # Tài liệu dự án
```

### `class PDFStego` ([`pdf_stego_gui.py`](./pdf_stego_gui.py))
- `_registry()`: Bảo đảm tồn tại đường dẫn `/Root -> /Names -> /Stego`.
- `_serialize_payload()`: Đóng gói dữ liệu theo định dạng `signature -> JSON metadata -> blob nén`.
- `_parse_stream()`: Đọc stream, kiểm tra chữ ký `STEGO_PDF_V1`, tách header và blob.
- `_get_stego_records()`: Duyệt mảng `/Stego` và lọc các stream hợp lệ.
- `embed_file()`: Nén tệp, tạo metadata và thêm stream mới vào `/Stego`.
- `list_files()`: Liệt kê danh sách tệp ẩn (chỉ trả metadata, không kèm blob).
- `extract_file()`: Tìm bản ghi chưa xóa, giải nén và lưu ra đĩa.
- `delete_file()`: Đánh dấu `deleted = True` và ghi đè stream (xóa logic).
- `save()`: Lưu tệp PDF (ưu tiên `incremental` khi lưu đè tệp gốc).

### `class MainWindow` ([`pdf_stego_gui.py`](./pdf_stego_gui.py))
- Thiết lập giao diện PyQt5 gồm nhãn đường dẫn PDF, danh sách tệp ẩn (`ACTIVE` / `DELETED`) và các nút: `Load PDF`, `Hide File`, `Extract File`, `Delete File`, `Save PDF`.
- Kết nối trực tiếp các thao tác giao diện (`load_pdf`, `refresh_list`, `hide_file`, `extract_file`, `delete_file`, `save_pdf`) tới lớp `PDFStego`.

---

## 4. Cài đặt & Chạy chương trình

### Yêu cầu
- Python 3.x
- `pikepdf` (MIT License) — đọc/ghi PDF, tạo stream tùy chỉnh, hỗ trợ lưu incremental
- `PyQt5` (LGPL/GPL) — giao diện người dùng
- Thư viện chuẩn Python: `zlib`, `json`, `os`, `sys`

### Cài đặt thư viện

```bash
pip install pikepdf PyQt5
```

### Khởi chạy ứng dụng

```bash
python pdf_stego_gui.py
```

---

## 5. Hướng dẫn sử dụng nhanh

1. **Giấu tệp vào PDF:** `Load PDF` → `Hide File` (chọn tệp cần giấu) → `Save PDF` để lưu bản PDF có dữ liệu ẩn.
2. **Trích xuất tệp:** Chọn mục có trạng thái `ACTIVE` trong danh sách → `Extract File` → chọn thư mục đích.
3. **Xóa tệp (xóa logic):** Chọn mục trong danh sách → `Delete File` → `Save PDF` để lưu trạng thái `DELETED`.

---

## 6. Ảnh hưởng đến tệp PDF gốc

- Chỉ thêm trường `/Names` (nếu thiếu) và mảng `/Stego`; không chạm tới trang, font, ảnh hay chú thích có sẵn.
- Nội dung hiển thị của PDF không đổi vì các trình đọc chuẩn sẽ bỏ qua key lạ `/Stego`.
- Kích thước tệp tăng tương ứng với kích thước dữ liệu nén và metadata; thao tác `Delete` khi lưu `incremental` tạo thêm phiên bản cập nhật stream nên vẫn có thể tăng nhẹ dung lượng.
- Khi lưu `incremental`, các phiên bản cũ của stream vẫn tồn tại trong tệp và có thể bị phục hồi bằng công cụ forensic.

---

## 7. Giới hạn & Lưu ý vận hành

- **Không mã hóa / không mật khẩu:** Công cụ phục vụ mục đích học thuật; các công cụ phân tích cấu trúc PDF như `pdf-parser` hoặc `O2sumpdf` có thể phát hiện key `/Stego` và trích xuất stream nếu biết định dạng chữ ký.
- **Xóa logic:** Cờ `deleted` không xóa vật lý dữ liệu khỏi tệp cho đến khi PDF được tái ghi/đóng gói lại hoàn toàn.
- **Hiệu quả nén `zlib`:** Giảm dung lượng tốt với văn bản/dữ liệu nhị phân có tính lặp; ít tác dụng với dữ liệu đã nén sẵn (`.zip`, video, ...).
- **Quyền ghi & tương thích:** Cần quyền ghi khi lưu đè tệp gốc; mã nguồn có nhánh dự phòng cho phiên bản `pikepdf` cũ không hỗ trợ `incremental`.
- **An toàn bộ nhớ:** Chưa giới hạn kích thước đầu ra khi giải nén `zlib`, tiềm ẩn nguy cơ tấn công *zip-bomb* gây cạn RAM với tệp độc hại.

---

## 8. Mã nguồn mở sử dụng

- [pikepdf](https://github.com/pikepdf/pikepdf) (MIT License)
- [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) (LGPL/GPL)
- Thư viện chuẩn Python (`zlib`, `json`, `os`, `sys`)
