# Luồng vận hành 3 cấp – nhánh Smock (kiểm thực tế 05/12/2026, ~09:50)

Nguồn: cấu trúc đọc từ database n8n đang chạy, mã sinh workflow `ops/build_level1.py`, repo `smock-level2-copilot`, tác vụ Windows và tác vụ hẹn giờ Claude.

## 0. Kết luận nhanh: chỗ đang hỏng / lệch

| # | Mức | Vấn đề | Hậu quả |
|---|---|---|---|
| 1 | **Hỏng** | **L1-06 lỗi 15/15 lượt từ 30/11**: `git pull --rebase` trong repo cấp 2 dừng vì còn file chưa commit (`data/weekly/bao-cao-ngay.csv`, `inbox/reports/RPT-20261129-001.json`) | Cầu cấp 1 ↔ cấp 2 đứt: không đẩy việc, không kéo kết quả, báo cáo tuần không tới Copilot (05:30 hôm nay "Có 0 việc") |
| 2 | **Lệch** | Hai cấp 3 cùng tồn tại: 2 tác vụ Claude vẫn bật, SmockPoster mới | Claude đăng theo giờ lịch mà không qua bước duyệt trong app |
| 3 | **Lệch** | Tab Tài khoản ghi SM07 "Hoạt động" (đã tạm ngắt 04/12) | L1-02 vẫn xếp lịch cho SM07 (tối nay có K207) |
| 4 | Thiếu | Node Telegram ở L1-02/04/05/06 đều **tắt**; ping giám sát L1-07 **tắt** | Báo cáo và cảnh báo chỉ nằm trong lịch sử chạy n8n, không ai nhận |
| 5 | Thiếu | `Smock Lead Hunter` **tắt** | Tab Lead Hunter không có lead mới; L1-05/06 vẫn đọc tab này |
| 6 | Tạm tắt | Phái sinh caption (`L2_CAPTION_JOBS` = 0, `USE_POOL_DERIVED` = false) | Copilot không còn nhận việc caption từ n8n; chỉ nhận từ SmockPoster |
| 7 | Cũ | `ops/KIEN-TRUC-3-CAP.md`, mục kiến trúc trong `CLAUDE.md` | Giờ chạy và tên tab trong đó không còn đúng; dùng file này |

## 1. Bức tranh tổng

```
 Workbook KE (content: 3. CONTENT GROUP, CATHIE, Dung, Kim Anh) + folder ảnh Drive
        │ đọc
        ▼
┌──────────────── CẤP 1 · n8n (PC này, 24/7) ────────────────┐
│ L1-02 sinh lịch ─► Lịch SM ─► L1-03 gói bài ─► anh-dang-bai\Kxxx │
│ L1-01 webhook log ◄──────────────────────────┐                  │
│ L1-04 báo cáo · L1-05 kiểm · L1-07 sao lưu · L1-08 tab Report   │
│ L1-06 cầu nối cấp 2  (ĐANG HỎNG)             │                  │
└──────┬───────────────────────────────────────┼──────────────────┘
       │ file JSON qua git                     │ POST /webhook/smock-log
       ▼                                       │
┌─ CẤP 2 · Copilot ─┐              ┌───────── CẤP 3 ─────────────┐
│ repo smock-level2 │◄── inbox ────│ SmockPoster (bạn bấm)       │
│ 05:30 run-level2  │──  outbox ──►│ Claude smock-luong-1/2      │
└───────────────────┘              └──────────┬──────────────────┘
                                              ▼
                                   Facebook (SM01–SM06)
```
Ba kênh bàn giao duy nhất: **Google Sheet chính** (trạng thái), **thư mục `anh-dang-bai\`** (gói bài), **repo git `smock-level2-copilot`** (việc cho Copilot).

## 2. Kho dữ liệu: ai ghi, ai đọc

| Nơi | Nội dung | Ghi | Đọc |
|---|---|---|---|
| Tab **Tài khoản** | Nick, trạng thái ("Hoạt động", "hạn chế group", "Tạm ngắt") | Bạn | L1-02, 04, 06 |
| Tab **Target + Workload** | KPI ngày/tháng từng nick | Bạn + agent dọc | L1-02, 04, 06 |
| Tab **Lịch SM** (A ngày, B giờ, C nick, F lệnh, G duyệt, H trạng thái, I link, J ghi chú) | Việc từng ngày | L1-02 thêm dòng; L1-03 ghi J; L1-01 ghi H, I | L1-03…06, 08, cấp 3 |
| Tab **Nhật Ký SM** (A–J + K mã log) | Mỗi việc đã làm | L1-01 | L1-02, 04, 06, 08, công thức tab Report |
| Tab **Join Group SM** | Group theo STT, cột trạng thái từng nick | L1-01 (join_da/join_cho), bạn | L1-02, 08, SmockPoster |
| Tab **Add Friend** | Danh sách kết bạn | Bạn; L1-02 giữ chỗ cột C | L1-02, 08, SmockPoster |
| Tab **Group Score** | Điểm group | L1-06 (từ Copilot) | L1-02, 06 |
| Tab **Pool Content SM** | Caption phái sinh chờ duyệt | L1-06 | L1-02, 03, 04, 06 |
| Tab **Lead Hunter** | Lead | Smock Lead Hunter | L1-05, 06 |
| Tab **Report** | KPI / Thực tế / theo ngày / bằng chứng | Công thức + L1-08 | Sếp |
| Workbook **KE** | Content gốc + link folder ảnh | Team content | L1-02, 03, 04, 06 |
| `anh-dang-bai\<mã>\` | `caption.txt`, `01.jpg…`, `remake\`, `caption-remake.txt`, `duyet.json` | L1-03, cấp 3 | Cấp 3 |

## 3. Cấp 1 – từng workflow

Sức khoẻ tính từ 30/11 (thành công / lỗi).

### L1-01 Webhook ghi log + trạng thái — 150 / 0
**Kích hoạt:** `POST http://localhost:5678/webhook/smock-log`, header `X-Smock-Token` (chỉ trong máy).
**Input:** `{ma_tk, loai_viec, noi, noi_dung, trang_thai, so_luong, lich_row?, url?, che_do?, join_da?, join_cho?}` hoặc `{type:'status', tab, row, status, note}`.

| Node | Làm gì | Vào → Ra |
|---|---|---|
| Webhook smock-log | Nhận POST | request |
| Kiểm tra dữ liệu | Kiểm token, mã nick, loại việc, trạng thái, link facebook; cấm trường SĐT/email; tạo **mã log** | body → dòng 11 cột + lệnh cập nhật |
| Hợp lệ? → Trả lỗi 400 | Sai thì trả lý do | |
| Là log? | Tách log và cập nhật trạng thái | |
| Đọc cột Mã log → Đã ghi chưa? → Mới? | Chống ghi trùng | `Nhật Ký SM!K:K` |
| Ghi Nhật Ký SM | Append 1 dòng | `Nhật Ký SM!A:K` |
| Có dòng lịch? → Ghi Done vào Lịch SM | H = Done / Lỗi / Bỏ qua, I = link; điền cột nick ở Join Group SM | `Lịch SM!H:I`, `Join Group SM` |
| Trả OK | Phản hồi `{ok, ma_log, duplicate}` | |
| Tạo lệnh cập nhật trạng thái → Ghi trạng thái → Trả OK | Nhánh `type=status` | cột Trạng thái của tab chỉ định |

**Trỏ tới:** Report tự nhảy số, L1-02 tính đèn sức khoẻ, L1-04 báo cáo.

### L1-02 Sinh Lịch SM — 12 / 0
**Kích hoạt:** 21:30; bù mỗi giờ :20 từ 05–11h. Chạy trước 12h → lịch hôm nay, sau 12h → ngày mai; đã có lịch ngày đó thì dừng.

| Node | Lấy gì |
|---|---|
| Đọc Tài khoản / Target + Workload | Nick "Hoạt động", KPI |
| Đọc Join Group SM / Add Friend / Lịch SM / Group Score | Group, người cần add, lịch cũ, điểm group |
| Đọc Pool Content SM / content KE / content tường KE | Kho content (CG, CT, DG, KA) |
| Đọc Nhật Ký SM | Đã đăng gì; cảnh báo FB 2 ngày → đèn Đỏ/Vàng |
| **Sinh lịch** (code) | 3 khung VN 06–08 / 09–11 / 19–22, mỗi nick mỗi khung 1 bài tường `đăng tường Kxxx (remake <nguồn>)`, không chia sẻ group; thêm tim story, lướt, tương tác, join, kết bạn; chia 2 luồng; content lâu chưa dùng lấy trước |
| Có việc mới? → Ghi Lịch SM | Append dòng (G=Có, H=Chờ, J="sinh bởi n8n L1-02 · luồng n · khung") |
| Có người kết bạn? → Giữ chỗ kết bạn | `Add Friend!C` = "Đã xếp SMxx ngày" |
| Báo nhóm (tắt) | Telegram |

### L1-03 Chuẩn bị gói bài — 8 / 6 (đã sửa 05/12 09:40)
**Kích hoạt:** 22:00; bù :25 từ 05–11h. **Input:** dòng đăng bài từ hôm nay, chưa "Gói sẵn".

| Node | Làm gì | Ra |
|---|---|---|
| Đọc Lịch SM, Pool, content KE, content tường KE | Dữ liệu | |
| Chọn bài cần gói | Ghép mã Kxxx với bài nguồn, đổi số WhatsApp → 490, lấy id folder/file Drive | danh sách bài |
| Có bài? → Tạo thư mục gói → Tạo caption.txt → Ghi caption.txt | Caption **gốc** | `anh-dang-bai\Kxxx\caption.txt` |
| Liệt kê ảnh trong folder Drive → Tách từng ảnh | Mỗi ảnh một item | |
| Tải ảnh JPG 2048px → Lưu ảnh vào gói | Ảnh lỗi chỉ bỏ ảnh đó | `01.jpg…` |
| Gom kết quả theo bài → Ghi trạng thái gói | "Gói sẵn n/n" hoặc "Lỗi gói k/n" (lượt sau gói lại) | `Lịch SM!J` |
| Làm lại ảnh bằng KE Studio | `tools\ke-studio-remake.mjs` (mẫu ghép → 1 ảnh) | `Kxxx\remake\` |

**Trỏ tới:** cấp 3 mở thư mục này. Caption remake **không** do n8n viết.

### L1-04 Báo cáo ngày + đèn — 1 / 0
23:50. Đọc Nhật Ký, KPI, Lịch, Tài khoản, kho content → **Tính báo cáo + đèn** (Đỏ: có cảnh báo FB; Vàng: lỗi > xong hoặc thiếu bài; tồn kho Đầy/Vừa/Ít) → Gửi nhóm (**tắt**). Không ghi sheet. Ít lượt vì máy thường ngủ lúc 23:50 và không có lượt bù.

### L1-05 Kiểm hợp đồng + việc kẹt — 2 / 0
05:40 và 21:50. Đọc dòng tiêu đề mọi tab → **Kiểm tiêu đề** (cột bị đổi/dời) → Đọc Lead Hunter, Lịch SM → **Tìm việc kẹt** (bài thiếu gói, lead chờ > 48h, việc hôm qua còn "Chờ") → Báo (**tắt**).

### L1-06 Cầu nối cấp 2 — 0 / 15 (**hỏng**)
Hai nhánh:
- **Đẩy việc** (22:15; bù 08:35 T2–T7): đọc Lịch, Pool, KE, Group Score, Nhật Ký, Lead, Tài khoản, KPI → `git pull` ← *lỗi ở đây* → Đọc việc đã gửi → **Tạo file việc**: caption phái sinh (đang 0), group "Chờ chấm" → `inbox/groups`, Chủ nhật: `inbox/reports` + `data/weekly/*.csv` (chỉ số liệu) → Ghi inbox → commit + push.
- **Kéo kết quả** (06:30, 09:30, 11:30, 14:30, 16:30): `git pull` → Đọc outbox → **Kiểm + chuyển thành lệnh ghi** (chỉ nhận CAP/GRP/RPT) → caption → `Pool Content SM` "chờ duyệt"; điểm group → `Group Score!F:Q` → chuyển file sang `done/` → báo lỗi (tắt).

Khi sửa xong: caption bài tường do SmockPoster gửi cũng sẽ được nhánh kéo chép vào Pool Content SM và chuyển sang `done/` (app vẫn đọc được; Pool không được dùng). File `FRD-…` (kết bạn) bị n8n báo "sai task_id" và để nguyên ở outbox.

### L1-07 Heartbeat + sao lưu — 261 / 0
Mỗi 10 phút ping (**tắt**). 00:15 xuất mọi workflow vào `C:\n8n-backup\<ngày>`, xoá bản > 30 ngày.

### L1-08 Tab Report — 255 / 0
Mỗi 10 phút: đọc Nhật Ký, tiêu đề Report, Lịch, Join Group, Add Friend → **Tính số thực tế** → ghi công thức dòng 3 + bảng theo nick, bảng theo ngày, bằng chứng 7 ngày (link bài từ `Lịch SM!I`) → `Report!B3…`, `A5:I304`.

### L1-09 (tắt, chạy 1 lần) · Smock Lead Hunter (tắt)
Lead Hunter khi bật: 6 giờ/lần → Search Query List → Serper → chuẩn hoá, lọc từ xấu, bỏ trùng (theo `Lead Hunter!B`), giới hạn → LLM phân loại → lọc ý định cao → LLM trích → ghi tab Lead Hunter "Chờ duyệt".

### Giữ n8n sống
Tác vụ Windows `Smock n8n` (chạy n8n) và `Smock n8n watchdog` (10 phút, tự khởi động lại). Rủi ro đã gặp: máy ngủ; credential Google hết hạn (28/11) → phải đăng nhập lại trong n8n.

## 4. Cấp 2 – GitHub Copilot (`C:\smock-level2-copilot`)

**Kích hoạt:** tác vụ `Smock Copilot cap 2` 05:30 (`scripts/run-level2.ps1`), hoặc SmockPoster gọi ngay.
**Luồng:** `git pull` → mỗi file `inbox/*` chưa có kết quả → Copilot CLI (chỉ được ghi file và chạy validate; cấm git, mạng, xoá) → `scripts/validate.py` → hợp lệ thì commit + push, sai thì chuyển vào `logs/`.

| Loại | Input | Output | Ai tạo việc | Ai nhận |
|---|---|---|---|---|
| `CAP` type group | caption gốc | 3 biến thể 60–120 từ, có `{{MA_BAI}}` | L1-06 (đang tắt) | L1-06 → Pool Content SM |
| `CAP` type wall | caption gốc đã bỏ liên hệ | 3 bản đầy đủ bố cục | SmockPoster (số ≥ 500) | SmockPoster (ghép khối liên hệ) |
| `GRP` | tên, link, file text group | 8 điểm + hạng A/B/C/Loại | L1-06 (Group Score "Chờ chấm") | L1-06 → Group Score |
| `RPT` (Chủ nhật) | `data/weekly/*.csv` | báo cáo tuần | L1-06 | Người đọc trong repo |
| `FRD` | tên + ghi chú ứng viên (không link) | keep, điểm, lý do | SmockPoster | SmockPoster |

## 5. Cấp 3

### 5a. Claude (đang bật)
`smock-luong-1` (SM01, SM03, SM05) và `smock-luong-2` (SM02, SM04, SM06), nổ mỗi giờ trong 06–11h, 14–17h, 19–23h. Đọc Lịch SM (CSV công khai) → dòng đến hạn của luồng → thao tác Facebook qua tiện ích Chrome → webhook L1-01. Bài tường: ảnh `remake\`, tự viết `caption-remake.txt`, đăng, **không** chia sẻ group (bạn tự chia sẻ). Đẩy sự cố vào dashboard Smock Radar.

### 5b. SmockPoster (`Desktop\SmockPoster`, bạn thao tác)
| Tab | Đọc | Ghi |
|---|---|---|
| Kho bài viết | Lịch SM (bài tường từ hôm nay), gói `anh-dang-bai`, outbox/done Copilot | `duyet.json`, `caption-remake.txt`, inbox Copilot (tự commit + push, chạy run-level2) |
| Đăng tường | Gói đã duyệt | Webhook L1-01 kèm dòng lịch + link |
| Up chéo group | Join Group SM / dán tay | Webhook (nơi = "Group …") |
| Kết bạn | Add Friend / dán tay | Inbox `friends`, webhook "Kết bạn" |
| Chuẩn hoá profile | Avatar bạn đưa, khung ảnh bìa | Dữ liệu cục bộ `%LOCALAPPDATA%\SmockPoster` |

App không tự bấm trên Facebook và **không** làm tim story / lướt / tương tác / join.

## 6. Hành trình một bài tường

1. Team content thêm bài vào workbook KE (+ folder ảnh mở quyền).
2. 21:30 L1-02 xếp `đăng tường K210 (remake CG5)` vào Lịch SM.
3. 22:00 L1-03 tải caption gốc + ảnh → `anh-dang-bai\K210`, ghi J "Gói sẵn", làm ảnh `remake\`.
4. Sáng: SmockPoster đồng bộ → gửi Copilot → duyệt → `caption-remake.txt`. (Hoặc Claude tự viết nếu dùng luồng Claude.)
5. Đến giờ: đăng trên Facebook → webhook L1-01 → Nhật Ký SM + Lịch SM H=Done, I=link.
6. Report nhảy số ngay (công thức); L1-08 thêm link bằng chứng; L1-04 tổng kết tối.
7. Bạn chia sẻ bài lên group, ghi lại qua tab Up chéo → tính vào "Đăng bài Group".

## 7. Nên sửa theo thứ tự
1. L1-06: commit/bỏ 2 file đang treo trong repo cấp 2, đổi lệnh thành `git pull --rebase --autostash`, cho nhận thêm `FRD`.
2. Chốt một cấp 3 cho việc đăng bài (app hay Claude).
3. Sửa trạng thái SM07 trên tab Tài khoản.
4. Bật một kênh cảnh báo (Telegram) để lỗi như L1-03, L1-06 không bị im lặng nhiều ngày.
