"""Sinh các workflow n8n cấp 1 (ops/../n8n/level1/*.json) từ một chỗ, để cả bộ dùng chung hằng số.

Chạy:  py -I -X utf8 ops/build_level1.py
Sau khi import vào n8n: chọn credential cho các node có ghi "CHỌN CREDENTIAL", đổi các hằng số trong node "Cấu hình".
"""
import json, uuid, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "n8n" / "level1"
OUT.mkdir(parents=True, exist_ok=True)
CONTRACT = json.loads((ROOT / "ops" / "contract.json").read_text(encoding="utf8"))
SHEET = CONTRACT["sheet_id"]
API = "https://sheets.googleapis.com/v4/spreadsheets/" + SHEET

CONFIG_JS = r"""// ===== Cấu hình chung cấp 1 (sửa ở đây) =====
const CFG = {
  SHEET_ID: '%s',
  TOKEN: 'DOI_TOKEN_O_DAY',                 // trùng biến SMOCK_LOG_TOKEN trên máy cấp 3
  PACK_DIR: 'C:/claude remote/anh-dang-bai', // thư mục gói bài cấp 3 đọc
  L2_REPO: 'C:/smock-level2-copilot',        // bản clone repo cấp 2 trên máy này
  // Giờ làm việc theo THỊ TRƯỜNG (người dùng chốt 22/11/2026, máy treo 24/24, chạy cả tuần): khung giờ ghi theo giờ địa phương
  // của thị trường, tự quy đổi sang giờ VN theo ngày (tự đổi khi Mỹ/Anh vào giờ mùa hè). Khách chính: boutique/shop online US, sau đó UK/EU.
  MARKET_WINDOWS: [
    { name: 'US tối', tz: 'America/New_York', from: '19:00', to: '21:45' },    // = VN 07:00–09:45 (mùa đông) / 06:00–08:45 (mùa hè)
    { name: 'UK/EU sáng', tz: 'Europe/London', from: '08:00', to: '10:30' },  // = VN 15:00–17:30 / 14:00–16:30 (cũng là tối ở Úc)
    { name: 'US sáng', tz: 'America/New_York', from: '08:00', to: '11:30' },   // = VN 20:00–23:30 / 19:00–22:30
  ],
  NICK_GROUP_GAP_MIN: 60,       // 2 bài group của CÙNG 1 nick cách nhau tối thiểu (phút)
  TEAM_GROUP_GAP_MIN: 6,        // 2 bài group bất kỳ của cả đội cách nhau tối thiểu (phút)
  GROUP_REPOST_DAYS: 3,         // 1 nick không đăng lại cùng 1 group trong ngần này ngày; cả đội không trùng group trong ngày
  TASK_GAP: [2, 4], BLOCK_GAP: [6, 12], // phút giữa 2 việc trong cụm / giữa 2 cụm
  LANES: 2,                     // số luồng chạy song song: mỗi luồng = 1 phiên Claude cấp 3 + nhóm trình duyệt riêng
  JG_COL: { SM01: 3, SM02: 4, SM03: 5, SM04: 8, SM05: 9, SM06: 10, SM07: 11, SM08: 12 }, // cột nick trong tab Join Group SM (D,E,F,I..M)
  JG_TIER_COL: 6,               // cột G "Tier" tab Join Group SM — dùng khi tab Group Score chưa chấm
  K_START: 122,                 // mã bài Kxxx lớn nhất đã dùng trước khi có n8n (Smock Radar)
  CONTENT_REUSE_DAYS: 7,        // bộ ảnh được phái sinh caption mới sau ngần này ngày
  // ---- Trần cứng chống spam (chế độ nào cũng không vượt) ----
  MAX_GROUP_PER_NICK: 5,        // bài group/nick/ngày tối đa, dù cột G tab Target ghi cao hơn
  MAX_WALL_PER_NICK: 3,         // bài tường/nick/ngày tối đa (lưới an toàn nếu cột D gõ nhầm)
  // 04/12 người dùng chốt cách đăng mới: 3 khung giờ VN cố định, MỖI NICK mỗi khung 1 bài tường (content remake: ảnh KE Studio +
  // caption viết lại) rồi CHIA SẺ bài đó lên 10 group (phase 1: 5 group ngay sau khi đăng; phase 2: 5 group sau 3 phút ± 33 giây).
  // 'market' = cách cũ (khung giờ thị trường, bài group đăng thẳng). Nick hạn chế group / đèn Đỏ → chỉ đăng tường, không chia sẻ.
  POST_MODE: 'share',
  SHARE_SLOTS: [['Sáng sớm', '06:00', '08:00'], ['Sáng', '09:00', '11:00'], ['Tối', '19:00', '22:00']],   // giờ VN
  SHARE_GROUPS: 10,             // số group chia sẻ mỗi bài (2 phase × 5)
  SHARE_BY_CLAUDE: false,       // 04/12 người dùng chốt: Claude chỉ đăng tường rồi báo, người dùng TỰ chia sẻ lên group (SM01 bị FB chặn spam khi chia sẻ 10 group)
  SHARE_MIN_JOIN: 10,           // nick có < ngần này group đã join → join ít nhất 3 group/ngày
  GROUP_RAMP_START: '',         // vd '2026-11-23' = tuần 1 của lộ trình 3→4→5; để trống = chỉ theo cột G (≤ MAX_GROUP_PER_NICK)
  GROUP_RAMP: [3, 4, 5],        // trần bài group/nick theo tuần thứ 1, 2, 3+ kể từ GROUP_RAMP_START
  // ---- Kiểm tồn kho content (L1-02 xếp bài, L1-06 gửi việc cấp 2, L1-04 báo cáo) ----
  STOCK_FULL_DAYS: 7,           // tồn > ngần này ngày → "Đầy": lấp đủ slot, ưu tiên content gốc cũ/đúng mùa, giảm phái sinh
  STOCK_LOW_DAYS: 2,            // tồn < ngần này ngày → "Ít": vẫn bình thường, đẩy mạnh phái sinh cấp 2, báo ở L1-04
  // 18/11 người dùng chốt: CHỈ dùng caption gốc KE, không phái sinh, không ghi mã Kxxx lên caption, WhatsApp = số dưới.
  USE_POOL_DERIVED: false,      // false = bỏ caption phái sinh (tab Pool Content SM) khỏi kho
  WHATSAPP: '+84 855 555 490',  // số WhatsApp chung SM01–SM03: thay mọi số điện thoại trong caption gốc KE
  L2_CAPTION_JOBS: { 'Đầy': 0, 'Vừa': 0, 'Ít': 0 },    // số việc phái sinh caption L1-06 gửi mỗi lượt (0 = tắt phái sinh)
  RECLAIM_UNPOSTED: true,       // content đã xếp lịch nhưng KHÔNG đăng (H ≠ Done, I trống, Nhật Ký không có) → trả lại kho để xếp bù
  RECLAIM_AFTER_DAYS: 2,        // chỉ lấy lại dòng lịch cũ hơn ngày đích ngần này ngày (chờ log/webhook trễ, tránh đăng trùng)
  PERSONA_IN_POOL: false,       // caption persona GRACIE/LILY/EMILY: chưa có node đọc → chưa tính vào kho
  // 28/11 người dùng cho dùng tab persona CATHIE (workbook KE) làm bài TƯỜNG khi kho CG hết → mã CT<STT>, chỉ đăng tường
  // 29/11 thêm tab Dung, Kim Anh (KE, "CONTENT ĐĂNG TRANG CÁ NHÂN") → mã DG<STT>, KA<STT>, chỉ đăng tường
  WALL_TABS: { 'CATHIE': { code: 'CT', skip: [17] },   // CT17 = Halloween (hết mùa)
               'Dung': { code: 'DG', skip: [] }, 'Kim Anh': { code: 'KA', skip: [] } },
  // Chế độ "Đầy": ưu tiên caption có từ khoá đúng mùa theo THÁNG của ngày đích (cuối năm khách làm collection đầu năm + hè)
  SEASON: {
    11: "valentine|st\\.? ?patrick|easter|mother'?s day|summer|spring",
    12: "valentine|st\\.? ?patrick|easter|mother'?s day|summer|spring",
    1: "st\\.? ?patrick|easter|mother'?s day|summer|spring",
    2: "easter|mother'?s day|summer|spring|4th of july",
    3: "mother'?s day|summer|4th of july|back to school",
  },
};
// Kho content dùng tab có sẵn, KHÔNG cần tab riêng:
//  - workbook KE, tab '3. CONTENT GROUP' (A STT, B TEXT, C MEDIA) → mã CG<STT>
//  - tab 'Pool Content SM' (A STT, B Content, C Ảnh/Video, D Phân loại) → mã PC<STT>; Phân loại có "chờ duyệt" thì chưa dùng
//  - content đã dùng / mã bài Kxxx: đọc từ cột F, J tab 'Lịch SM' (vd "đăng group K123 (CG13) → group 5")
// Tab bài tường KE (CATHIE, Dung, Kim Anh): cột C ảnh là chip/hyperlink Drive → đọc bằng spreadsheets.get
// (node 'Đọc content tường KE', mỗi tab một phần tử sheets[], nhận theo properties.title), không qua /values
const ctRows = () => { let j; try { j = $('Đọc content tường KE').first().json || {}; } catch (e) { return []; }
  const out = [];
  for (const sh of j.sheets || []) { const cfg = CFG.WALL_TABS[((sh.properties || {}).title || '').trim()]; if (!cfg) continue;
    const rd = (((sh.data || [])[0]) || {}).rowData || [];
    rd.forEach((r, i) => { const v = r.values || []; const t = k => String((v[k] || {}).formattedValue || '');
      const s = t(0).trim(); if (!/^\d+$/.test(s) || !t(1).trim() || cfg.skip.includes(+s)) return;
      const m = v[2] || {}; const uri = m.hyperlink || (m.chipRuns || []).map(c => ((c.chip || {}).richLinkProperties || {}).uri).find(Boolean) || t(2);
      out.push({ id: cfg.code + s, caption: t(1), media: uri || '', kind: 'wall', row: i + 2 }); }); }
  return out; };
const buildPool = (ke, pool) => {
  const out = [];
  // row = số dòng thật trên sheet (KE đọc từ A3, Pool Content SM đọc từ A2)
  ke.forEach((r, i) => { const s = String(r[0] || '').trim(); if (/^\d+$/.test(s) && String(r[1] || '').trim()) out.push({ id: 'CG' + s, caption: r[1], media: r[2] || '', kind: 'any', row: i + 3 }); });
  out.push(...ctRows());
  if (CFG.USE_POOL_DERIVED) pool.forEach((r, i) => { const s = String(r[0] || '').trim(); if (/^\d+$/.test(s) && String(r[1] || '').trim() && !/chờ duyệt/i.test(r[3] || ''))
    out.push({ id: 'PC' + s, caption: r[1], media: r[2] || '', kind: /tường|wall/i.test(r[3] || '') ? 'wall' : 'any', note: r[3] || '', row: i + 2 }); });
  return out;
};
const lichText = r => (r[5] || '') + ' ' + (r[9] || '');
const usedContent = lich => { const s = new Set(); for (const r of lich) for (const m of lichText(r).matchAll(/\b(CG|PC|CT|DG|KA)(\d+)\b/g)) s.add(m[1] + m[2]); return s; };
const maxKOf = (lich, start) => { let k = start; for (const r of lich) for (const m of lichText(r).matchAll(/\bK(\d{3,})\b/g)) k = Math.max(k, +m[1]); return k; };
const vnNow = () => new Date(new Date().toLocaleString('en-US', { timeZone: 'Asia/Ho_Chi_Minh' }));
const isoOf = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const vnOf = d => `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}`;
const sameDay = (s, d) => { s = String(s || '').trim(); return s.startsWith(isoOf(d)) || s.startsWith(vnOf(d)); };
const pDay = s => { s = String(s || ''); let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); if (m) return new Date(+m[1], +m[2] - 1, +m[3]);
  m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(s); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
// Ngày đích: chạy sáng (trước 12h) → hôm nay; chiều/tối → ngày kế tiếp. Từ 22/11/2026 chạy cả 7 ngày (máy treo 24/24).
const targetDayOf = now => { const d = new Date(now); if (now.getHours() >= 12) d.setDate(d.getDate() + 1); return d; };
// Lệch giờ (phút) của múi giờ tz so với UTC tại thời điểm dt
const tzOff = (tz, dt) => { const p = {}; for (const x of new Intl.DateTimeFormat('en-US', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).formatToParts(dt)) p[x.type] = x.value;
  return Math.round((Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour %% 24, +p.minute) - dt.getTime()) / 60000); };
// Khung giờ thị trường quy ra phút trong ngày VN của ngày d: [[bắt đầu, kết thúc, tên], ...] tăng dần
const windowsVN = d => { const noon = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate(), 5, 0)); // 12:00 VN
  const m = s => +s.slice(0, 2) * 60 + +s.slice(3);
  return CFG.MARKET_WINDOWS.map(w => { const sh = 420 - tzOff(w.tz, noon); const a = ((m(w.from) + sh) %% 1440 + 1440) %% 1440; let b = ((m(w.to) + sh) %% 1440 + 1440) %% 1440; if (b < a) b = 1439; return [a, b, w.name]; })
    .sort((x, y) => x[0] - y[0]); };
// Trần bài group/nick theo lộ trình tuần (GROUP_RAMP_START trống = không giới hạn thêm)
const rampCap = d => { const s = pDay(CFG.GROUP_RAMP_START); if (!s) return Infinity;
  const w = Math.max(0, Math.floor((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - s) / (7 * 864e5))); return CFG.GROUP_RAMP[Math.min(w, CFG.GROUP_RAMP.length - 1)]; };
const isNoGroup = st => /hạn chế group|không group|no group/i.test(st || '');
// Số bài cần mỗi ngày theo KPI hiện tại (tab Target + Workload), đã áp trần cứng; nick không "Hoạt động" không tính
const dailyNeed = (acc, kpi, d) => { const q = {}; for (const r of kpi) if (/^SM0\d$/.test(r[0])) q[r[0]] = r; let n = 0;
  for (const a of acc) { if (!/^SM0\d$/.test(a[0]) || !/Hoạt động/i.test(a[5] || '')) continue; const r = q[a[0]];
    n += r ? Math.min(+r[3] || 0, CFG.MAX_WALL_PER_NICK) : 1;
    if (r && !isNoGroup(a[5])) n += Math.min(+r[6] || 0, CFG.MAX_GROUP_PER_NICK, rampCap(d)); }
  return n; };
// Content có ảnh = có link Drive (folder / file). Thiếu link → không đăng được, không tính tồn
const hasImg = x => /drive\.google\.com|\/folders\/[\w-]+|[?&]id=[\w-]+|\/d\/[\w-]+/.test(String(x.media || ''));
// Kiểm tồn kho: content chưa dùng có ảnh / số bài cần mỗi ngày → chế độ Đầy / Vừa / Ít
//  - đã đăng: dòng Lịch SM có H Done/Đang làm hoặc có URL (cột I), hoặc Nhật Ký SM "Đăng bài" Xong có mã Kxxx/CGn/PCn
//  - đang chờ: dòng lịch chưa đăng nhưng còn mới (≥ ngày đích − RECLAIM_AFTER_DAYS) → giữ chỗ, không xếp lại
//  - lỗi ảnh: L1-03 ghi "Lỗi gói 0/0" (folder không có ảnh) → loại khỏi kho
//  - còn lại (lịch cũ bị bỏ qua/không kịp làm) → trả lại kho, xếp bù
const stockOf = ({ ke, pool, lich, nk, acc, kpi, d }) => {
  const all = buildPool(ke || [], pool || []);
  const day0 = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const postedNk = new Set();
  for (const r of nk || []) if (r[3] === 'Đăng bài' && /^(Xong|Một phần)$/.test(r[8] || ''))
    for (const m of ((r[4] || '') + ' ' + (r[5] || '')).matchAll(/\b(K\d{3,}|CG\d+|PC\d+|CT\d+|DG\d+|KA\d+)\b/g)) postedNk.add(m[1]);
  const posted = new Set(), pending = new Set(), noImg = new Set(), seen = new Set();
  for (const r of lich || []) {
    const ids = [...lichText(r).matchAll(/\b(CG|PC|CT|DG|KA)(\d+)\b/g)].map(m => m[1] + m[2]); if (!ids.length) continue;
    const k = (/\bK\d{3,}\b/.exec(r[5] || '') || [])[0]; const dd = pDay(r[0]); const st = String(r[7] || '').trim();
    const done = /^(Done|Đang làm|Đã đăng)$/i.test(st) || !!String(r[8] || '').trim() || (k && postedNk.has(k)) || ids.some(i => postedNk.has(i));
    const old = CFG.RECLAIM_UNPOSTED && dd && (day0 - dd) / 864e5 >= CFG.RECLAIM_AFTER_DAYS;
    for (const id of ids) { seen.add(id);
      if (done) posted.add(id); else if (/Lỗi gói 0\/0/.test(r[9] || '')) noImg.add(id); else if (!old) pending.add(id); }
  }
  const blocked = id => posted.has(id) || pending.has(id) || noImg.has(id);
  let list = all.filter(x => !blocked(x.id) && hasImg(x));
  const reclaimed = list.filter(x => seen.has(x.id)).length;
  const need = dailyNeed(acc || [], kpi || [], d);
  const days = need > 0 ? list.length / need : null;
  const mode = days === null ? 'Vừa' : days > CFG.STOCK_FULL_DAYS ? 'Đầy' : days < CFG.STOCK_LOW_DAYS ? 'Ít' : 'Vừa';
  if (mode === 'Đầy') {   // hấp thụ: đúng mùa trước, content gốc KE trước phái sinh, số nhỏ (cũ) trước
    const s = CFG.SEASON[d.getMonth() + 1]; const re = s ? new RegExp(s, 'i') : null;
    const key = x => [re && re.test(x.caption) ? 0 : 1, /^CG/.test(x.id) ? 0 : 1, +x.id.slice(2)];
    list = list.map((x, i) => ({ x, k: key(x), i })).sort((a, b) => a.k[0] - b.k[0] || a.k[1] - b.k[1] || a.k[2] - b.k[2] || a.i - b.i).map(o => o.x);
  }
  const daysTxt = days === null ? '—' : days.toFixed(1).replace('.', ',');
  const missing = all.filter(x => !posted.has(x.id) && (!hasImg(x) || noImg.has(x.id))).length;
  const tag = `kho ${mode} ${daysTxt} ngày (${list.length} bài có ảnh chưa đăng, cần ${need}/ngày` + (reclaimed ? `, ${reclaimed} bài lịch cũ xếp bù` : '')
    + (missing ? `, ${missing} bài thiếu ảnh` : '') + ')';
  return { list, unused: list.length, need, days, mode, reclaimed, missing, tag };
};
""" % SHEET
KE_SHEET = "1mY_7HeFFokARzxwS9xCeby46cYGC5QpA_ju4jl5f-UA"
KE_RANGE = "\"'3. CONTENT GROUP'!A3:D2000\""
POOL_RANGE = "\"'Pool Content SM'!A2:F2000\""

def node(name, typ, ver, params, pos, **extra):
    n = {"parameters": params, "id": str(uuid.uuid4()), "name": name, "type": typ, "typeVersion": ver, "position": pos}
    n.update(extra)
    return n

def code(name, js, pos, notes=None, each=False):
    p = {"jsCode": js}
    if each: p["mode"] = "runOnceForEachItem"
    return node(name, "n8n-nodes-base.code", 2, p, pos, **({"notes": notes} if notes else {}))

def gget(name, rng_expr, pos, notes="Credential Google Sheets OAuth2 được gắn tự động bởi ops/cai_dat_n8n.py.", sheet=None):
    api = API if sheet is None else "https://sheets.googleapis.com/v4/spreadsheets/" + sheet
    return node(name, "n8n-nodes-base.httpRequest", 4.2, {
        "url": "=" + api + "/values/{{ encodeURIComponent(" + rng_expr + ") }}",
        "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
        "options": {"response": {"response": {"responseFormat": "json"}}}}, pos,
        retryOnFail=True, maxTries=3, waitBetweenTries=3000, notes=notes, alwaysOutputData=True)

def gget_ct(name, pos):
    rngs = "&".join("ranges={{ encodeURIComponent(\"'" + t + "'!A2:C300\") }}" for t in ("CATHIE", "Dung", "Kim Anh"))
    fields = "\"sheets(properties.title,data.rowData.values(formattedValue,hyperlink,chipRuns.chip.richLinkProperties.uri))\""
    return node(name, "n8n-nodes-base.httpRequest", 4.2, {
        "url": "=https://sheets.googleapis.com/v4/spreadsheets/" + KE_SHEET + "?" + rngs + "&fields={{ encodeURIComponent(" + fields + ") }}",
        "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
        "options": {"response": {"response": {"responseFormat": "json"}}}}, pos,
        retryOnFail=True, maxTries=3, waitBetweenTries=3000, alwaysOutputData=True, onError="continueRegularOutput",
        notes="Kho bài tường KE: tab CATHIE (CT), Dung (DG), Kim Anh (KA). Lỗi đọc → bỏ qua, kho chỉ còn CG.")

def gpost(name, path_expr, body_expr, pos, notes="Credential Google Sheets OAuth2 được gắn tự động bởi ops/cai_dat_n8n.py.", **extra):
    return node(name, "n8n-nodes-base.httpRequest", 4.2, {
        "method": "POST", "url": "=" + API + path_expr,
        "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
        "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body_expr + ") }}",
        "options": {}}, pos, retryOnFail=True, maxTries=3, waitBetweenTries=3000, notes=notes, **extra)

def sched(name, cron, pos, notes=None):
    return node(name, "n8n-nodes-base.scheduleTrigger", 1.2,
                {"rule": {"interval": [{"field": "cronExpression", "expression": cron}]}}, pos,
                **({"notes": notes} if notes else {}))

def iff(name, expr, pos):
    return node(name, "n8n-nodes-base.if", 2, {"conditions": {
        "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 1},
        "conditions": [{"id": str(uuid.uuid4()), "leftValue": "=" + expr, "rightValue": True,
                        "operator": {"type": "boolean", "operation": "true", "singleValue": True}}],
        "combinator": "and"}, "options": {}}, pos)

def telegram(name, text_expr, pos):
    return node(name, "n8n-nodes-base.telegram", 1.2, {"chatId": "YOUR_TELEGRAM_GROUP_CHAT_ID", "text": "=" + text_expr,
                "additionalFields": {}}, pos, disabled=True,
                notes="Tuỳ chọn: bật node, CHỌN CREDENTIAL Telegram, điền chat ID NHÓM MKT/Sale (không gửi vào máy chủ tài khoản Claude).")

def link(conns, a, b, out=0):
    conns.setdefault(a, {"main": []})
    while len(conns[a]["main"]) <= out: conns[a]["main"].append([])
    conns[a]["main"][out].append({"node": b, "type": "main", "index": 0})

CLI_FROM = {  # trigger "Chạy tay (CLI)": `n8n execute --id <id>` chạy bù khi lịch tự động bị lỡ (mất mạng, tắt máy)
    "L1-02-sinh-lich.json": "05:20 bù (đến 11:20)", "L1-03-chuan-bi-goi-bai.json": "05:25 bù (đến 11:25)",
    "L1-04-bao-cao-ngay.json": "23:50 hằng ngày", "L1-05-kiem-hop-dong.json": "05:40 và 21:50",
    "L1-06-cau-noi-cap-2.json": "06:30 kéo kết quả cấp 2", "L1-08-tien-do-realtime.json": "Mỗi 10 phút",
    "L1-09-tao-file-tien-do.json": "Chỉ chạy tay"}

def save(fname, name, nodes, conns, notes):
    src = CLI_FROM.get(fname)
    if src and src in conns:
        nodes = nodes + [node("Chạy tay (CLI)", "n8n-nodes-base.executeWorkflowTrigger", 1.1, {"inputSource": "passthrough"}, [-1500, 700],
                              notes="Chạy bù: n8n execute --id <id> (đặt N8N_RUNNERS_BROKER_PORT khác 5679).")]
        conns = dict(conns); conns["Chạy tay (CLI)"] = json.loads(json.dumps(conns[src]))
    wf = {"name": name, "nodes": nodes, "connections": conns, "active": False, "pinData": {},
          "settings": {"executionOrder": "v1", "timezone": CONTRACT["timezone"], "saveDataErrorExecution": "all",
                       "saveDataSuccessExecution": "all"},
          "meta": {"smockNotes": notes}, "tags": []}
    (OUT / fname).write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf8")
    return wf

LV = json.dumps(CONTRACT["tabs"]["Nhật Ký SM"]["loai_viec"], ensure_ascii=False)
TT = json.dumps(CONTRACT["tabs"]["Nhật Ký SM"]["trang_thai"], ensure_ascii=False)
STATUS = json.dumps({k: v.get("statuses", []) for k, v in CONTRACT["tabs"].items()}, ensure_ascii=False)
HEADERS = json.dumps({k: v["headers"] for k, v in CONTRACT["tabs"].items()}, ensure_ascii=False)
HEADER_ROW = json.dumps({k: v.get("header_row", 1) for k, v in CONTRACT["tabs"].items()}, ensure_ascii=False)
FORBID = json.dumps(CONTRACT["forbidden_fields"])

# ---------------------------------------------------------------- L1-01 webhook ghi log + cập nhật trạng thái
validate_js = CONFIG_JS + r"""
const LOAI = %s, TT = %s, STATUS = %s, FORBID = %s;
const req = $input.first().json;
const body = req.body || {};
const errors = [];
const tok = (req.headers || {})['x-smock-token'];
if (tok !== CFG.TOKEN) errors.push('sai token');
for (const k of Object.keys(body)) if (FORBID.includes(k.toLowerCase())) errors.push('không được gửi trường ' + k);
const type = body.type || 'log';
const today = isoOf(vnNow());
let out = { type, errors };
if (type === 'log') {
  if (!/^SM0[1-8]$/.test(body.ma_tk || '')) errors.push('ma_tk phải là SM01..SM08');
  if (!LOAI.includes(body.loai_viec)) errors.push('loai_viec không hợp lệ: ' + body.loai_viec);
  if (!TT.includes(body.trang_thai)) errors.push('trang_thai không hợp lệ: ' + body.trang_thai);
  const sl = Number(body.so_luong ?? 0); if (!Number.isFinite(sl) || sl < 0) errors.push('so_luong phải là số ≥ 0');
  if (body.lich_row != null && !(Number.isInteger(body.lich_row) && body.lich_row >= 2)) errors.push('lich_row phải là số dòng ≥ 2');
  if (body.url && !/^https:\/\/(www\.|web\.|m\.)?facebook\.com\//.test(body.url)) errors.push('url phải là link facebook.com');
  // Mã log chống ghi trùng: bot gửi lại cùng việc thì không ghi thêm dòng
  const raw = [today, body.ma_tk, body.lich_row ?? '', body.loai_viec, body.noi_dung ?? ''].join('|');
  let h = 0; for (let i = 0; i < raw.length; i++) { h = ((h << 5) - h + raw.charCodeAt(i)) | 0; }
  out.ma_log = body.ma_log || ('L' + today.replace(/-/g, '') + '-' + Math.abs(h).toString(36));
  out.row = [today, body.ma_tk, '', body.loai_viec, body.noi || '', String(body.noi_dung || '').slice(0, 500), body.che_do || '',
             body.ket_qua || body.trang_thai, body.trang_thai, sl, out.ma_log];
  out.lich_row = body.lich_row ?? null;
  out.lich_values = body.trang_thai === 'Không làm được' ? ['Lỗi', body.url || ''] : body.trang_thai === 'Bỏ qua' ? ['Bỏ qua', ''] : ['Done', body.url || ''];   // Bỏ qua ≠ Done: bài bỏ qua được trả lại kho
  out.batch = out.lich_row ? [{ range: `'Lịch SM'!H${out.lich_row}:I${out.lich_row}`, values: [out.lich_values] }] : [];
  // Join group: cấp 3 gửi kèm STT group đã join / đang chờ duyệt → điền cột của nick trong tab Join Group SM (dòng = STT + 1)
  const jcol = CFG.JG_COL[body.ma_tk];
  for (const [key, val] of [['join_da', 'đã join'], ['join_cho', 'đang chờ duyệt']]) {
    const arr = body[key] == null ? [] : body[key];
    if (!Array.isArray(arr) || !arr.every(x => Number.isInteger(x) && x >= 1 && x <= 999)) { errors.push(key + ' phải là danh sách STT group'); continue; }
    if (arr.length && body.loai_viec !== 'Join group') errors.push(key + ' chỉ dùng với loai_viec Join group');
    for (const g of arr) if (jcol !== undefined) out.batch.push({ range: `'Join Group SM'!${String.fromCharCode(65 + jcol)}${g + 1}`, values: [[val]] });
  }
} else if (type === 'status') {
  const tab = body.tab, st = body.status;
  if (!STATUS[tab] || !STATUS[tab].length) errors.push('tab không có cột trạng thái: ' + tab);
  else if (!STATUS[tab].includes(st)) errors.push('trạng thái không hợp lệ cho ' + tab + ': ' + st);
  if (!(Number.isInteger(body.row) && body.row >= 2)) errors.push('row phải là số dòng ≥ 2');
  out.tab = tab; out.row = body.row; out.status = st; out.note = String(body.note || '').slice(0, 300);
} else errors.push('type phải là log hoặc status');
out.ok = errors.length === 0;
return [{ json: out }];
""" % (LV, TT, STATUS, FORBID)

check_dup_js = r"""const v = $('Kiểm tra dữ liệu').first().json;
const col = ($input.first().json.values || []).map(r => r[0]);
return [{ json: { ...v, duplicate: col.includes(v.ma_log) } }];"""

status_body_js = CONFIG_JS + r"""
const HEADERS = %s;
const v = $('Kiểm tra dữ liệu').first().json;
const h = HEADERS[v.tab];
const col = h.indexOf('Trạng thái');
const letter = i => String.fromCharCode(65 + i);
const data = [{ range: `'${v.tab}'!${letter(col)}${v.row}`, values: [[v.status]] }];
const noteCol = h.indexOf('Ghi chú');
if (v.note && noteCol >= 0) data.push({ range: `'${v.tab}'!${letter(noteCol)}${v.row}`, values: [[v.note]] });
return [{ json: { body: { valueInputOption: 'USER_ENTERED', data } } }];""" % HEADERS

nodes, c = [], {}
nodes += [
  node("Webhook smock-log", "n8n-nodes-base.webhook", 2, {"httpMethod": "POST", "path": "smock-log", "responseMode": "responseNode", "options": {}},
       [-900, 300], webhookId=str(uuid.uuid4()), notes="Chỉ gọi từ máy này: http://localhost:5678/webhook/smock-log. Không mở ra internet."),
  code("Kiểm tra dữ liệu", validate_js, [-680, 300], notes="Kiểm theo ops/contract.json. Sai thì trả 400 kèm lý do để bot sửa và gửi lại."),
  iff("Hợp lệ?", "{{ $json.ok }}", [-460, 300]),
  node("Trả lỗi 400", "n8n-nodes-base.respondToWebhook", 1.1, {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok: false, errors: $json.errors }) }}", "options": {"responseCode": 400}}, [-240, 480]),
  iff("Là log?", "{{ $json.type === 'log' }}", [-240, 220]),
  gget("Đọc cột Mã log", "\"'Nhật Ký SM'!K:K\"", [-20, 120]),
  code("Đã ghi chưa?", check_dup_js, [200, 120]),
  iff("Mới?", "{{ !$json.duplicate }}", [420, 120]),
  gpost("Ghi Nhật Ký SM", "/values/{{ encodeURIComponent(\"'Nhật Ký SM'!A:K\") }}:append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS",
        "{ values: [$('Đã ghi chưa?').first().json.row] }", [640, 40]),
  iff("Có dòng lịch?", "{{ ($('Đã ghi chưa?').first().json.batch || []).length > 0 }}", [860, 40]),
  gpost("Ghi Done vào Lịch SM", ":batchUpdate" if False else "/values:batchUpdate",
        "{ valueInputOption: 'USER_ENTERED', data: $('Đã ghi chưa?').first().json.batch }",
        [1080, -40]),
  node("Trả OK", "n8n-nodes-base.respondToWebhook", 1.1, {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok: true, ma_log: $('Đã ghi chưa?').first().json.ma_log, duplicate: $('Đã ghi chưa?').first().json.duplicate }) }}", "options": {"responseCode": 200}}, [1300, 120]),
  code("Tạo lệnh cập nhật trạng thái", status_body_js, [-20, 360]),
  gpost("Ghi trạng thái", "/values:batchUpdate", "$json.body", [200, 360]),
  node("Trả OK trạng thái", "n8n-nodes-base.respondToWebhook", 1.1, {"respondWith": "json", "responseBody": "={{ JSON.stringify({ ok: true }) }}", "options": {"responseCode": 200}}, [420, 360]),
]
for a, b, o in [("Webhook smock-log", "Kiểm tra dữ liệu", 0), ("Kiểm tra dữ liệu", "Hợp lệ?", 0), ("Hợp lệ?", "Là log?", 0), ("Hợp lệ?", "Trả lỗi 400", 1),
                ("Là log?", "Đọc cột Mã log", 0), ("Là log?", "Tạo lệnh cập nhật trạng thái", 1), ("Đọc cột Mã log", "Đã ghi chưa?", 0),
                ("Đã ghi chưa?", "Mới?", 0), ("Mới?", "Ghi Nhật Ký SM", 0), ("Mới?", "Trả OK", 1), ("Ghi Nhật Ký SM", "Có dòng lịch?", 0),
                ("Có dòng lịch?", "Ghi Done vào Lịch SM", 0), ("Có dòng lịch?", "Trả OK", 1), ("Ghi Done vào Lịch SM", "Trả OK", 0),
                ("Tạo lệnh cập nhật trạng thái", "Ghi trạng thái", 0), ("Ghi trạng thái", "Trả OK trạng thái", 0)]:
    link(c, a, b, o)
save("L1-01-webhook-ghi-log.json", "L1-01 Webhook ghi log + trạng thái", nodes, c,
     "Cấp 3 gọi 1 lệnh sau mỗi việc thay vì gõ vào sheet. Chống ghi trùng bằng cột K 'Mã log'.")

# ---------------------------------------------------------------- L1-02 sinh lịch ngày làm việc kế tiếp
gen_js = CONFIG_JS + r"""
// Đầu vào: 6 lần đọc sheet ở các node trước. Sinh lịch NGÀY LÀM VIỆC KẾ TIẾP, giờ hành chính, gom việc theo cụm từng nick.
const V = n => { try { return (($(n).first().json) || {}).values || []; } catch (e) { return []; } };
const acc = V('Đọc Tài khoản'), kpi = V('Đọc Target + Workload'), jg = V('Đọc Join Group SM'),
      af = V('Đọc Add Friend'), lich = V('Đọc Lịch SM'), gs = V('Đọc Group Score'),
      pool = buildPool(V('Đọc content KE'), V('Đọc Pool Content SM')), nk = V('Đọc Nhật Ký SM');
// Chạy buổi sáng (lượt bù 08:20, máy tắt qua đêm) → sinh lịch HÔM NAY nếu chưa có; chạy chiều/tối → ngày làm việc kế tiếp (bỏ Chủ nhật)
const now = vnNow();
const d = targetDayOf(now);
const day = isoOf(d);
const dayVN = day;   // tab Lịch SM đang ghi ngày dạng yyyy-mm-dd
// Đã có lịch cho ngày đó thì dừng (chạy lại không sinh trùng)
if (lich.some(r => sameDay(r[0], d))) return [{ json: { skip: true, reason: 'Đã có lịch ngày ' + day } }];
// Nick hoạt động + tên
// Cột F tab Tài khoản: "Hoạt động" = chạy; thêm chữ "hạn chế group" (vd "Hoạt động - hạn chế group") = chỉ đăng tường + tương tác
const nicks = acc.filter(r => /^SM0\d$/.test(r[0]) && /Hoạt động/i.test(r[5] || '')).map(r => ({ id: r[0], name: r[1], noGroup: /hạn chế group|không group|no group/i.test(r[5] || '') }));
const quota = {}; for (const r of kpi) if (/^SM0\d$/.test(r[0])) quota[r[0]] = { wall: +r[3] || 0, join: +r[4] || 0, fr: +r[5] || 0, grp: +r[6] || 0 };
// Random có hạt giống theo ngày → chạy lại ra cùng kết quả
let seed = [...day].reduce((s, ch) => s * 31 + ch.charCodeAt(0), 7) >>> 0;
const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
const ri = (a, b) => a + Math.floor(rnd() * (b - a + 1));
const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const pattern = n => Array.from({ length: n }, () => ri(1, 5)).join('/');
// Group tier A/B theo Group Score (nếu chưa chấm thì KHÔNG xếp bài group)
const gsCol = { stt: 0, tier: 14, st: 16 };
const okGroup = new Set(gs.filter(r => ['A', 'B'].includes((r[gsCol.tier] || '').trim()) && ['Đã chấm', 'Đã duyệt'].includes(r[gsCol.st])).map(r => +r[gsCol.stt]));
// Group Score chưa chấm group nào → dùng cột Tier của Join Group SM (A/B)
if (!okGroup.size) for (const r of jg) if (/^(A|B)$/.test(String(r[CFG.JG_TIER_COL] || '').trim())) okGroup.add(+r[0]);
const jgCol = CFG.JG_COL;
// Lịch sử đăng group N ngày gần nhất (chống đăng lại cùng group) — đọc từ tab Lịch SM (A ngày, C nick, F lệnh)
const parseDay = s => { s = String(s || ''); let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); if (m) return new Date(+m[1], +m[2] - 1, +m[3]);
  m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(s); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
const dayDate = new Date(d.getFullYear(), d.getMonth(), d.getDate());
const recent = {}; // nick -> Set(group)
for (const r of lich) { const dd = parseDay(r[0]); const g = /đăng group .*→ group (\d+)/.exec(r[5] || '');
  if (!dd || !g || !r[2]) continue; const age = (dayDate - dd) / 864e5;
  if (age > 0 && age <= CFG.GROUP_REPOST_DAYS) (recent[r[2]] = recent[r[2]] || new Set()).add(+g[1]); }
// Đèn sức khoẻ nick, tính thẳng từ Nhật Ký SM 2 ngày gần nhất (không cần tab báo cáo riêng):
// Đỏ = có cảnh báo FB → không đăng group; Vàng = ≥ 2 việc "Không làm được" → tối đa 2 bài group
const light = {}; const nkRecent = nk.filter(r => { const dd = parseDay(r[0]); return dd && (now - dd) / 864e5 <= 2; });
for (const r of nkRecent) { const n = r[1]; if (!/^SM0\d$/.test(n || '')) continue;
  if (/checkpoint|identity|xác minh|can.?t use|bị gỡ|hạn chế/i.test((r[5] || '') + ' ' + (r[7] || ''))) light[n] = 'Đỏ';
  else if (r[8] === 'Không làm được' && light[n] !== 'Đỏ') light[n] = (light[n] === 'Vàng1' || light[n] === 'Vàng') ? 'Vàng' : 'Vàng1'; }
for (const k of Object.keys(light)) if (light[k] === 'Vàng1') delete light[k];
const teamGroupsToday = new Set();
// Kiểm tồn kho trước khi xếp bài: content có ảnh chưa đăng (KE + Pool Content SM đã duyệt; lịch cũ không đăng được → xếp bù)
// Đầy → thứ tự hấp thụ (đúng mùa, gốc KE, cũ trước); Vừa/Ít → thứ tự sheet như cũ. Chế độ KHÔNG nới trần nào bên dưới.
const stock = stockOf({ ke: V('Đọc content KE'), pool: V('Đọc Pool Content SM'), lich, nk, acc, kpi, d });
const cqRows = stock.list;
let maxK = maxKOf(lich, CFG.K_START);
const used = new Set();
const takeContent = (nick, kind) => {
  const x = cqRows.find(x => !used.has(x.id) && (kind === 'group' ? x.kind !== 'wall' : true));
  if (!x) return null; used.add(x.id); const code = 'K' + (++maxK);
  return { code, content: x.id };
};
// Người kết bạn kế tiếp (cột C = 'Chưa Add')
let frIdx = 0; const frList = af.map((r, i) => ({ r, row: i + 2 })).filter(x => /Chưa Add/i.test(x.r[2] || '') && /facebook\.com\/|fb\.com\//i.test(x.r[1] || ''));   // bỏ dòng chưa có link
const frReserve = [];
// Dựng việc theo nick
const tasks = [], per = [], teamJoinToday = new Set();
for (const n of nicks) {
  const q = quota[n.id] || { wall: 1, join: 1, fr: 1, grp: 0 };
  const list = []; const P = { n, list, canPost: [], grp: 0, wall: 0 };
  list.push(['story tim', `story tim ${ri(1, 3)}/${ri(1, 4)}`]);
  list.push(['lướt newfeed', `lướt newfeed ${ri(2, 4)}`]);
  list.push(['chấp nhận All', 'chấp nhận All']);
  list.push(['tương tác', `tương tác ${pattern(ri(3, 5))}`]);
  const col = jgCol[n.id];
  if (col !== undefined) {
    const joined = jg.filter(r => /đã join/i.test(r[col] || '')).map(r => +r[0]);
    if (joined.length) list.push(['tương tác group', `group ${joined[ri(0, joined.length - 1)]} tương tác ${pattern(ri(2, 3))}`]);
    // Group chưa join: mỗi nick bắt đầu ở vị trí khác nhau trong danh sách → các nick không cùng xin vào 1 group trong cùng ngày
    const share = CFG.POST_MODE === 'share';
    // Chế độ chia sẻ: group dùng được = mọi group nick "đã join" trừ group bị đánh "Loại" ở cột Tier (không bó A/B vì cần 10 group/bài)
    const notBad = r => !/^Loại/i.test(String(r[CFG.JG_TIER_COL] || '').trim());
    P.shareGroups = shuffle(jg.filter(r => /đã join/i.test(r[col] || '') && notBad(r)).map(r => +r[0]));
    const cand = jg.filter(r => (/chưa join/i.test(r[col] || '') || !String(r[col] || '').trim()) && (share ? notBad(r) : (okGroup.size === 0 || okGroup.has(+r[0])))).map(r => +r[0]);
    const jq = share && P.shareGroups.length < CFG.SHARE_MIN_JOIN ? Math.max(q.join, 3) : q.join;
    const off = cand.length ? (nicks.indexOf(n) * Math.max(1, jq)) % cand.length : 0;
    const toJoin = cand.slice(off).concat(cand.slice(0, off)).filter(g => !teamJoinToday.has(g)).slice(0, Math.max(0, jq));
    toJoin.forEach(g => teamJoinToday.add(g));
    if (toJoin.length) list.push(['join group', `join group ${toJoin.join(', ')}`]);
    const rec = recent[n.id] || new Set();
    P.canPost = shuffle(jg.filter(r => /đã join/i.test(r[col] || '') && okGroup.has(+r[0])).map(r => +r[0]).filter(g => !rec.has(g)));
    let grp = Math.min(q.grp, CFG.MAX_GROUP_PER_NICK, rampCap(d)); if (light[n.id] === 'Đỏ' || n.noGroup) grp = 0; else if (light[n.id] === 'Vàng') grp = Math.min(grp, 2);
    P.grp = grp;
  }
  P.wall = Math.min(q.wall, CFG.MAX_WALL_PER_NICK);
  const nf = Math.min(q.fr, frList.length - frIdx);
  if (nf > 0) { const ids = frList.slice(frIdx, frIdx + nf); frIdx += nf; ids.forEach(x => frReserve.push({ row: x.row, nick: n.id }));
    list.push(['kết bạn', `kết bạn ${ids.map(x => x.r[0]).join(', ')}`]); }
  per.push(P);
}
// Chia content cho bài đăng theo VÒNG giữa các nick (kho ít thì nick nào cũng có bài, không dồn hết cho SM01):
// mỗi nick xếp hàng slot tường/group xen kẽ (tường trước), mỗi vòng mỗi nick lấy 1 slot
const SHARE = CFG.POST_MODE === 'share';
if (SHARE) {
  // Content remake: lấy lại content gốc có ảnh (CG, CT, DG, KA…), ưu tiên bài lâu chưa dùng nhất; được dùng lại vì cấp 3 làm lại
  // ảnh bằng KE Studio + viết lại caption. Bỏ bài folder không có ảnh (lịch cũ ghi "Lỗi gói 0/0").
  const ID_RE = /\b((?:CG|PC|CT|DG|KA)\d+)\b/g, lastUse = {}, bad = new Set();
  for (const r of lich) { const dd = parseDay(r[0]); for (const m of lichText(r).matchAll(ID_RE)) { if (/Lỗi gói 0\/0/.test(r[9] || '')) bad.add(m[1]);
    if (dd && (!lastUse[m[1]] || lastUse[m[1]] < dd)) lastUse[m[1]] = dd; } }
  const src = buildPool(V('Đọc content KE'), V('Đọc Pool Content SM')).filter(x => hasImg(x) && !bad.has(x.id) && !/^PC/.test(x.id))
    .map((x, i) => ({ x, i })).sort((a, b) => (+(lastUse[a.x.id] || 0)) - (+(lastUse[b.x.id] || 0)) || a.i - b.i).map(o => o.x);
  let si = 0;
  for (let s = 0; s < CFG.SHARE_SLOTS.length; s++) for (const P of shuffle([...per])) {
    if (!src.length) break; const x = src[si++ % src.length]; const code = 'K' + (++maxK);
    const can = !(P.n.noGroup || light[P.n.id] === 'Đỏ'); const G = P.shareGroups || [];
    const pick = G.length ? [...new Set(G.slice((s * CFG.SHARE_GROUPS) % G.length).concat(G))].slice(0, CFG.SHARE_GROUPS) : [];
    const more = CFG.SHARE_GROUPS - pick.length;
    const txt = !CFG.SHARE_BY_CLAUDE ? `đăng tường ${code} (remake ${x.id}) · KHÔNG chia sẻ group: đăng xong báo người dùng để họ tự chia sẻ` : can ? `đăng tường + chia sẻ ${CFG.SHARE_GROUPS} group ${code} (remake ${x.id})` + (pick.length ? ` → group ${pick.join(', ')}` : '')
        + (more > 0 ? ` + ${more} group smock/quần áo trẻ em khác trong danh sách chia sẻ` : '')
      : `đăng tường ${code} (remake ${x.id}) · không chia sẻ group (nick hạn chế group)`;
    P.list.push([can && CFG.SHARE_BY_CLAUDE ? 'đăng tường + chia sẻ' : 'đăng tường', txt, 'post', s]);
  }
}
for (const P of per) { const s = []; let w = P.wall, g = P.grp; while (!SHARE && (w > 0 || g > 0)) { if (w > 0) { s.push('wall'); w--; } if (g > 0) { s.push('group'); g--; } if (g > 0) { s.push('group'); g--; } } P.slots = s; }
const maxSlots = Math.max(0, ...per.map(P => P.slots.length));
for (let i = 0; i < maxSlots; i++) for (const P of shuffle([...per])) {
  const kind = P.slots[i]; if (!kind) continue;
  if (kind === 'group') {
    const gid = P.canPost.find(g => !teamGroupsToday.has(g)); if (gid === undefined) continue;
    const c = takeContent(P.n.id, 'group'); if (!c) continue;
    teamGroupsToday.add(gid); P.list.push(['đăng group', `đăng group ${c.code} (${c.content}) → group ${gid}`, 'group']);
  } else { const c = takeContent(P.n.id, 'wall'); if (!c) continue; P.list.push(['đăng tường', `đăng tường ${c.code} (${c.content})`]); }
}
for (const P of per) {
  const n = P.n, list = P.list;
  const lane = nicks.indexOf(n) % CFG.LANES;
  if (SHARE) {   // mỗi khung 1 cụm: bài tường + chia sẻ đứng đầu cụm, việc nuôi nick rải đều 3 cụm
    const k = CFG.SHARE_SLOTS.length, others = shuffle(list.filter(x => x[2] !== 'post'));
    const blocks = Array.from({ length: k }, (_, i) => list.filter(x => x[2] === 'post' && x[3] === i));
    others.forEach((x, i) => blocks[i % k].push(x)); blocks.forEach((b, i) => { if (b.length) tasks.push({ nick: n, lane, idx: i, items: b }); });
    continue;
  }
  // Chia cụm: mỗi bài group 1 cụm riêng (tối thiểu 2 cụm/nick), việc khác rải đều vào các cụm
  const groups = list.filter(x => x[2] === 'group'); const others = shuffle(list.filter(x => x[2] !== 'group'));
  const k = Math.max(2, groups.length); const blocks = Array.from({ length: k }, (_, i) => (groups[i] ? [groups[i]] : []));
  others.forEach((x, i) => blocks[i % k].push(x)); blocks.forEach((b, i) => { shuffle(b); tasks.push({ nick: n, lane, idx: i, items: b }); });
}
// Xếp giờ: mỗi luồng 1 dòng thời gian riêng (chạy song song); việc trong cụm cách TASK_GAP, giữa cụm BLOCK_GAP;
// bài group: cùng nick cách ≥ NICK_GROUP_GAP_MIN, cả đội cách ≥ TEAM_GROUP_GAP_MIN (tính chung mọi luồng)
const toMin = s => +s.slice(0, 2) * 60 + +s.slice(3); const hhmm = m => String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');
// Chỉ xếp việc trong các khung giờ thị trường (giờ VN của ngày d); ra ngoài khung → nhảy sang đầu khung kế tiếp
// Chế độ chia sẻ: 3 khung giờ VN cố định (CFG.SHARE_SLOTS)
const WIN = SHARE ? CFG.SHARE_SLOTS.map(([nm, a, b]) => [toMin(a), toMin(b), nm]) : windowsVN(d);
const snap = t => { for (const w of WIN) { if (t < w[0]) return w[0]; if (t <= w[1]) return t; } return Infinity; };
const rows = []; const overflow = []; const groupTimes = []; const lastNickGroup = {};
const fixGroup = (t, nick) => { t = Math.max(t, (lastNickGroup[nick] ?? -999) + CFG.NICK_GROUP_GAP_MIN);
  for (let k = 0; k < 500; k++) { t = snap(t); if (t === Infinity) return t; const c = groupTimes.find(g => Math.abs(t - g) < CFG.TEAM_GROUP_GAP_MIN); if (c === undefined) break; t = c + CFG.TEAM_GROUP_GAP_MIN; } return t; };
// Rải cụm việc của mỗi nick qua các khung: cụm 1 → US tối (sáng VN), cụm 2 → US sáng (tối VN, giờ vàng), cụm 3 → UK/EU sáng, rồi lặp lại.
// Khung nào đầy thì cụm còn lại dời sang khung sau; hết khung cuối → báo "không vừa giờ".
const PAT = WIN.length === 3 && !SHARE ? [0, 2, 1] : WIN.map((_, i) => i);
for (let lane = 0; lane < CFG.LANES; lane++) {
  // Xếp vòng: cụm 1 của mọi nick trong luồng, rồi cụm 2... → 2 cụm liền nhau của cùng nick cách xa nhau
  const mine = tasks.filter(x => x.lane === lane); const ln = shuffle([...new Set(mine.map(x => x.nick.id))]);
  const maxIdx = Math.max(-1, ...mine.map(x => x.idx)); const order = [];
  for (let i = 0; i <= maxIdx; i++) for (const id of ln) { const b = mine.find(x => x.nick.id === id && x.idx === i); if (b) order.push(b); }
  let carry = [];
  for (let w = 0; w < WIN.length; w++) {
    const q = carry.concat(order.filter(b => PAT[b.idx % PAT.length] === w)); carry = [];
    let t = WIN[w][0] + ri(0, 10);
    for (let bi = 0; bi < q.length; bi++) {
      const b = q[bi];
      if (t > WIN[w][1] - 10) { if (SHARE) { for (const x of q.slice(bi)) for (const it of x.items) overflow.push(`${x.nick.id}: ${it[1]}`); break; } carry = q.slice(bi); break; }
      for (const it of b.items) {
        if (it[2] === 'group') t = fixGroup(t, b.nick.id);
        if (t === Infinity || t > WIN[w][1] + 20) { overflow.push(`${b.nick.id}: ${it[1]}`); continue; }
        if (it[2] === 'group') { groupTimes.push(t); lastNickGroup[b.nick.id] = t; }
        rows.push([dayVN, hhmm(t), b.nick.id, b.nick.name, it[0], it[1], 'Có', 'Chờ', '', `sinh bởi n8n L1-02 · luồng ${lane + 1} · ${WIN[w][2]}`]);
        t += ri(CFG.TASK_GAP[0], CFG.TASK_GAP[1]) + (it[2] === 'post' ? 10 : 0);   // đăng + 2 phase chia sẻ mất ~10 phút
      }
      t += ri(CFG.BLOCK_GAP[0], CFG.BLOCK_GAP[1]);
    }
  }
  for (const b of carry) for (const it of b.items) overflow.push(`${b.nick.id}: ${it[1]}`);
}
rows.sort((a, b) => a[1].localeCompare(b[1]));
// Ghi chế độ kho + số ngày tồn vào cột J dòng đầu ngày (tab có sẵn, cấp 3 vẫn đọc "luồng n" như cũ)
if (rows.length) rows[0][9] += ' · ' + stock.tag;
const data = frReserve.map(x => ({ range: `'Add Friend'!C${x.row}`, values: [[`Đã xếp ${x.nick} ${dayVN}`]] }));
const nPost = rows.filter(r => /^đăng/.test(r[4])).length;
const left = stock.unused - nPost;
return [{ json: { skip: false, day, rows, data, overflow, stock: { mode: stock.mode, days: stock.days, unused: stock.unused, need: stock.need, reclaimed: stock.reclaimed, missing: stock.missing },
  summary: `${rows.length} việc cho ${nicks.length} nick ngày ${dayVN}` + (overflow.length ? `; ${overflow.length} việc không vừa giờ` : '') + (okGroup.size ? '' : '; chưa có group A/B nên không xếp bài group')
    + `; ${stock.tag}` + (stock.mode === 'Ít' || left < stock.need ? `; kho sắp hết (sau hôm nay còn ${Math.max(0, left)}) → đẩy phái sinh cấp 2, duyệt Pool Content SM` : '') } }];
"""
nodes, c = [], {}
reads = [("Đọc Tài khoản", "\"'Tài khoản'!A2:I20\""), ("Đọc Target + Workload", "\"'Target + Workload'!A4:K11\""),
         ("Đọc Join Group SM", "\"'Join Group SM'!A2:M300\""), ("Đọc Add Friend", "\"'Add Friend'!A2:D2000\""),
         ("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\""), ("Đọc Group Score", "\"'Group Score'!A2:R500\""),
         ("Đọc Pool Content SM", POOL_RANGE), ("Đọc content KE", KE_RANGE, KE_SHEET), ("Đọc Nhật Ký SM", "\"'Nhật Ký SM'!A2:J8000\"")]
nodes.append(sched("21:30 hằng ngày", "30 21 * * *", [-1200, 300], notes="Sinh lịch cho ngày kế tiếp (chạy cả 7 ngày, khung giờ theo thị trường US/UK)."))
nodes.append(sched("05:20 bù (đến 11:20)", "20 5-11 * * *", [-1200, 480], notes="21:30 bị lỡ → sáng sinh lịch HÔM NAY trước khung US tối (đã có thì bỏ qua)."))
link(c, "05:20 bù (đến 11:20)", reads[0][0])
prev = "21:30 hằng ngày"
for i, rd in enumerate(reads):
    nodes.append(gget(rd[0], rd[1], [-980 + i * 160, 300], sheet=rd[2] if len(rd) > 2 else None)); link(c, prev, rd[0]); prev = rd[0]
nodes.append(gget_ct("Đọc content tường KE", [300, 480])); link(c, prev, "Đọc content tường KE"); prev = "Đọc content tường KE"
nodes += [code("Sinh lịch", gen_js, [420, 300], notes="Luật: khung giờ thị trường US tối / UK sáng / US sáng (quy giờ VN theo ngày, tự đổi giờ mùa hè), 2 luồng song song, kho ít thì chia bài theo vòng giữa các nick, bài group chỉ vào group A/B đã join; cùng nick cách ≥60 phút, cả đội cách ≥6 phút; không đăng lại 1 group trong 3 ngày; đèn Đỏ → 0 bài group, Vàng → ≤2; mỗi content 1 lần. Kiểm tồn kho trước khi xếp: Đầy (>7 ngày) hấp thụ/xếp bù, Vừa bình thường, Ít (<2 ngày) báo + đẩy phái sinh; trần cứng ≤5 group, ≤3 tường/nick/ngày."),
          iff("Có việc mới?", "{{ !$json.skip && $json.rows.length > 0 }}", [640, 300]),
          gpost("Ghi Lịch SM", "/values/{{ encodeURIComponent(\"'Lịch SM'!A:J\") }}:append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS", "{ values: $json.rows }", [860, 220]),
          iff("Có người kết bạn?", "{{ $('Sinh lịch').first().json.data.length > 0 }}", [1080, 220]),
          gpost("Giữ chỗ kết bạn", "/values:batchUpdate", "{ valueInputOption: 'USER_ENTERED', data: $('Sinh lịch').first().json.data }", [1300, 160]),
          telegram("Báo nhóm", "{{ '🗓 ' + $('Sinh lịch').first().json.summary }}", [1520, 220])]
link(c, prev, "Sinh lịch"); link(c, "Sinh lịch", "Có việc mới?"); link(c, "Có việc mới?", "Ghi Lịch SM")
link(c, "Ghi Lịch SM", "Có người kết bạn?"); link(c, "Có người kết bạn?", "Giữ chỗ kết bạn", 0); link(c, "Có người kết bạn?", "Báo nhóm", 1)
link(c, "Giữ chỗ kết bạn", "Báo nhóm")
save("L1-02-sinh-lich.json", "L1-02 Sinh Lịch SM ngày làm việc kế tiếp", nodes, c,
     "Thay việc 'lên lịch hôm nay' của Claude. Chạy lại không sinh trùng (kiểm ngày đã có lịch). Random có hạt giống theo ngày.")

# ---------------------------------------------------------------- L1-03 chuẩn bị gói bài
pick_js = CONFIG_JS + r"""
// Bài cần gói = dòng Lịch SM từ hôm nay trở đi, lệnh "đăng … Kxxx (CGn|PCn)", cột J chưa ghi "Gói sẵn"
const V = n => { try { return (($(n).first().json) || {}).values || []; } catch (e) { return []; } };
const lich = V('Đọc Lịch SM'); const pool = buildPool(V('Đọc content KE'), V('Đọc Pool Content SM'));
const byId = Object.fromEntries(pool.map(x => [x.id, x]));
const today = vnNow(); today.setHours(0, 0, 0, 0);
const parseDay = s => { s = String(s || ''); let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); if (m) return new Date(+m[1], +m[2] - 1, +m[3]);
  m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(s); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
const out = [];
lich.forEach((r, i) => {
  const dd = parseDay(r[0]); if (!dd || dd < today || r[7] === 'Done') return;
  const m = /\b(K\d{3,})\b.*?\b((?:CG|PC|CT|DG|KA)\d+)\b/.exec(r[5] || ''); if (!m || /Gói sẵn/.test(r[9] || '')) return;
  const code = m[1], src = byId[m[2]];
  if (!src) { out.push({ json: { row: i + 2, code, note: r[9] || '', missing: m[2] } }); return; }
  const link = src.media || ''; const f = /folders\/([\w-]+)/.exec(link) || /[?&]id=([\w-]+)/.exec(link) || /\/d\/([\w-]+)/.exec(link);
  // Caption = nguyên văn caption gốc KE. KHÔNG ghi mã bài Kxxx (mã chỉ dùng nội bộ: Lịch SM, Radar).
  // Chỉ đổi số điện thoại/WhatsApp trong caption sang CFG.WHATSAPP; bỏ câu chứa {{MA_BAI}} nếu còn sót.
  let cap = String(src.caption)
    .replace(/[^\n]*\{\{MA_BAI\}\}[^\n]*\n?/g, '')
    .replace(/wa\.me\/\+?\d{8,15}/g, '@@WA@@')
    .replace(/(?:\+\s?84|\b84|\b0)(?:[ .\-]?\d){8,10}\b/g, CFG.WHATSAPP)
    .replace(/@@WA@@/g, 'wa.me/' + CFG.WHATSAPP.replace(/\D/g, '')).trim();
  const isFile = /\/file\/d\/|[?&]id=/.test(link) && !/folders\//.test(link);
  out.push({ json: { row: i + 2, code, src: m[2], note: r[9] || '', caption: cap, folderId: f ? f[1] : null, fileId: isFile && f ? f[1] : null, remake: /remake/i.test(r[5] || ''), dir: `${CFG.PACK_DIR}/${code}` } });
});
return out.length ? out : [{ json: { empty: true } }];"""
caption_js = r"""const items = [];
for (const it of $('Có bài?').all()) {
  if (it.json.empty) continue;
  items.push({ json: it.json, binary: { data: { data: Buffer.from(it.json.caption, 'utf8').toString('base64'), mimeType: 'text/plain', fileName: 'caption.txt' } } });
}
return items;"""
explode_js = r"""// Mỗi bài → danh sách file trong folder (từ Drive API) → mỗi ảnh một item để tải bản JPG 2048px
// Node Drive trả 1 item cho mỗi bài theo đúng thứ tự đầu vào → ghép với bài cùng vị trí ở nhánh "Có bài?"
const out = []; const metas = $('Có bài?').all();
$input.all().forEach((it, k) => {
  const meta = metas[k] ? metas[k].json : {};
  const files = (it.json.files || (it.json.id ? [it.json] : [])).filter(f => /^image\//.test(f.mimeType || '')).sort((a, b) => String(a.name).localeCompare(String(b.name)));
  // Tải bản JPG 2048px (thumbnailLink) cho MỌI ảnh: nhẹ hơn bản gốc nhiều lần (05/12: tải 86 ảnh gốc ~4,5 phút thì đứt kết nối). Không có thumbnailLink mới lấy bản gốc.
  files.forEach((f, i) => {
    const url = f.thumbnailLink ? f.thumbnailLink.replace(/=s\d+$/, '=s2048')
      : `https://www.googleapis.com/drive/v3/files/${f.id}?alt=media&supportsAllDrives=true`;
    out.push({ json: { ...meta, fileId: f.id, url, idx: i + 1, total: files.length } }); });
});
return out;"""
nodes, c = [], {}
nodes += [sched("22:00 hằng ngày", "0 22 * * *", [-1340, 300]),
          sched("05:25 bù (đến 11:25)", "25 5-11 * * *", [-1340, 480], notes="Gói bài của lịch hôm nay nếu tối qua máy tắt (bài đã Gói sẵn thì bỏ qua)."),
          gget("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\"", [-1120, 300]),
          gget("Đọc Pool Content SM", POOL_RANGE, [-900, 300]),
          gget("Đọc content KE", KE_RANGE, [-680, 300], sheet=KE_SHEET),
          gget_ct("Đọc content tường KE", [-570, 460]),
          code("Chọn bài cần gói", pick_js, [-460, 300]),
          iff("Có bài?", "{{ !$json.empty && !!$json.folderId }}", [-240, 300]),
          node("Tạo thư mục gói", "n8n-nodes-base.executeCommand", 1, {
              "command": "=mkdir {{ $('Có bài?').all().map(i => '\"' + i.json.dir.split('/').join('\\\\') + '\"').join(' ') }} 2>nul & exit /b 0",
              "executeOnce": True},
              [-130, 140], notes="n8n không tự tạo thư mục khi ghi file → 1 lệnh mkdir nhiều thư mục; thư mục đã có thì mkdir báo lỗi nhưng vẫn tạo các thư mục còn lại. KHÔNG dùng 'if not exist … & if …' (cmd gộp phần sau & vào if đầu)."),
          code("Tạo caption.txt", caption_js, [-20, 140]),
          node("Ghi caption.txt", "n8n-nodes-base.readWriteFile", 1, {"operation": "write", "fileName": "={{ $json.dir + '/caption.txt' }}", "dataPropertyName": "data", "options": {}}, [200, 140]),
          node("Liệt kê ảnh trong folder Drive", "n8n-nodes-base.httpRequest", 4.2, {
              "url": "={{ $json.fileId ? 'https://www.googleapis.com/drive/v3/files/' + $json.fileId + '?fields=id,name,mimeType,thumbnailLink&supportsAllDrives=true' : 'https://www.googleapis.com/drive/v3/files?q=' + encodeURIComponent(\"'\" + $json.folderId + \"' in parents and trashed=false\") + '&fields=files(id,name,mimeType,thumbnailLink)&supportsAllDrives=true&includeItemsFromAllDrives=true' }}",
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleDriveOAuth2Api", "options": {}}, [-20, 380],
              notes="CHỌN CREDENTIAL: Google Drive OAuth2. Folder do người khác sở hữu vẫn liệt kê được nếu tài khoản này mở được link.", retryOnFail=True, maxTries=3),
          code("Tách từng ảnh", explode_js, [200, 380]),
          node("Tải ảnh JPG 2048px", "n8n-nodes-base.httpRequest", 4.2, {
              "url": "={{ $json.url }}",
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleDriveOAuth2Api",
              "options": {"response": {"response": {"responseFormat": "file"}}, "timeout": 120000, "batching": {"batch": {"batchSize": 1, "batchInterval": 1000}}}}, [420, 380],
              notes="Tải thumbnail 2048px (JPG). Ảnh lỗi/đứt kết nối chỉ bỏ ảnh đó (bài ghi 'Lỗi gói k/n', lượt sau gói lại), không làm hỏng cả lượt.", retryOnFail=True, maxTries=3, waitBetweenTries=3000, onError="continueRegularOutput"),
          node("Lưu ảnh vào gói", "n8n-nodes-base.readWriteFile", 1, {"operation": "write", "fileName": "={{ $json.dir + '/' + String($json.idx).padStart(2, '0') + '.jpg' }}", "dataPropertyName": "data", "options": {}}, [640, 380], onError="continueRegularOutput"),
          code("Gom kết quả theo bài", r"""const by = {};
// Bài nào folder không có ảnh (video, thư mục con, trống) cũng phải ghi "Lỗi gói 0/0 ảnh"
for (const it of $('Có bài?').all()) { const k = it.json.row; by[k] = { row: k, code: it.json.code, note: it.json.note || '', total: 0, saved: 0 }; }
for (const it of $('Tách từng ảnh').all()) { const k = it.json.row; by[k] = by[k] || { row: k, code: it.json.code, note: it.json.note || '', saved: 0 }; by[k].total = it.json.total; }
for (const it of $input.all()) { const k = it.json.row; if (by[k] && !it.json.error) by[k].saved++; }   // ảnh tải/ghi lỗi không tính
// bỏ nhãn gói của lượt trước để ghi chú không dài thêm mỗi lần gói lại
for (const b of Object.values(by)) b.note = String(b.note).replace(/( · )?Lỗi gói \d+\/\d+ ảnh/g, '');
// Ghi kết quả vào cột J (Ghi chú) của chính dòng Lịch SM — cấp 3 đọc "Gói sẵn" là có thư mục anh-dang-bai/Kxxx
const tag = b => (b.saved > 0 && b.saved === b.total ? 'Gói sẵn' : 'Lỗi gói') + ` ${b.saved}/${b.total} ảnh`;
const data = Object.values(by).map(b => ({ range: `'Lịch SM'!J${b.row}`, values: [[(b.note ? b.note + ' · ' : '') + tag(b)]] }));
// Bài chế độ chia sẻ (lệnh có "remake") gói đủ ảnh → làm lại ảnh bằng KE Studio vào <gói>/remake (node kế tiếp)
const rm = new Set($('Có bài?').all().filter(i => i.json.remake).map(i => i.json.row));
const remake = Object.values(by).filter(b => rm.has(b.row) && b.saved > 0 && b.saved === b.total).map(b => b.code);
return [{ json: { data, remake, n: Object.keys(by).length } }];""", [860, 380]),
          gpost("Ghi trạng thái gói", "/values:batchUpdate", "{ valueInputOption: 'USER_ENTERED', data: $json.data }", [1080, 380]),
          node("Làm lại ảnh bằng KE Studio", "n8n-nodes-base.executeCommand", 1, {
              "command": "={{ ($('Gom kết quả theo bài').first().json.remake || []).map(c => 'node \"C:/claude remote/tools/ke-studio-remake.mjs\" \"C:/claude remote/anh-dang-bai/' + c + '\" \"C:/claude remote/anh-dang-bai/' + c + '/remake\"').join(' & ') || 'echo khong co bai can lam lai' }}",
              "executeOnce": True}, [1300, 380], onError="continueRegularOutput",
              notes="Mỗi gói bài chế độ chia sẻ: ảnh gốc → <gói>/remake/01.jpg… (KE Studio, Edge chạy ngầm, ~20 giây/gói). Lỗi thì cấp 3 tự chạy lại script.")]
for a, b, o in [("22:00 hằng ngày", "Đọc Lịch SM", 0), ("05:25 bù (đến 11:25)", "Đọc Lịch SM", 0), ("Đọc Lịch SM", "Đọc Pool Content SM", 0), ("Đọc Pool Content SM", "Đọc content KE", 0),
                ("Đọc content KE", "Đọc content tường KE", 0), ("Đọc content tường KE", "Chọn bài cần gói", 0), ("Chọn bài cần gói", "Có bài?", 0),
                ("Có bài?", "Tạo thư mục gói", 0), ("Có bài?", "Liệt kê ảnh trong folder Drive", 0), ("Tạo thư mục gói", "Tạo caption.txt", 0), ("Tạo caption.txt", "Ghi caption.txt", 0),
                ("Liệt kê ảnh trong folder Drive", "Tách từng ảnh", 0), ("Tách từng ảnh", "Tải ảnh JPG 2048px", 0), ("Tải ảnh JPG 2048px", "Lưu ảnh vào gói", 0),
                ("Lưu ảnh vào gói", "Gom kết quả theo bài", 0), ("Gom kết quả theo bài", "Ghi trạng thái gói", 0), ("Ghi trạng thái gói", "Làm lại ảnh bằng KE Studio", 0)]:
    link(c, a, b, o)
save("L1-03-chuan-bi-goi-bai.json", "L1-03 Chuẩn bị gói bài (caption + ảnh)", nodes, c,
     "Cấp 3 chỉ cần mở thư mục anh-dang-bai/Kxxx: có caption.txt và 01.jpg, 02.jpg…")

# ---------------------------------------------------------------- L1-04 báo cáo ngày + đèn
report_js = CONFIG_JS + r"""
const nk = ($('Đọc Nhật Ký SM').first().json.values || []), kpi = ($('Đọc Target + Workload').first().json.values || []),
      lich = ($('Đọc Lịch SM').first().json.values || []);
const today = isoOf(vnNow());
const d = new Date(today); const todayVN = `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}`;
const isToday = s => (s || '').startsWith(today) || (s || '').startsWith(todayVN);
const quota = {}; for (const r of kpi) if (/^SM0\d$/.test(r[0])) quota[r[0]] = { wall: +r[3] || 0, grp: +r[6] || 0 };
const per = {};
for (const r of nk.filter(r => isToday(r[0]))) {
  const n = r[1]; const p = per[n] = per[n] || { xong: 0, loi: 0, wall: 0, grp: 0, join: 0, fr: 0, tt: 0, red: false };
  if (r[8] === 'Xong' || r[8] === 'Một phần') p.xong++; else p.loi++;
  const sl = +r[9] || 0;
  if (r[3] === 'Đăng bài') { if (/group/i.test(r[4] || '')) p.grp += sl; else p.wall += sl; }
  if (r[3] === 'Join group') p.join += sl; if (r[3] === 'Kết bạn') p.fr += sl;
  if (/^Tương tác/.test(r[3] || '') || r[3] === 'Tim story') p.tt += sl;
  if (/checkpoint|identity|xác minh|can.?t use|bị gỡ|hạn chế/i.test((r[5] || '') + ' ' + (r[7] || ''))) p.red = true;
}
const left = lich.filter(r => isToday(r[0]) && r[7] === 'Chờ');
const rows = Object.entries(per).map(([n, p]) => {
  const q = quota[n] || { wall: 0, grp: 0 };
  const den = p.red ? 'Đỏ' : (p.loi > p.xong || p.wall < q.wall || p.grp < q.grp) ? 'Vàng' : 'Xanh';
  return [today, n, p.xong, p.loi, p.wall, p.grp, p.join, p.fr, p.tt, den, left.filter(r => r[2] === n).length + ' việc còn Chờ'];
});
// Tồn kho content cho ngày làm việc kế tiếp (cùng công thức L1-02 / L1-06)
const V = n => { try { return (($(n).first().json) || {}).values || []; } catch (e) { return []; } };
const stock = stockOf({ ke: V('Đọc content KE'), pool: V('Đọc Pool Content SM'), lich, nk, acc: V('Đọc Tài khoản'), kpi, d: targetDayOf(vnNow()) });
const stockLine = (stock.mode === 'Ít' ? '⚠️ ' : '📦 ') + stock.tag.replace(/^kho/, 'Kho content:')
  + (stock.mode === 'Ít' ? ' → L1-06 đẩy ' + CFG.L2_CAPTION_JOBS['Ít'] + ' việc phái sinh/lượt; cần duyệt caption ở Pool Content SM / bổ sung KE'
     : stock.mode === 'Đầy' ? ' → chế độ hấp thụ: lấp đủ slot, phái sinh giảm còn ' + CFG.L2_CAPTION_JOBS['Đầy'] + ' việc/lượt' : '');
const text = '📊 Smock ' + today + '\n' + rows.map(r => `${r[1]} ${r[9] === 'Đỏ' ? '🔴' : r[9] === 'Vàng' ? '🟡' : '🟢'} xong ${r[2]}, lỗi ${r[3]}, tường ${r[4]}, group ${r[5]}`).join('\n') + (left.length ? `\nCòn ${left.length} việc Chờ` : '')
  + '\n' + stockLine;
return [{ json: { rows, text, stock: { mode: stock.mode, days: stock.days, unused: stock.unused, need: stock.need } } }];"""
nodes, c = [], {}
nodes += [sched("23:50 hằng ngày", "50 23 * * *", [-900, 300]),
          gget("Đọc Nhật Ký SM", "\"'Nhật Ký SM'!A2:K5000\"", [-680, 300]),
          gget("Đọc Target + Workload", "\"'Target + Workload'!A4:K11\"", [-460, 300]),
          gget("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\"", [-240, 300]),
          gget("Đọc Tài khoản", "\"'Tài khoản'!A2:I20\"", [-240, 460]),
          gget("Đọc Pool Content SM", POOL_RANGE, [-130, 460]),
          gget("Đọc content KE", KE_RANGE, [-20, 460], sheet=KE_SHEET),
          gget_ct("Đọc content tường KE", [90, 460]),
          code("Tính báo cáo + đèn", report_js, [-20, 300], notes="Đèn: Đỏ nếu có cảnh báo FB trong log; Vàng nếu lỗi nhiều hơn xong hoặc thiếu bài so với KPI ngày. Thêm dòng tồn kho content (Đầy/Vừa/Ít). Không ghi tab riêng: tab Báo cáo SM đã tự tính từ Nhật Ký SM; L1-02 tự tính đèn từ Nhật Ký SM."),
          telegram("Gửi nhóm", "{{ $('Tính báo cáo + đèn').first().json.text }}", [200, 300])]
for a, b in [("23:50 hằng ngày", "Đọc Nhật Ký SM"), ("Đọc Nhật Ký SM", "Đọc Target + Workload"), ("Đọc Target + Workload", "Đọc Lịch SM"),
             ("Đọc Lịch SM", "Đọc Tài khoản"), ("Đọc Tài khoản", "Đọc Pool Content SM"), ("Đọc Pool Content SM", "Đọc content KE"),
             ("Đọc content KE", "Đọc content tường KE"), ("Đọc content tường KE", "Tính báo cáo + đèn"), ("Tính báo cáo + đèn", "Gửi nhóm")]:
    link(c, a, b)
save("L1-04-bao-cao-ngay.json", "L1-04 Báo cáo ngày + đèn sức khỏe", nodes, c, "Tóm tắt cuối ngày gửi nhóm (bật node Telegram nếu dùng). Số liệu chi tiết xem tab Báo cáo SM.")

# ---------------------------------------------------------------- L1-05 kiểm hợp đồng (trước & sau ca)
contract_js = CONFIG_JS + r"""
const HEADERS = %s;
// Chỉ báo lệch, KHÔNG đòi tạo tab: tab bị đổi tên/xoá hoặc cột workflow đang dùng bị dời chỗ
const tabs = Object.keys(HEADERS); const res = $input.first().json.valueRanges || [];
const norm = s => String(s || '').trim().replace(/\s+/g, ' ').toLowerCase();
const problems = [];
tabs.forEach((t, i) => {
  const got = ((res[i] || {}).values || [[]])[0] || [];
  if (!res[i]) { problems.push(`Không đọc được tab "${t}" (đổi tên hoặc xoá?)`); return; }
  HEADERS[t].forEach((h, j) => { if (h !== null && !norm(got[j]).startsWith(norm(h))) problems.push(`${t}: cột ${String.fromCharCode(65 + j)} workflow đọc là "${h}", sheet đang là "${got[j] || ''}"`); });
});
return [{ json: { problems, ok: problems.length === 0 } }];""" % HEADERS
stuck_js = CONFIG_JS + r"""
const lh = ($('Đọc Lead Hunter').first().json.values || []), lich = ($('Đọc Lịch SM').first().json.values || []);
const problems = [...$('Kiểm tiêu đề').first().json.problems];
const now = vnNow();
const t = new Date(now); t.setDate(t.getDate() + (now.getHours() >= 12 ? 1 : 0));
// 1) Bài có lịch đăng (ngày làm việc tới) mà L1-03 chưa ghi "Gói sẵn" vào cột J
const needPack = lich.filter(r => sameDay(r[0], t) && /^đăng/.test(r[4] || '') && /\bK\d{3,}\b/.test(r[5] || '') && !/Gói sẵn/.test(r[9] || ''));
for (const r of needPack) problems.push(`Bài ${(/K\d{3,}/.exec(r[5]) || [''])[0]} ngày ${isoOf(t)} chưa có gói (${(r[9] || '').slice(-40) || 'cột J trống'})`);
// 2) Lead chờ duyệt quá 48 giờ
const old = lh.filter(r => r[11] === 'Chờ duyệt' && (now - new Date(String(r[0] || '').replace(' ', 'T'))) > 48 * 3600e3).length;
if (old) problems.push(`${old} lead "Chờ duyệt" quá 48 giờ`);
// 3) Lịch hôm qua còn "Chờ" (cấp 3 bỏ sót hoặc webhook không ghi)
const y = new Date(now); y.setDate(y.getDate() - 1);
const left = lich.filter(r => sameDay(r[0], y) && r[7] === 'Chờ').length;
if (left) problems.push(`${left} việc ngày ${isoOf(y)} vẫn "Chờ" — kiểm cấp 3 hoặc webhook`);
return [{ json: { problems, text: problems.length ? '⚠️ Kiểm hợp đồng Smock\n- ' + problems.join('\n- ') : '✅ Kiểm hợp đồng Smock: không có vấn đề' } }];"""
nodes, c = [], {}
nodes += [sched("05:40 và 21:50", "40 5,21 * * *", [-900, 300], notes="06:30: trước ca (gói bài hôm nay đủ chưa). 21:50: sau khi sinh lịch (gói bài mai sẽ làm lúc 22:00)."),
          node("Đọc dòng tiêu đề mọi tab", "n8n-nodes-base.httpRequest", 4.2, {
              "url": "=" + API + "/values:batchGet?" + "&".join("ranges=" + __import__("urllib.parse").parse.quote("'%s'!%d:%d" % (t, v.get("header_row", 1), v.get("header_row", 1)), safe="") for t, v in CONTRACT["tabs"].items()),
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api", "options": {}}, [-680, 300], retryOnFail=True, maxTries=3,
              notes="Đọc đúng dòng tiêu đề của từng tab đang có (ops/contract.json)."),
          code("Kiểm tiêu đề", contract_js, [-460, 300]),
          gget("Đọc Lead Hunter", "\"'Lead Hunter'!A2:N5000\"", [-240, 300]),
          gget("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\"", [-20, 300]),
          code("Tìm việc kẹt", stuck_js, [200, 300]),
          telegram("Báo nếu có vấn đề", "{{ $('Tìm việc kẹt').first().json.text }}", [420, 300])]
for a, b, o in [("05:40 và 21:50", "Đọc dòng tiêu đề mọi tab", 0), ("Đọc dòng tiêu đề mọi tab", "Kiểm tiêu đề", 0), ("Kiểm tiêu đề", "Đọc Lead Hunter", 0),
             ("Đọc Lead Hunter", "Đọc Lịch SM", 0), ("Đọc Lịch SM", "Tìm việc kẹt", 0), ("Tìm việc kẹt", "Báo nếu có vấn đề", 0)]:
    link(c, a, b, o)
save("L1-05-kiem-hop-dong.json", "L1-05 Kiểm hợp đồng dữ liệu + việc kẹt", nodes, c,
     "Bắt lỗi phối hợp giữa 3 cấp: sai tiêu đề cột, gói bài thiếu, lead tồn, lịch hôm qua còn Chờ.")

# ---------------------------------------------------------------- L1-06 cầu nối cấp 2 (đẩy việc tối, kéo kết quả sáng)
export_js = CONFIG_JS + r"""
const V = n => { try { return (($(n).first().json) || {}).values || []; } catch (e) { return []; } };
const gs = V('Đọc Group Score'), lich = V('Đọc Lịch SM'), poolRaw = V('Đọc Pool Content SM');
const pool = buildPool(V('Đọc content KE'), poolRaw);
const stamp = isoOf(vnNow()).replace(/-/g, '');
// Việc đã gửi (inbox/outbox/done của repo cấp 2) → không gửi trùng bài gốc, đánh số tiếp trong ngày
let sentRaw = []; try { sentRaw = $('Đọc JSON đã gửi').all().map(x => (x.json && (x.json.data || x.json)) || {}); } catch (e) {}
const sentSrc = new Set(sentRaw.filter(o => o.kind === 'caption').map(o => o.source_code));
let n = 0; for (const o of sentRaw) { const m = new RegExp('^[A-Z]{3}-' + stamp + '-(\\d{3})$').exec(o.task_id || ''); if (m) n = Math.max(n, +m[1]); }
const files = [];
const id = p => `${p}-${stamp}-${String(++n).padStart(3, '0')}`;
// Caption cần phái sinh: content gốc đã đăng ≥ CONTENT_REUSE_DAYS ngày trước, chưa có bản phái sinh trong Pool Content SM; tối đa 10 việc/đêm
const parseDay = s => { s = String(s || ''); let m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s); if (m) return new Date(+m[1], +m[2] - 1, +m[3]);
  m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})/.exec(s); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
// Chỉ tính ngày ĐÃ ĐĂNG thật (H Done / có URL): bài xếp lịch mà không đăng thì chưa "dùng" bộ ảnh
const lastUse = {}; for (const r of lich) { const dd = parseDay(r[0]); if (!dd || !(/^(Done|Đã đăng)$/i.test(String(r[7] || '').trim()) || String(r[8] || '').trim())) continue;
  for (const m of lichText(r).matchAll(/\b((?:CG|PC|CT|DG|KA)\d+)\b/g)) if (!lastUse[m[1]] || lastUse[m[1]] < dd) lastUse[m[1]] = dd; }
const derived = new Set(); for (const r of poolRaw) { const m = /Phái sinh từ ((?:CG|PC|CT|DG|KA)\d+)/i.exec(r[3] || ''); if (m) derived.add(m[1]); }
const now = vnNow();
// Kiểm tồn kho → số việc phái sinh lượt này: Đầy gửi ít (đang dư content gốc), Ít gửi nhiều
const stock = stockOf({ ke: V('Đọc content KE'), pool: poolRaw, lich, nk: V('Đọc Nhật Ký SM'), acc: V('Đọc Tài khoản'), kpi: V('Đọc Target + Workload'), d: targetDayOf(now) });
const capJobs = CFG.L2_CAPTION_JOBS[stock.mode] ?? 10;
pool.filter(x => /^CG/.test(x.id) && lastUse[x.id] && (now - lastUse[x.id]) / 864e5 >= CFG.CONTENT_REUSE_DAYS && !derived.has(x.id) && !sentSrc.has(x.id)).slice(0, capJobs)
  .forEach(x => files.push({ path: `inbox/captions/${id('CAP')}.json`, body: { task_id: null, kind: 'caption', sheet_row: x.row, source_code: x.id, source_caption: x.caption, type: 'group', image_link: x.media, variants: 3 } }));
gs.forEach((r, i) => { if (r[16] === 'Chờ chấm' && r[4]) files.push({ path: `inbox/groups/${id('GRP')}.json`, body: { task_id: null, kind: 'group', sheet_row: i + 2, stt: +r[0], name: r[1], url: r[2], text_file: r[4] } }); });
const out = [];
if (now.getDay() === 0) {
  files.push({ path: `inbox/reports/${id('RPT')}.json`, body: { task_id: null, kind: 'weekly_report', week_ending: stamp } });
  // Số liệu tuần cho scripts/weekly_numbers.py của cấp 2 (data/weekly/*.csv). Repo cấp 2 có thể public →
  // chỉ xuất SỐ theo nick/ngày và trạng thái lead, không xuất tên, link hay nội dung của khách.
  const nk = V('Đọc Nhật Ký SM'), lh = V('Đọc Lead Hunter');
  const csv = rows => rows.map(r => r.map(v => { v = String(v ?? ''); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }).join(',')).join('\n') + '\n';
  const from = new Date(now); from.setDate(from.getDate() - 6); from.setHours(0, 0, 0, 0);
  const per = {};
  for (const r of nk) { const dd = parseDay(r[0]); if (!dd || dd < from || !/^SM0\d$/.test(r[1] || '')) continue;
    const k = isoOf(dd) + '|' + r[1]; const p = per[k] = per[k] || { xong: 0, loi: 0, wall: 0, grp: 0, join: 0, fr: 0, tt: 0, red: false };
    if (r[8] === 'Xong' || r[8] === 'Một phần') p.xong++; else p.loi++;
    const sl = +r[9] || 0;
    if (r[3] === 'Đăng bài') { if (/group/i.test(r[4] || '')) p.grp += sl; else p.wall += sl; }
    if (r[3] === 'Join group') p.join += sl; if (r[3] === 'Kết bạn') p.fr += sl;
    if (/^Tương tác/.test(r[3] || '') || r[3] === 'Tim story') p.tt += sl;
    if (/checkpoint|identity|xác minh|can.?t use|bị gỡ|hạn chế/i.test((r[5] || '') + ' ' + (r[7] || ''))) p.red = true; }
  const bc = [['Ngày', 'Nick', 'Việc xong', 'Việc lỗi', 'Bài tường', 'Bài group', 'Join', 'Kết bạn', 'Tương tác', 'Đèn', 'Ghi chú']]
    .concat(Object.keys(per).sort().map(k => { const [dd, n] = k.split('|'); const p = per[k];
      return [dd, n, p.xong, p.loi, p.wall, p.grp, p.join, p.fr, p.tt, p.red ? 'Đỏ' : p.loi > p.xong ? 'Vàng' : 'Xanh', '']; }));
  const lead = [['Trạng thái']].concat(lh.filter(r => r[11]).map(r => [r[11]]));
  for (const [p, rows] of [['data/weekly/bao-cao-ngay.csv', bc], ['data/weekly/lead-hunter.csv', lead]])
    out.push({ json: { path: p }, binary: { data: { data: Buffer.from(csv(rows), 'utf8').toString('base64'), mimeType: 'text/csv', fileName: p.split('/').pop() } } });
}
return out.concat(files.map(f => { f.body.task_id = f.path.split('/').pop().replace('.json', ''); return { json: f, binary: { data: { data: Buffer.from(JSON.stringify(f.body, null, 2)).toString('base64'), mimeType: 'application/json', fileName: f.path.split('/').pop() } } }; }));"""
import_js = CONFIG_JS + r"""
const FORBID = %s;
const rows = []; const errors = [];
// STT kế tiếp của tab Pool Content SM (caption phái sinh ghi vào đây, Phân loại = "Phái sinh từ CGn – chờ duyệt"; người duyệt xoá chữ "chờ duyệt" là được dùng)
let stt = 0; try { for (const r of ($('Đọc Pool Content SM (sáng)').first().json.values || [])) stt = Math.max(stt, +r[0] || 0); } catch (e) {}
// Kết quả cấp 2 có thể không mang image_link → tra lại theo mã bài gốc (CGn trong KE, PCn trong Pool Content SM)
const media = {}; try {
  for (const x of buildPool(($('Đọc content KE (sáng)').first().json.values || []), ($('Đọc Pool Content SM (sáng)').first().json.values || []))) media[x.id] = x.media;
} catch (e) {}
const okIds = [];
for (const it of $input.all()) {
  if (!it.json || !Object.keys(it.json).length || (it.json.error && !it.json.data)) continue;   // outbox trống / file không đọc được
  const o = it.json.data || it.json; const fname = it.json.fileName || '';
  // Việc của SmockPoster (lọc kết bạn FRD, caption bài tường) do app tự đọc ở outbox → n8n bỏ qua, không báo lỗi, không đưa vào Pool Content SM
  if (/^FRD-\d{8}-\d{3}$/.test(o.task_id || '') || (o.kind === 'caption' && o.type === 'wall')) continue;
  if (!/^(CAP|GRP|RPT)-\d{8}-\d{3}$/.test(o.task_id || '')) { errors.push(`${fname}: thiếu/ sai task_id`); continue; }
  if (JSON.stringify(o).match(new RegExp('"(' + FORBID.join('|') + ')"', 'i'))) { errors.push(`${o.task_id}: có trường bị cấm`); continue; }
  if (o.kind === 'caption') {
    if (!Array.isArray(o.variants) || !o.variants.length) { errors.push(`${o.task_id}: không có variants`); continue; }
    o.variants.forEach((v, k) => rows.push({ append: [++stt, v.caption, o.image_link || media[o.source_code] || '', `Phái sinh từ ${o.source_code} (v${k + 1}) – chờ duyệt`, '', `Cấp 2 ${o.task_id}`] }));
  } else if (o.kind === 'group') {
    const s = o.scores || {}; const keys = ['gates', 'icp', 'sell', 'active', 'engage', 'buyer', 'geo', 'spam'];
    if (!keys.every(k => k in s)) { errors.push(`${o.task_id}: thiếu điểm`); continue; }
    rows.push({ update: { range: `'Group Score'!F${o.sheet_row}:Q${o.sheet_row}`, values: [[s.gates, s.icp, s.sell, s.active, s.engage, s.buyer, s.geo, s.spam, o.total, o.tier, String(o.evidence || '').slice(0, 1000), 'Đã chấm']] } });
  }
  okIds.push(o.task_id);   // chỉ file nhận hợp lệ mới chuyển sang done/; file lỗi để lại cho cấp 2 làm lại
}
return [{ json: { appends: rows.filter(r => r.append).map(r => r.append), updates: rows.filter(r => r.update).map(r => r.update), errors, ok_ids: okIds } }];""" % FORBID
nodes, c = [], {}
nodes += [sched("22:15 đẩy việc sang cấp 2", "15 22 * * *", [-1340, 160]),
          sched("08:35 đẩy việc (bù)", "35 8 * * *", [-1340, 20], notes="Máy tắt đêm thì sáng đẩy việc; người dùng gõ 'tiếp tục công việc' cho Copilot sau 08:35."),
          gget("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\"", [-1120, 160]),
          gget("Đọc Pool Content SM", POOL_RANGE, [-900, 160]),
          gget("Đọc content KE", KE_RANGE, [-680, 160], sheet=KE_SHEET),
          gget("Đọc Group Score", "\"'Group Score'!A2:R500\"", [-460, 160]),
          gget("Đọc Nhật Ký SM", "\"'Nhật Ký SM'!A2:J8000\"", [-460, 20]),
          gget("Đọc Lead Hunter", "\"'Lead Hunter'!A2:N5000\"", [-350, 20]),
          gget("Đọc Tài khoản", "\"'Tài khoản'!A2:I20\"", [-460, -260]),
          gget("Đọc Target + Workload", "\"'Target + Workload'!A4:K11\"", [-350, -260], notes="Tính tồn kho content (số bài cần/ngày) → số việc phái sinh gửi cấp 2."),
          node("git pull (trước khi gửi)", "n8n-nodes-base.executeCommand", 1, {"command": "git -C \"C:/smock-level2-copilot\" pull --rebase --autostash", "executeOnce": True}, [-350, -120]),
          node("Đọc việc đã gửi", "n8n-nodes-base.readWriteFile", 1, {"fileSelector": "C:/smock-level2-copilot/**/CAP-*.json", "options": {}}, [-240, -120], alwaysOutputData=True),
          node("Đọc JSON đã gửi", "n8n-nodes-base.extractFromFile", 1, {"operation": "fromJson", "options": {}}, [-130, -120], onError="continueRegularOutput", alwaysOutputData=True),
          code("Tạo file việc", export_js, [-240, 160], notes="Mỗi việc một file JSON có task_id duy nhất. Số việc phái sinh theo tồn kho: Đầy 3 · Vừa 10 · Ít 15 (CFG.L2_CAPTION_JOBS)."),
          node("Ghi vào inbox repo cấp 2", "n8n-nodes-base.readWriteFile", 1, {"operation": "write", "fileName": "={{ 'C:/smock-level2-copilot/' + $json.path }}", "dataPropertyName": "data", "options": {}}, [-20, 160]),
          node("git commit + push inbox", "n8n-nodes-base.executeCommand", 1, {"command": "=git -C \"C:/smock-level2-copilot\" add inbox data && git -C \"C:/smock-level2-copilot\" commit -m \"inbox {{ $now.toFormat('yyyy-MM-dd HH:mm') }}\" & git -C \"C:/smock-level2-copilot\" pull --rebase --autostash && git -C \"C:/smock-level2-copilot\" push", "executeOnce": True}, [200, 160],
               notes="Cần bật node Execute Command (xem n8n/level1/README.md) và git đã đăng nhập trên máy."),
          sched("06:30 kéo kết quả cấp 2", "30 6,9,11,14,16 * * *", [-1120, 500], notes="06:30 + 09:30, 11:30, 14:30, 16:30: Copilot chạy giờ hành chính thì kết quả về sheet trong ≤ 2 tiếng."),
          gget("Đọc Pool Content SM (sáng)", POOL_RANGE, [-1010, 500]),
          gget("Đọc content KE (sáng)", KE_RANGE, [-850, 620], sheet=KE_SHEET),
          node("git pull", "n8n-nodes-base.executeCommand", 1, {"command": "git -C \"C:/smock-level2-copilot\" pull --rebase --autostash", "executeOnce": True}, [-680, 500]),
          node("Đọc file outbox", "n8n-nodes-base.readWriteFile", 1, {"fileSelector": "C:/smock-level2-copilot/outbox/*/*.json", "options": {}}, [-460, 500], alwaysOutputData=True),
          node("Đọc JSON", "n8n-nodes-base.extractFromFile", 1, {"operation": "fromJson", "options": {}}, [-240, 500], onError="continueRegularOutput", alwaysOutputData=True),
          code("Kiểm + chuyển thành lệnh ghi", import_js, [-20, 500], notes="Từ chối file sai task_id, thiếu điểm, hoặc có trường bị cấm (SĐT, email, mật khẩu)."),
          iff("Có caption?", "{{ $('Kiểm + chuyển thành lệnh ghi').first().json.appends.length > 0 }}", [90, 500]),
          gpost("Thêm caption phái sinh (Chờ duyệt)", "/values/{{ encodeURIComponent(\"'Pool Content SM'!A:F\") }}:append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS", "{ values: $('Kiểm + chuyển thành lệnh ghi').first().json.appends }", [200, 400]),
          iff("Có điểm group?", "{{ $('Kiểm + chuyển thành lệnh ghi').first().json.updates.length > 0 }}", [310, 500]),
          gpost("Cập nhật điểm group + trạng thái", "/values:batchUpdate", "{ valueInputOption: 'USER_ENTERED', data: $('Kiểm + chuyển thành lệnh ghi').first().json.updates }", [420, 400]),
          node("Chuyển outbox đã xử lý sang done", "n8n-nodes-base.executeCommand", 1, {"command": "=powershell -NoProfile -Command \"cd 'C:/smock-level2-copilot'; New-Item -ItemType Directory -Force done | Out-Null; foreach ($i in @({{ $('Kiểm + chuyển thành lệnh ghi').first().json.ok_ids.map(x => \"'\" + x + \"'\").join(',') }})) { Get-ChildItem outbox -Recurse -Filter ($i + '.*') | ForEach-Object { git mv $_.FullName ('done/' + $_.Name) } }; git commit -m 'done'; git pull --rebase --autostash; git push\"", "executeOnce": True}, [640, 440],
               notes="Chỉ chuyển file đã nhận hợp lệ (ok_ids). File bị từ chối nằm lại outbox để cấp 2 sửa."),
          telegram("Báo lỗi file cấp 2", "{{ $('Kiểm + chuyển thành lệnh ghi').first().json.errors.length ? '⚠️ Cấp 2: ' + $('Kiểm + chuyển thành lệnh ghi').first().json.errors.join('; ') : '✅ Cấp 2: đã nhập kết quả' }}", [860, 440])]
for a, b in [("22:15 đẩy việc sang cấp 2", "Đọc Lịch SM"), ("08:35 Thứ 2–7 đẩy việc (bù)", "Đọc Lịch SM"), ("Đọc Lịch SM", "Đọc Pool Content SM"), ("Đọc Pool Content SM", "Đọc content KE"),
             ("Đọc content KE", "Đọc Group Score"), ("Đọc Group Score", "Đọc Nhật Ký SM"), ("Đọc Nhật Ký SM", "Đọc Lead Hunter"), ("Đọc Lead Hunter", "Đọc Tài khoản"), ("Đọc Tài khoản", "Đọc Target + Workload"), ("Đọc Target + Workload", "git pull (trước khi gửi)"),
             ("git pull (trước khi gửi)", "Đọc việc đã gửi"), ("Đọc việc đã gửi", "Đọc JSON đã gửi"), ("Đọc JSON đã gửi", "Tạo file việc"),
             ("Tạo file việc", "Ghi vào inbox repo cấp 2"), ("Ghi vào inbox repo cấp 2", "git commit + push inbox"),
             ("06:30 kéo kết quả cấp 2", "Đọc Pool Content SM (sáng)"), ("Đọc Pool Content SM (sáng)", "Đọc content KE (sáng)"), ("Đọc content KE (sáng)", "git pull"), ("git pull", "Đọc file outbox"), ("Đọc file outbox", "Đọc JSON"), ("Đọc JSON", "Kiểm + chuyển thành lệnh ghi"),
             ("Chuyển outbox đã xử lý sang done", "Báo lỗi file cấp 2")]:
    link(c, a, b)
# Chỉ gọi Google Sheets khi thật sự có dòng cần ghi
for a, b, o in [("Kiểm + chuyển thành lệnh ghi", "Có caption?", 0), ("Có caption?", "Thêm caption phái sinh (Chờ duyệt)", 0), ("Có caption?", "Có điểm group?", 1),
                ("Thêm caption phái sinh (Chờ duyệt)", "Có điểm group?", 0), ("Có điểm group?", "Cập nhật điểm group + trạng thái", 0),
                ("Có điểm group?", "Chuyển outbox đã xử lý sang done", 1), ("Cập nhật điểm group + trạng thái", "Chuyển outbox đã xử lý sang done", 0)]:
    link(c, a, b, o)
save("L1-06-cau-noi-cap-2.json", "L1-06 Cầu nối cấp 2 (inbox tối, outbox sáng)", nodes, c,
     "Bàn giao cấp 1 ↔ cấp 2 bằng file JSON trong repo smock-level2-copilot. Caption phái sinh luôn vào 'Chờ duyệt caption', người duyệt mới dùng.")

# ---------------------------------------------------------------- L1-07 heartbeat + sao lưu
nodes, c = [], {}
nodes += [sched("Mỗi 10 phút", "*/10 * * * *", [-600, 160]),
          node("Ping healthchecks", "n8n-nodes-base.httpRequest", 4.2, {"url": "https://hc-ping.com/YOUR-UUID", "options": {"timeout": 10000}}, [-380, 160],
               continueOnFail=True, disabled=True, notes="TẮT sẵn. Muốn dùng: tạo check miễn phí ở healthchecks.io (chu kỳ 10 phút, grace 20 phút), dán link thay YOUR-UUID rồi bật node."),
          sched("00:15 hằng ngày", "15 0 * * *", [-600, 420]),
          node("Xuất toàn bộ workflow", "n8n-nodes-base.executeCommand", 1, {"command": "=set N8N_RUNNERS_BROKER_PORT=5689&& set N8N_PORT=5699&& C:\\n8n\\bin\\n8n.cmd export:workflow --all --separate --output=\"C:/n8n-backup/{{ $now.toFormat('yyyy-MM-dd') }}\""}, [-380, 420],
               notes="Đổi cổng tạm để lệnh CLI không đụng cổng 5678/5679 của n8n đang chạy. C:\\n8n\\bin\\n8n.cmd nạp C:\\n8n\\.env."),
          node("Xoá bản sao lưu > 30 ngày", "n8n-nodes-base.executeCommand", 1, {"command": "powershell -NoProfile -Command \"Get-ChildItem 'C:/n8n-backup' -Directory | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Recurse -Force\""}, [-160, 420])]
link(c, "Mỗi 10 phút", "Ping healthchecks"); link(c, "00:15 hằng ngày", "Xuất toàn bộ workflow"); link(c, "Xuất toàn bộ workflow", "Xoá bản sao lưu > 30 ngày")
save("L1-07-heartbeat-sao-luu.json", "L1-07 Heartbeat + sao lưu", nodes, c, "Biết ngay khi n8n/máy chết; có bản sao lưu workflow mỗi đêm.")

# ---------------------------------------------------------------- L1-08 tab Report (sheet chính): dòng Thực tế + theo ngày + bằng chứng
# 30/11 người dùng chốt: sếp tạo tab 'Report' (dòng 1 tiêu đề, dòng 2 KPI, dòng 3 Thực tế) → n8n điền B3:E3 = số tháng này,
# bên dưới (từ dòng 5): giờ cập nhật, bảng THEO NGÀY, bảng BẰNG CHỨNG 7 ngày (link bài / link group / link người đã gửi kết bạn).
# Mess/Inquiry/Order/Pieces (F–I) chưa có nguồn số → để trống cho người dùng.
prog_js = CONFIG_JS + r"""
const V = n => { try { return (($(n).first().json) || {}).values || []; } catch (e) { return []; } };
const nk = V('Đọc Nhật Ký SM'), head = (V('Đọc tiêu đề Report')[0] || []).map(x => String(x || '').trim());
const lich = V('Đọc Lịch SM'), jg = V('Đọc Join Group SM'), af = V('Đọc Add Friend');
const num = x => { const n = +String(x == null ? '' : x).replace(/\./g, '').replace(',', '.'); return isFinite(n) ? n : 0; };
const now = vnNow(), today = isoOf(now), ym = today.slice(0, 7);
const hm = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
const dmy = s => `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}`;
const all = nk.map(r => ({ r, d: (d => d ? isoOf(d) : '')(pDay(r[0])) })).filter(x => x.d && /^SM\d+$/.test(String(x.r[1] || '').trim()));
const KIND = { 'Bài đăng TCN': r => r[3] === 'Đăng bài' && !/^group/i.test(String(r[4] || '')), 'Join Group': r => r[3] === 'Join group',
               'Gửi kết bạn': r => r[3] === 'Kết bạn', 'Đăng bài Group': r => r[3] === 'Đăng bài' && /^group/i.test(String(r[4] || '')) };
const COLS = Object.keys(KIND);
const sum = (rows, k) => rows.filter(x => KIND[k](x.r)).reduce((s, x) => s + num(x.r[9]), 0);
const month = all.filter(x => x.d.slice(0, 7) === ym);
// ---- CÔNG THỨC (04/12 sếp yêu cầu "formula nhặt full dữ liệu từ đầu tháng"): tính thẳng trên Nhật Ký SM,
// nên số tự nhảy ngay khi cấp 3 ghi 1 dòng log (không chờ n8n). n8n chỉ ghi lại công thức mỗi lượt (tự sửa nếu bị xoá).
const NK = "'Nhật Ký SM'!", A = NK + '$A$2:$A', E = `LOWER(${NK}$E$2:$E)`, D = NK + '$D$2:$D';
const dayOf = f => `IF(ISNUMBER(${A}),TEXT(${A},"${f}"),LEFT(${A},${f.length}))=TEXT(TODAY(),"${f}")`;
const KF = { 'Bài đăng TCN': `(${D}="Đăng bài")*(LEFT(${E},5)<>"group")`, 'Join Group': `(${D}="Join group")`,
             'Gửi kết bạn': `(${D}="Kết bạn")`, 'Đăng bài Group': `(${D}="Đăng bài")*(LEFT(${E},5)="group")` };
// Sheet chính để locale Việt Nam → dấu phân cách đối số là ";" (dấu "," báo #ERROR!)
const semi = f => f.replace(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/g, ';');
const fx = (k, per, nick) => semi(`=ARRAYFORMULA(SUM((${dayOf(per)})*${KF[k]}${nick ? `*(${NK}$B$2:$B="${nick}")` : ''}*IFERROR(VALUE(${NK}$J$2:$J),0)))`);
// dòng 3 "Thực tế": tổng tháng, ghi theo tên cột ở dòng 1 (sếp đổi thứ tự cột vẫn đúng)
const data = [];
head.forEach((h, i) => { if (KIND[h]) data.push({ range: `'Report'!${String.fromCharCode(65 + i)}3`, values: [[fx(h, 'yyyy-mm')]] }); });
const nickIds = [...new Set(all.map(x => String(x.r[1]).trim()))].concat(['SM01', 'SM02', 'SM03', 'SM04', 'SM05', 'SM06', 'SM07', 'SM08'])
  .filter((v, i, a) => a.indexOf(v) === i).sort().slice(0, 8);
const perNick = nickIds.map((n, i) => [n, ...COLS.map(k => fx(k, 'yyyy-mm', n)), ...COLS.map(k => fx(k, 'yyyy-mm-dd', n))]);
const colL = i => String.fromCharCode(66 + i);
const totalRow = ['TỔNG', ...Array.from({ length: 8 }, (_, i) => `=SUM(${colL(i)}9:${colL(i)}${8 + perNick.length})`)];
// ---- THEO NGÀY (tháng này, mới nhất trước)
const days = [...new Set(month.map(x => x.d))].sort().reverse();
const byDay = days.map(d => { const rs = month.filter(x => x.d === d);
  return [dmy(d), ...COLS.map(k => sum(rs, k)), [...new Set(rs.map(x => x.r[1]))].sort().join(', ')]; });
// ---- BẰNG CHỨNG 7 ngày: mỗi việc đăng bài / join / kết bạn có số lượng > 0 → link kiểm được
const urlOfK = {}; for (const r of lich) { const k = (/\b(K\d{3,})\b/.exec(r[5] || '') || [])[1]; if (k && /^https?:/.test(String(r[8] || ''))) urlOfK[k] = String(r[8]).trim(); }
const jgBy = {}; for (const r of jg) jgBy[String(r[0] || '').trim()] = { name: String(r[1] || '').trim(), url: String(r[2] || '').trim() };
const afBy = {}; for (const r of af) afBy[String(r[0] || '').trim()] = String(r[1] || '').trim();
const from = new Date(now); from.setDate(from.getDate() - 6); const fromIso = isoOf(from);
const nums = s => [...String(s || '').matchAll(/\d+/g)].map(m => m[0]);
const proof = all.filter(x => x.d >= fromIso && COLS.some(k => KIND[k](x.r)) && num(x.r[9]) > 0).map(x => { const r = x.r;
  const kind = COLS.find(k => KIND[k](r)); let links = [];
  if (r[3] === 'Đăng bài') { const k = (/\b(K\d{3,})\b/.exec((r[5] || '') + ' ' + (r[7] || '')) || [])[1]; const u = (/(https?:\/\/\S+)/.exec((r[5] || '') + ' ' + (r[7] || '')) || [])[1];
    links = [urlOfK[k] || u || ''].filter(Boolean); }
  else if (r[3] === 'Join group') links = nums(r[4]).map(s => jgBy[s] && jgBy[s].url ? `${s} ${jgBy[s].name}: ${jgBy[s].url}` : '').filter(Boolean);
  else if (r[3] === 'Kết bạn') links = nums((/kết bạn([^:]*)/i.exec(r[5] || '') || [])[1]).map(s => afBy[s] ? `${s}: ${afBy[s]}` : '').filter(Boolean);
  return { d: x.d, row: [dmy(x.d), r[1], kind, num(r[9]), String(r[5] || '').replace(/\s+/g, ' ').slice(0, 160), links.join('\n') || '(chưa có link)'] }; })
  .sort((a, b) => b.d.localeCompare(a.d)).map(x => x.row);
const W = 9, rows = [
  [`Số ở dòng 3 và bảng THEO NICK là công thức trên Nhật Ký SM: nhảy ngay khi cấp 3 ghi xong 1 việc. Bảng theo ngày + bằng chứng do n8n điền, lần gần nhất ${hm} ${dmy(today)} (10 phút/lần).`],
  [],
  ['THEO NICK (công thức, từ đầu tháng và hôm nay)'],
  ['Nick', ...COLS.map(k => `${k} · tháng`), ...COLS.map(k => `${k} · hôm nay`)],
  ...perNick,
  totalRow,
  [],
  [`THEO NGÀY · tháng ${ym.slice(5)}/${ym.slice(0, 4)} (cộng các ngày = dòng Thực tế)`],
  ['Ngày', ...COLS, 'Nick có làm'],
  ...(byDay.length ? byDay : [['Chưa có số liệu tháng này']]),
  [],
  ['BẰNG CHỨNG 7 NGÀY GẦN NHẤT (mỗi bài đăng / group đã join / lời mời kết bạn kèm link để kiểm)'],
  ['Ngày', 'Nick', 'Việc', 'Số lượng', 'Nội dung (Nhật Ký SM)', 'Link kiểm chứng'],
  ...(proof.length ? proof : [['Chưa có']]),
];
const out = rows.map(r => { const x = r.slice(0, W); while (x.length < W) x.push(''); return x; });
while (out.length < 300) out.push(Array(W).fill(''));
data.push({ range: "'Report'!A5:I304", values: out.slice(0, 300) });
return [{ json: { data, n_days: byDay.length, n_proof: proof.length } }];
"""
nodes, c = [], {}
nodes += [sched("Mỗi 10 phút", "*/10 * * * *", [-900, 300], notes="Điền tab Report: dòng Thực tế (tháng này), bảng theo ngày, bảng bằng chứng 7 ngày."),
          gget("Đọc Nhật Ký SM", "\"'Nhật Ký SM'!A2:K8000\"", [-680, 300]),
          gget("Đọc tiêu đề Report", "\"'Report'!A1:I1\"", [-460, 300]),
          gget("Đọc Lịch SM", "\"'Lịch SM'!A2:J5000\"", [-460, 460]),
          gget("Đọc Join Group SM", "\"'Join Group SM'!A2:C500\"", [-240, 460]),
          gget("Đọc Add Friend", "\"'Add Friend'!A2:D2000\"", [-240, 300]),
          code("Tính số thực tế", prog_js, [-20, 300], notes="Chỉ ghi B3:E3 (theo tên cột dòng 1) và vùng A5:G304. Link bài = cột I Lịch SM theo mã Kxxx; link group = Join Group SM; link người = Add Friend."),
          gpost("Ghi tab Report", "/values:batchUpdate", "{ valueInputOption: 'USER_ENTERED', data: $json.data }", [200, 300])]
for a, b in [("Mỗi 10 phút", "Đọc Nhật Ký SM"), ("Đọc Nhật Ký SM", "Đọc tiêu đề Report"), ("Đọc tiêu đề Report", "Đọc Lịch SM"), ("Đọc Lịch SM", "Đọc Join Group SM"),
             ("Đọc Join Group SM", "Đọc Add Friend"), ("Đọc Add Friend", "Tính số thực tế"), ("Tính số thực tế", "Ghi tab Report")]:
    link(c, a, b)
save("L1-08-tien-do-realtime.json", "L1-08 Báo cáo tiến độ thời gian thực", nodes, c,
     "Tab Report: B3:E3 (Thực tế tháng này) + A5:G304 (theo ngày, bằng chứng 7 ngày). 10 phút/lần.")


# ---------------------------------------------------------------- L1-09 tạo file báo cáo (chạy tay 1 lần)
mk_body = {"properties": {"title": "SM – Tiến độ thời gian thực", "locale": "vi_VN", "timeZone": "Asia/Ho_Chi_Minh"},
           "sheets": [{"properties": {"title": t, "index": i, "gridProperties": {"frozenRowCount": 4, "rowCount": 80, "columnCount": 16}}}
                      for i, t in enumerate(["Hôm nay", "Tháng này", "Sự cố"])]}
fmt_js = r"""// Định dạng đơn giản: tiêu đề to + đậm, hàng tiêu đề cột đậm nền xám, độ rộng cột dễ đọc
const sh = $('Tạo file').first().json.sheets.map(s => s.properties);
const req = [];
const width = (id, a, b, px) => req.push({ updateDimensionProperties: { range: { sheetId: id, dimension: 'COLUMNS', startIndex: a, endIndex: b }, properties: { pixelSize: px }, fields: 'pixelSize' } });
for (const p of sh) {
  const cols = p.title === 'Sự cố' ? 4 : p.title === 'Hôm nay' ? 13 : 16;
  req.push({ repeatCell: { range: { sheetId: p.sheetId, startRowIndex: 0, endRowIndex: 1 }, cell: { userEnteredFormat: { textFormat: { bold: true, fontSize: 14 } } }, fields: 'userEnteredFormat.textFormat' } });
  req.push({ repeatCell: { range: { sheetId: p.sheetId, startRowIndex: 1, endRowIndex: 2 }, cell: { userEnteredFormat: { textFormat: { italic: true, foregroundColor: { red: 0.4, green: 0.4, blue: 0.4 } } } }, fields: 'userEnteredFormat.textFormat' } });
  req.push({ repeatCell: { range: { sheetId: p.sheetId, startRowIndex: 3, endRowIndex: 4, startColumnIndex: 0, endColumnIndex: cols },
    cell: { userEnteredFormat: { textFormat: { bold: true }, backgroundColor: { red: 0.9, green: 0.92, blue: 0.95 }, wrapStrategy: 'WRAP', verticalAlignment: 'MIDDLE', horizontalAlignment: 'CENTER' } },
    fields: 'userEnteredFormat(textFormat,backgroundColor,wrapStrategy,verticalAlignment,horizontalAlignment)' } });
  if (p.title !== 'Sự cố') {
    req.push({ repeatCell: { range: { sheetId: p.sheetId, startRowIndex: 4, endRowIndex: 13, startColumnIndex: 2, endColumnIndex: cols }, cell: { userEnteredFormat: { horizontalAlignment: 'CENTER' } }, fields: 'userEnteredFormat.horizontalAlignment' } });
    req.push({ repeatCell: { range: { sheetId: p.sheetId, startRowIndex: 12, endRowIndex: 13, startColumnIndex: 0, endColumnIndex: cols }, cell: { userEnteredFormat: { textFormat: { bold: true }, backgroundColor: { red: 0.96, green: 0.96, blue: 0.96 } } }, fields: 'userEnteredFormat(textFormat,backgroundColor)' } });
    width(p.sheetId, 0, 1, 70); width(p.sheetId, 1, 2, 190); width(p.sheetId, 2, cols, 95);
    if (p.title === 'Hôm nay') width(p.sheetId, 12, 13, 200);
  } else { width(p.sheetId, 0, 1, 95); width(p.sheetId, 1, 2, 70); width(p.sheetId, 2, 3, 150); width(p.sheetId, 3, 4, 700); }
}
return [{ json: { id: $('Tạo file').first().json.spreadsheetId, url: $('Tạo file').first().json.spreadsheetUrl, requests: req } }];"""
nodes, c = [], {}
nodes += [sched("Chỉ chạy tay", "0 0 1 1 *", [-900, 300], notes="Chạy 1 lần bằng CLI để tạo file báo cáo; workflow để TẮT."),
          node("Tạo file", "n8n-nodes-base.httpRequest", 4.2, {
              "method": "POST", "url": "https://sheets.googleapis.com/v4/spreadsheets",
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
              "sendBody": True, "specifyBody": "json", "jsonBody": json.dumps(mk_body, ensure_ascii=False), "options": {}}, [-680, 300]),
          code("Định dạng", fmt_js, [-460, 300]),
          node("Áp định dạng", "n8n-nodes-base.httpRequest", 4.2, {
              "method": "POST", "url": "=https://sheets.googleapis.com/v4/spreadsheets/{{ $json.id }}:batchUpdate",
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
              "sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify({ requests: $json.requests }) }}", "options": {}}, [-240, 300]),
          node("Ai có link đều xem được", "n8n-nodes-base.httpRequest", 4.2, {
              "method": "POST", "url": "=https://www.googleapis.com/drive/v3/files/{{ $('Định dạng').first().json.id }}/permissions",
              "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
              "sendBody": True, "specifyBody": "json", "jsonBody": "{\"role\": \"reader\", \"type\": \"anyone\"}", "options": {}}, [-20, 300],
              notes="Giống sheet chính: ai có link đều xem được (không sửa).")]
for a, b in [("Chỉ chạy tay", "Tạo file"), ("Tạo file", "Định dạng"), ("Định dạng", "Áp định dạng"), ("Áp định dạng", "Ai có link đều xem được")]:
    link(c, a, b)
save("L1-09-tao-file-tien-do.json", "L1-09 Tạo file báo cáo tiến độ (chạy 1 lần)", nodes, c, "Đã chạy thì không chạy lại (sẽ tạo file mới).")

print("\n".join(sorted(p.name for p in OUT.glob("*.json"))))
