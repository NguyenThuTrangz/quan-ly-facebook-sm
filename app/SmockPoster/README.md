# SmockPoster

App Windows (PowerShell 5.1 + WinForms) quản trị luồng bài đăng: đăng tường và up chéo lên group bằng đúng hồ sơ Chrome.

## Mở app
Nháy đúp `Start.cmd`. Có thể chép cả thư mục đi nơi khác.

## App làm gì, bạn làm gì
App **không tự bấm nút trên Facebook** và không đọc cookie/phiên đăng nhập. App mở đúng hồ sơ, chép sẵn caption / ảnh / tên group, giữ nhịp, ghi trạng thái; bạn dán và bấm Đăng.

1. Chọn hồ sơ bên trái. **Đổi tên** cho bắt đầu bằng `SM01`…`SM08` nếu muốn lấy group từ sheet và ghi Nhật Ký SM.
2. Tab **Luồng bài đăng** → *Thêm gói bài…* → chọn thư mục `anh-dang-bai\Kxxx` (`caption-remake.txt` hoặc `caption.txt`, ảnh trong `remake\` nếu có).
3. Tab **Đăng tường**: nút 1 → 2 → 3, đăng trên Facebook, dán link bài, nút 4.
4. Tab **Up chéo group**: *Lấy group từ sheet* hoặc *Dán danh sách group* (mỗi dòng `Tên | link`). Nút 1 → chia sẻ trên Facebook → nút 2. Đủ 5 group app bắt nghỉ 3 phút ± 33 giây; tối đa 10 group mỗi bài.
5. Facebook báo chặn / spam: bấm **Facebook chặn / cảnh báo** → hồ sơ bị khoá chia sẻ đến hết ngày.

## Hồ sơ Chrome
- Đọc `%LOCALAPPDATA%\Google\Chrome\User Data\Local State` (chỉ đọc).
- Hồ sơ có `die` trong tên Chrome hoặc tên tự đặt bị loại (hàm `Test-DieName`, `src\Profiles.ps1`). Lỡ đặt tên có `die`: xoá dòng đó trong `%LOCALAPPDATA%\SmockPoster\profiles.json`.
- Chỉ Chrome. Nick chạy trên Edge (SM03) chưa dùng được.

## Dữ liệu app
`%LOCALAPPDATA%\SmockPoster\`: `profiles.json`, `queue.json`, `groups.json`, `blocked.json`.
Nhật Ký SM chỉ được ghi khi app nằm trong thư mục dự án (`tools\ghi-log-webhook.ps1`) và tên hồ sơ bắt đầu bằng `SMxx`.

## Mã nguồn / kiểm thử
`src\Profiles.ps1` (hồ sơ), `src\Tasks.ps1` (hàng đợi, group, nhịp), `src\UI.ps1` (giao diện), `SmockPoster.ps1` (khởi động).
`powershell -NoProfile -ExecutionPolicy Bypass -File tests\Test.ps1`
