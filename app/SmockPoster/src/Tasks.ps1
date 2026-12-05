# Logic tác vụ: hàng đợi bài đăng, gói bài, danh sách group, nhịp chia sẻ, khoá khi Facebook chặn.
$script:PhaseSize = 5          # số group mỗi đợt
$script:MaxPerPost = 10        # tối đa 2 đợt cho 1 bài
$script:PauseBase = 180        # nghỉ giữa 2 đợt: 3 phút ± 33 giây
$script:PauseJitter = 33

function Get-Queue([string]$DataDir = (Get-DefaultDataDir)) {
    $j = Read-Json (Join-Path $DataDir 'queue.json')
    @($j | ForEach-Object { $_ } | Where-Object { $_ -and $_.Id })
}
function Save-Queue($Items, [string]$DataDir = (Get-DefaultDataDir)) { Save-Json (Join-Path $DataDir 'queue.json') @($Items) }

function Read-PostPackage([string]$Folder) {
    if (-not (Test-Path -LiteralPath $Folder -PathType Container)) { throw "Không thấy thư mục gói bài: $Folder" }
    $remakeCap = Join-Path $Folder 'caption-remake.txt'
    $cap = if (Test-Path -LiteralPath $remakeCap) { $remakeCap } else { Join-Path $Folder 'caption.txt' }
    if (-not (Test-Path -LiteralPath $cap)) { throw "Thư mục không có caption-remake.txt hoặc caption.txt: $Folder" }
    $imgDir = Join-Path $Folder 'remake'
    if (-not (Test-Path -LiteralPath $imgDir)) { $imgDir = $Folder }
    $images = @(Get-ChildItem -LiteralPath $imgDir -File | Where-Object { $_.Extension -match '^\.(jpe?g|png|webp)$' } | Sort-Object Name | ForEach-Object FullName)
    [pscustomobject]@{
        Caption = ([IO.File]::ReadAllText($cap, [Text.Encoding]::UTF8)).Trim()
        Images = $images; ImageDir = $imgDir
        IsRemake = ($cap -eq $remakeCap) -and ($imgDir -ne $Folder)
    }
}

function New-QueueItem([string]$ProfileKey, [string]$Folder, [datetime]$When = (Get-Date)) {
    $null = Read-PostPackage $Folder
    $rv = Read-Json (Join-Path $Folder 'duyet.json')
    if ($rv -and $rv.Status -ne 'Đã duyệt') { throw "Bài $(Split-Path $Folder -Leaf) chưa được duyệt ($($rv.Status))." }
    [pscustomobject]@{
        Id = [guid]::NewGuid().ToString('N').Substring(0, 8)
        ProfileKey = $ProfileKey; Folder = $Folder; Code = (Split-Path $Folder -Leaf)
        When = $When.ToString('yyyy-MM-dd HH:mm'); Status = 'Chờ đăng'; PostUrl = ''; Shared = @()
    }
}

function Set-WallPosted($Item, [string]$PostUrl) {
    if ($PostUrl -notmatch '^https://([\w-]+\.)*facebook\.com/\S+$') { throw 'Dán link bài Facebook (https://…facebook.com/…) trước khi đánh dấu đã đăng.' }
    $Item.PostUrl = $PostUrl.Trim(); $Item.Status = 'Đã đăng tường'
}

# ---- Danh sách group theo hồ sơ ----
function Get-Groups([string]$ProfileKey, [string]$DataDir = (Get-DefaultDataDir)) {
    $j = Read-Json (Join-Path $DataDir 'groups.json')
    if (-not $j -or -not $j.PSObject.Properties[$ProfileKey]) { return @() }
    @($j.$ProfileKey | ForEach-Object { $_ } | Where-Object { $_.Url })
}
function Save-Groups([string]$ProfileKey, $Groups, [string]$DataDir = (Get-DefaultDataDir)) {
    $h = @{}; $j = Read-Json (Join-Path $DataDir 'groups.json')
    if ($j) { foreach ($p in $j.PSObject.Properties) { $h[$p.Name] = @($p.Value) } }
    $h[$ProfileKey] = @($Groups)
    Save-Json (Join-Path $DataDir 'groups.json') $h
}
# Mỗi dòng: "Tên group | link" hoặc chỉ link
function ConvertFrom-GroupText([string]$Text) {
    $seen = @{}
    foreach ($line in ($Text -split "`r?`n")) {
        $m = [regex]::Match($line, 'https://(?:[\w-]+\.)*facebook\.com/groups/[^\s|/?#]+')
        if (-not $m.Success -or $seen[$m.Value]) { continue }
        $seen[$m.Value] = $true
        $name = ($line.Substring(0, $m.Index) -replace '[|\t]+\s*$', '').Trim()
        if (-not $name) { $name = ($m.Value -split '/')[-1] }
        [pscustomobject]@{ Name = $name; Url = $m.Value + '/' }
    }
}
# Lấy group "đã join" của nick SMxx từ tab Join Group SM (đọc công khai, không đăng nhập)
function Get-SheetGroups([string]$Nick, [string]$SheetId) {
    $cols = @{ SM01 = 3; SM02 = 4; SM03 = 5; SM04 = 8; SM05 = 9; SM06 = 10; SM07 = 11; SM08 = 12 }
    if (-not $cols.ContainsKey($Nick)) { throw "Tên hiển thị phải bắt đầu bằng SM01…SM08 để lấy group từ sheet (đang là '$Nick')." }
    $u = "https://docs.google.com/spreadsheets/d/$SheetId/gviz/tq?tqx=out:csv&headers=0&sheet=" + [uri]::EscapeDataString('Join Group SM') + '&range=A2:M500'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $bytes = (Invoke-WebRequest $u -UseBasicParsing -TimeoutSec 30).RawContentStream.ToArray()
    $rows = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Csv -Header (0..12 | ForEach-Object { "c$_" })
    foreach ($r in $rows) {
        if ($r."c$($cols[$Nick])" -notmatch 'đã join' -or $r.c6 -match '^Loại') { continue }
        $g = @(ConvertFrom-GroupText "$($r.c1) | $($r.c2)")
        if ($g.Count) { $g[0] }
    }
}

# ---- Khoá chia sẻ trong ngày khi Facebook chặn / cảnh báo ----
function Set-ShareBlocked([string]$ProfileKey, [string]$DataDir = (Get-DefaultDataDir), [datetime]$Now = (Get-Date)) {
    $h = @{}; $j = Read-Json (Join-Path $DataDir 'blocked.json')
    if ($j) { foreach ($p in $j.PSObject.Properties) { $h[$p.Name] = $p.Value } }
    $h[$ProfileKey] = $Now.ToString('yyyy-MM-dd')
    Save-Json (Join-Path $DataDir 'blocked.json') $h
}
function Test-ShareBlocked([string]$ProfileKey, [string]$DataDir = (Get-DefaultDataDir), [datetime]$Now = (Get-Date)) {
    $j = Read-Json (Join-Path $DataDir 'blocked.json')
    [bool]($j -and $j.PSObject.Properties[$ProfileKey] -and $j.$ProfileKey -eq $Now.ToString('yyyy-MM-dd'))
}

# Trạng thái chia sẻ của 1 bài: được chia sẻ tiếp không, đợt mấy, còn phải nghỉ bao lâu
function Get-ShareState($Item, [datetime]$Now = (Get-Date), [string]$DataDir = (Get-DefaultDataDir)) {
    $done = @($Item.Shared).Count
    $wait = 0
    if ($Item.PSObject.Properties['ResumeAt'] -and $Item.ResumeAt) { $wait = [Math]::Max(0, [int][Math]::Ceiling(([datetime]$Item.ResumeAt - $Now).TotalSeconds)) }
    $why = ''
    if (Test-ShareBlocked $Item.ProfileKey $DataDir $Now) { $why = 'Hồ sơ đã bị đánh dấu Facebook chặn hôm nay.' }
    elseif (-not $Item.PostUrl) { $why = 'Chưa có link bài tường.' }
    elseif ($done -ge $script:MaxPerPost) { $why = "Bài đã chia sẻ đủ $($script:MaxPerPost) group." }
    elseif ($wait -gt 0) { $why = "Đang nghỉ giữa 2 đợt: còn $wait giây." }
    [pscustomobject]@{ Done = $done; Wait = $wait; Phase = [Math]::Min(2, [int][Math]::Floor($done / $script:PhaseSize) + 1); CanShare = -not $why; Reason = $why }
}

function Add-SharedGroup($Item, [string]$GroupUrl, [datetime]$Now = (Get-Date), [string]$DataDir = (Get-DefaultDataDir)) {
    $st = Get-ShareState $Item $Now $DataDir
    if (-not $st.CanShare) { throw $st.Reason }
    if (@($Item.Shared) -contains $GroupUrl) { throw 'Group này đã được chia sẻ cho bài này.' }
    $Item.Shared = @(@($Item.Shared) + $GroupUrl)
    $n = $Item.Shared.Count
    if ($n -eq $script:PhaseSize) {
        $sec = $script:PauseBase + (Get-Random -Minimum (-$script:PauseJitter) -Maximum ($script:PauseJitter + 1))
        $Item | Add-Member -NotePropertyName ResumeAt -NotePropertyValue $Now.AddSeconds($sec).ToString('o') -Force
    }
    $Item.Status = if ($n -ge $script:MaxPerPost) { 'Xong' } else { "Đã chia sẻ $n" }
}

# Ghi Nhật Ký SM qua tool có sẵn của dự án (chỉ khi app nằm trong thư mục dự án). Trả chuỗi kết quả.
function Write-SmockLog([string]$AppDir, [string]$Nick, [string]$Place, [string]$Content, [int]$Count, [string]$Url = '', [string]$Status = 'Xong', [int]$LichRow = 0, [string]$Kind = 'Đăng bài') {
    $tool = Join-Path (Get-ProjectRoot $AppDir) 'tools\ghi-log-webhook.ps1'
    if ($Nick -notmatch '^SM0[1-8]$') { return 'Không ghi nhật ký: tên hiển thị không bắt đầu bằng SMxx.' }
    if (-not (Test-Path -LiteralPath $tool)) { return 'Không ghi nhật ký: không thấy tools\ghi-log-webhook.ps1.' }
    $p = @{}; if ($Url) { $p.Url = $Url; $p.CheDo = 'Công khai' }; if ($LichRow -gt 0) { $p.LichRow = $LichRow }
    (& $tool $Nick $Kind $Place $Content $Status $Count @p) -join ' '
}
