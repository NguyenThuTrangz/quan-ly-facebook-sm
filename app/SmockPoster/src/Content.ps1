# Kho bài viết: tạo gói (ảnh KE Studio), gửi Copilot viết caption, nhận kết quả, duyệt; đồng bộ lịch n8n.
$script:WA = '+84 855 555 490'
$script:Footer = @(
    '—————————', '📲 Contact us for wholesale & custom production:', "WhatsApp / Phone: $script:WA", "👉 https://wa.me/$($script:WA -replace '\D','')",
    '—————————', '🌐 Website: https://k-embroidery.com', '💌 Instagram: k_embroidery_smockedclothing', '📍 Facebook: K-Embroidery Factory') -join "`n"

function Get-ProjectPaths([string]$AppDir) {
    $root = [IO.Path]::GetFullPath((Join-Path $AppDir '..\..'))
    [pscustomobject]@{
        Root = $root; Packs = Join-Path $root 'anh-dang-bai'
        Remake = Join-Path $root 'tools\ke-studio-remake.mjs'; Cover = Join-Path $root 'thiet-ke\anh-bia\tao_anh_bia.py'
        Copilot = 'C:\smock-level2-copilot'
    }
}

function Get-Review([string]$Folder) { Read-Json (Join-Path $Folder 'duyet.json') }
function Save-Review([string]$Folder, $Review) {
    $Review.Updated = (Get-Date).ToString('yyyy-MM-dd HH:mm'); Save-Json (Join-Path $Folder 'duyet.json') $Review
}
function New-Review([string]$Nick = '', [int]$LichRow = 0) {
    [pscustomobject]@{ Status = 'Chờ caption'; TaskId = ''; Variants = @(); Nick = $Nick; LichRow = $LichRow; Updated = '' }
}
function Get-Packages([string]$PacksDir) {
    if (-not (Test-Path -LiteralPath $PacksDir)) { return @() }
    @(Get-ChildItem -LiteralPath $PacksDir -Directory | ForEach-Object {
        $r = Get-Review $_.FullName
        if ($r) {
            $status = $r.Status
            if ($status -notin 'Đã duyệt', 'Bỏ' -and -not @(Get-PackageImages $_.FullName).Count) { $status = 'Chờ ảnh' }
            [pscustomobject]@{ Code = $_.Name; Folder = $_.FullName; Status = $status; Nick = $r.Nick; Review = $r }
        }
    } | Sort-Object Code -Descending)
}
function Get-PackageImages([string]$Folder) {
    $d = Join-Path $Folder 'remake'
    if (-not (Test-Path -LiteralPath $d)) { return @() }
    @(Get-ChildItem -LiteralPath $d -File | Where-Object { $_.Extension -match '^\.(jpe?g|png|webp)$' } | Sort-Object Name | ForEach-Object FullName)
}

# Tạo gói mới từ thư mục ảnh gốc + caption nguồn
function New-Package([string]$PacksDir, [string]$SourceDir, [string]$SourceCaption) {
    $imgs = @(Get-ChildItem -LiteralPath $SourceDir -File | Where-Object { $_.Extension -match '^\.(jpe?g|png|webp|heic)$' } | Select-Object -First 12)
    if (-not $imgs.Count) { throw 'Thư mục nguồn không có ảnh.' }
    if ([string]::IsNullOrWhiteSpace($SourceCaption)) { throw 'Cần caption nguồn để Copilot viết lại.' }
    $base = 'A' + (Get-Date -Format 'MMdd'); $n = 1
    while (Test-Path (Join-Path $PacksDir "$base-$n")) { $n++ }
    $dir = Join-Path $PacksDir "$base-$n"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $imgs | Copy-Item -Destination $dir
    [IO.File]::WriteAllText((Join-Path $dir 'caption.txt'), $SourceCaption, (New-Object Text.UTF8Encoding $false))
    Save-Review $dir (New-Review)
    $dir
}

# Bỏ phần liên hệ khỏi caption nguồn trước khi gửi Copilot (repo cấp 2 không nhận số điện thoại / email)
function Remove-Contacts([string]$Text) {
    (($Text -split "`r?`n") | Where-Object { $_ -notmatch '(\+?\d[\d\s.\-]{8,}\d)|[\w.+-]+@[\w-]+\.\w+|wa\.me|https?://|WhatsApp|Instagram|Facebook:|\{\{MA_BAI\}\}|code K\d{3}' }) -join "`n"
}

# Ghép caption Copilot viết vào cấu trúc cố định (thân bài + khối liên hệ + hashtag)
function Format-Caption([string]$Variant) {
    $lines = ($Variant -replace '[^.!?\n]*\{\{MA_BAI\}\}[^.!?\n]*[.!?]?', '') -split "`r?`n"
    $tags = @($lines | Where-Object { $_ -match '^\s*(#\w+\s*)+$' })
    $body = (@($lines | Where-Object { $_ -notmatch '^\s*(#\w+\s*)+$' }) -join "`n").Trim()
    $body = $body -replace '\b30 (pieces|pcs)\b', '15 $1'
    $out = "$body`n`n$script:Footer"
    if ($tags.Count) { $out += "`n`n" + (($tags -join ' ').Trim()) } else { $out += "`n`n#KEmbroidery #SmockedClothing #WholesaleKidsClothing #CustomKidsClothing" }
    $out
}

function Get-NextTaskId([string]$Repo, [datetime]$Now = (Get-Date)) {
    $d = $Now.ToString('yyyyMMdd')
    $used = @(Get-ChildItem -Path "$Repo\inbox\captions", "$Repo\done", "$Repo\outbox\captions" -Filter "CAP-$d-*.json" -ErrorAction SilentlyContinue |
        ForEach-Object { if ($_.BaseName -match '-(\d{3})$') { [int]$Matches[1] } })
    $n = 500; while ($used -contains $n) { $n++ }   # 500+ dành cho app, n8n dùng số nhỏ
    'CAP-{0}-{1:000}' -f $d, $n
}

# Viết file việc vào inbox repo cấp 2 (chưa chạy git)
function New-CaptionJob([string]$Folder, [string]$Repo) {
    if (-not (Test-Path -LiteralPath "$Repo\inbox")) { throw "Không thấy repo Copilot: $Repo" }
    $src = Join-Path $Folder 'caption.txt'
    if (-not (Test-Path -LiteralPath $src)) { throw 'Gói không có caption.txt (caption nguồn).' }
    $r = Get-Review $Folder; if (-not $r) { $r = New-Review }
    $id = Get-NextTaskId $Repo
    $job = [ordered]@{ task_id = $id; kind = 'caption'; sheet_row = 2; source_code = (Split-Path $Folder -Leaf)
        source_caption = (Remove-Contacts ([IO.File]::ReadAllText($src, [Text.Encoding]::UTF8))).Trim(); type = 'wall'; image_link = ''; variants = 3 }
    New-Item -ItemType Directory -Force "$Repo\inbox\captions" | Out-Null
    [IO.File]::WriteAllText("$Repo\inbox\captions\$id.json", (ConvertTo-Json $job), (New-Object Text.UTF8Encoding $false))
    $r.TaskId = $id; $r.Status = 'Đã gửi Copilot'; Save-Review $Folder $r
    $id
}

# Đọc kết quả Copilot (outbox, hoặc done nếu n8n đã chuyển). Trả $true nếu vừa nhận được.
function Receive-Caption([string]$Folder, [string]$Repo) {
    $r = Get-Review $Folder
    if (-not $r -or -not $r.TaskId -or $r.Status -ne 'Đã gửi Copilot') { return $false }
    foreach ($p in "$Repo\outbox\captions\$($r.TaskId).json", "$Repo\done\$($r.TaskId).json") {
        if (-not (Test-Path -LiteralPath $p)) { continue }
        $o = Read-Json $p
        if (-not $o -or $o.source_code -ne (Split-Path $Folder -Leaf)) { continue }
        $r.Variants = @($o.variants | ForEach-Object { Format-Caption $_.caption })
        $r.Status = 'Chờ duyệt'; Save-Review $Folder $r
        return $true
    }
    $false
}

function Approve-Package([string]$Folder, [string]$Caption) {
    if (-not @(Get-PackageImages $Folder).Count) { throw 'Gói chưa có ảnh remake.' }
    if ([string]::IsNullOrWhiteSpace($Caption)) { throw 'Caption trống.' }
    if ($Caption -notmatch [regex]::Escape($script:WA)) { throw "Caption phải có số WhatsApp chung $script:WA." }
    if ($Caption -match '\{\{MA_BAI\}\}|\bK\d{3}\b') { throw 'Caption còn mã bài nội bộ (Kxxx / {{MA_BAI}}).' }
    [IO.File]::WriteAllText((Join-Path $Folder 'caption-remake.txt'), ($Caption -replace "`r`n", "`n"), (New-Object Text.UTF8Encoding $false))
    $r = Get-Review $Folder; if (-not $r) { $r = New-Review }
    $r.Status = 'Đã duyệt'; Save-Review $Folder $r
}
function Set-PackageStatus([string]$Folder, [string]$Status) { $r = Get-Review $Folder; $r.Status = $Status; Save-Review $Folder $r }

# Bỏ 1 ảnh khỏi bài (chuyển sang remake\bo, không xoá)
function Remove-PackageImage([string]$Path) {
    $bo = Join-Path (Split-Path $Path) 'bo'; New-Item -ItemType Directory -Force $bo | Out-Null
    Move-Item -LiteralPath $Path -Destination (Join-Path $bo (Split-Path $Path -Leaf)) -Force
}

# ---- Đồng bộ n8n: dòng "đăng tường Kxxx" từ hôm nay trong Lịch SM ----
function ConvertFrom-ScheduleRows($Rows, [datetime]$Today = (Get-Date)) {
    $t = $Today.ToString('yyyy-MM-dd'); $row = 0
    foreach ($r in $Rows) {
        $row++
        if ($r.A -lt $t -or $r.H -ne 'Chờ' -or $r.G -ne 'Có' -or $r.F -notmatch 'đăng tường.*?\b(K\d{3,})\b') { continue }
        [pscustomobject]@{ Row = $row; Date = $r.A; Time = $r.B; Nick = $r.C; Code = $Matches[1] }
    }
}
function Get-ScheduleFromSheet([string]$SheetId) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $u = "https://docs.google.com/spreadsheets/d/$SheetId/gviz/tq?tqx=out:csv&headers=0&sheet=" + [uri]::EscapeDataString('Lịch SM') + '&range=A1:H20000'
    $bytes = (Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 30).RawContentStream.ToArray()
    # range bắt đầu từ A1 nên chỉ số (1-based) = số dòng sheet
    [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Csv -Header A, B, C, D, E, F, G, H
}
# Gắn duyet.json cho gói n8n (L1-03) đã chuẩn bị. Trả số gói mới và danh sách mã chưa có gói.
function Sync-Schedule($Jobs, [string]$PacksDir) {
    $new = 0; $missing = @()
    foreach ($j in $Jobs) {
        $dir = Join-Path $PacksDir $j.Code
        if (-not (Test-Path -LiteralPath (Join-Path $dir 'caption.txt'))) { $missing += $j.Code; continue }
        $r = Get-Review $dir
        if (-not $r) { Save-Review $dir (New-Review $j.Nick $j.Row); $new++ }
        elseif ($r.LichRow -ne $j.Row) { $r.LichRow = $j.Row; $r.Nick = $j.Nick; Save-Review $dir $r }
    }
    [pscustomobject]@{ New = $new; Missing = $missing }
}
