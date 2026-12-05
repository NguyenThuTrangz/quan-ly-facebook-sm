# SmockPoster – cấp 3 mới

App Windows (PowerShell 5.1 + WinForms): duyệt bài, đăng tường, up chéo group, kết bạn, chuẩn hoá profile, bằng đúng hồ sơ Chrome.

## Mở app
Nháy đúp `Start.cmd`. Mở lên là tab **Kho bài viết** và tự đồng bộ lịch n8n. Thư mục app nằm ở Desktop (`app\SmockPoster` trong dự án là liên kết trỏ tới đó). `project-root.txt` cạnh app ghi đường dẫn thư mục dự án cho kho bài, ảnh bìa, nhật ký; chuyển dự án thì sửa file này.

## App làm gì, bạn làm gì
App **không tự bấm nút trên Facebook**, không cào Facebook, không đọc cookie. App chuẩn bị dữ liệu, mở đúng hồ sơ, chép sẵn, giữ nhịp và ghi nhật ký; bạn dán và bấm Đăng / Lưu / Add friend.

## Hằng ngày
| Ai | Việc |
|---|---|
| n8n | Sinh Lịch SM, tải ảnh gốc, làm ảnh KE Studio (22:00) |
| Copilot | Viết 3 bản caption; lọc ứng viên kết bạn |
| App | Ghép khối liên hệ cố định (WhatsApp 490, web, Instagram, Facebook), giữ kho duyệt, luồng đăng, ghi Nhật Ký SM |
| Bạn | Duyệt bài, đăng, chia sẻ, kết bạn |

## Kho bài viết
*Đồng bộ n8n* → *Gửi Copilot viết (tất cả bài chờ)* → khi xong, chọn bản caption, sửa, bỏ ảnh không dùng → **Duyệt**. Chỉ bài đã duyệt mới vào *Luồng bài đăng*.
*Tạo bài mới…*: chọn thư mục ảnh gốc (+ `caption.txt` hoặc caption trong clipboard), app chạy KE Studio. Cần Node.js.

## Đăng tường / Up chéo
Nút đánh số theo thứ tự. Chia sẻ: 5 group, nghỉ 3 phút ± 33 giây, 5 group; tối đa 10 mỗi bài. Facebook chặn → bấm nút chặn, khoá đến hết ngày.

## Kết bạn
Nguồn ứng viên: *Dán ứng viên* (mỗi dòng `Tên | ghi chú công khai | link trang cá nhân`) hoặc sheet **Add Friend**. *Gửi Copilot lọc* chỉ gửi tên + ghi chú (không link, không số điện thoại / email). Tối đa **3 lời mời / hồ sơ / ngày**, cách nhau 20 phút (sửa ở đầu `src\Friends.ps1`).

## Chuẩn hoá profile
*Thêm nhiều hồ sơ…* → điền tên smock, nơi sống → kéo file ảnh đại diện vào dòng → *Tạo ảnh bìa* (khung `thiet-ke\anh-bia`, cần Python + Pillow) → *Việc kế tiếp (mọi hồ sơ)* đi lần lượt: ảnh đại diện, bìa, tiểu sử, nơi sống, công việc, liên hệ. Phần Giới thiệu có thể điền tự động bằng extension **Edit Profile FB**.

## Hồ sơ Chrome
Chỉ đọc `Local State`. Tên Chrome gốc hoặc tên tự đặt chứa `die` → loại (`Test-DieName`). Lỡ đặt nhầm: xoá dòng trong `%LOCALAPPDATA%\SmockPoster\profiles.json`. Chỉ Chrome (SM03 chạy Edge chưa dùng được).

## Dữ liệu
`%LOCALAPPDATA%\SmockPoster\`: profiles, queue, groups, blocked, friends, kits (.json), avatars, covers. Trạng thái duyệt: `anh-dang-bai\<mã>\duyet.json`.

## Mã nguồn / kiểm thử
`src\`: Profiles, Tasks, Content, Friends, ProfileKit (logic) · UI*.ps1 (giao diện).
`powershell -NoProfile -ExecutionPolicy Bypass -File tests\Test.ps1`

Logo K-Global: `assets\` (icon, dải đầu trang, logo chìm), `src\Theme.ps1`. Lối tắt màn hình `SmockPoster.lnk`; chuyển thư mục app thì dùng `Start.cmd`.
