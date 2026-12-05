# Quản lý hồ sơ Chrome. Chỉ ĐỌC "Local State" và kiểm thư mục hồ sơ; không ghi gì vào dữ liệu Chrome.
$script:AppName = 'SmockPoster'

function Get-DefaultUserDataDir { Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data' }
function Get-DefaultDataDir { Join-Path $env:LOCALAPPDATA $script:AppName }

# Thư mục dự án (anh-dang-bai, tools, thiet-ke): ghi trong project-root.txt cạnh app; không có thì là 2 cấp phía trên app
function Get-ProjectRoot([string]$AppDir) {
    $f = Join-Path $AppDir 'project-root.txt'
    if (Test-Path -LiteralPath $f) { $p = ([IO.File]::ReadAllText($f)).Trim(); if ($p -and (Test-Path -LiteralPath $p)) { return $p } }
    [IO.Path]::GetFullPath((Join-Path $AppDir '..\..'))
}

function Read-TextShared([string]$Path) {
    # Chrome có thể đang mở file → mở với FileShare ReadWrite
    $fs = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]'ReadWrite,Delete')
    try { (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd() } finally { $fs.Dispose() }
}

function ConvertFrom-JsonLoose([string]$Text) {
    # ConvertFrom-Json của PS 5.1 hỏng với một số khoá trong Local State → dùng JavaScriptSerializer (trả Dictionary)
    Add-Type -AssemblyName System.Web.Extensions
    $s = New-Object System.Web.Script.Serialization.JavaScriptSerializer
    $s.MaxJsonLength = [int]::MaxValue
    $s.DeserializeObject($Text)
}

function Save-Json([string]$Path, $Object) {
    $dir = Split-Path $Path
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force $dir | Out-Null }
    $tmp = "$Path.tmp"
    [IO.File]::WriteAllText($tmp, (ConvertTo-Json -InputObject $Object -Depth 8), (New-Object Text.UTF8Encoding $false))
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

function Read-Json([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    try { (Read-TextShared $Path) | ConvertFrom-Json } catch {
        # file hỏng: giữ bản hỏng lại để không mất dữ liệu
        Copy-Item -LiteralPath $Path "$Path.hong" -Force; $null
    }
}

function Get-CustomNames([string]$DataDir = (Get-DefaultDataDir)) {
    $h = @{}
    $j = Read-Json (Join-Path $DataDir 'profiles.json')
    if ($j) { foreach ($p in $j.PSObject.Properties) { $h[$p.Name] = [string]$p.Value } }
    $h
}

function Set-CustomName([string]$Key, [string]$Name, [string]$DataDir = (Get-DefaultDataDir)) {
    $h = Get-CustomNames $DataDir
    if ([string]::IsNullOrWhiteSpace($Name)) { $h.Remove($Key) } else { $h[$Key] = $Name.Trim() }
    Save-Json (Join-Path $DataDir 'profiles.json') $h
}

# ---- QUY TẮC LOẠI DUY NHẤT: tên gốc hoặc tên tuỳ chỉnh chứa "die" (không phân biệt hoa thường) ----
function Test-DieName([string[]]$Names) {
    foreach ($n in $Names) { if ($n -and $n.IndexOf('die', [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $true } }
    $false
}

# Danh sách đã lọc. Mọi nơi (danh sách, chọn ngẫu nhiên, kiểm trước khi chạy) đều phải đi qua hàm này.
function Get-ChromeProfiles([string]$UserDataDir = (Get-DefaultUserDataDir), [string]$DataDir = (Get-DefaultDataDir)) {
    $state = Join-Path $UserDataDir 'Local State'
    if (-not (Test-Path -LiteralPath $state)) { throw "Không tìm thấy file Local State: $state" }
    $json = ConvertFrom-JsonLoose (Read-TextShared $state)
    $cache = $null
    if ($json -and $json['profile']) { $cache = $json['profile']['info_cache'] }
    if (-not $cache) { return @() }
    $custom = Get-CustomNames $DataDir
    $list = @()
    foreach ($key in @($cache.Keys)) {
        if ($key -in @('Guest Profile', 'System Profile') -or $key -match '[\\/]|^\.') { continue }
        if (-not (Test-Path -LiteralPath (Join-Path $UserDataDir $key) -PathType Container)) { continue }
        $orig = [string]$cache[$key]['name']; if (-not $orig) { $orig = $key }
        $name = if ($custom.ContainsKey($key)) { $custom[$key] } else { $orig }
        if (Test-DieName @($orig, $name)) { continue }
        $list += [pscustomobject]@{ Key = $key; ChromeName = $orig; Name = $name; Display = $name }
    }
    foreach ($g in ($list | Group-Object { $_.Name.ToLowerInvariant() })) {
        if ($g.Count -gt 1) { foreach ($p in $g.Group) { $p.Display = "$($p.Name) [$($p.Key)]" } }
    }
    @($list | Sort-Object Name, Key)
}

# Kiểm ngay trước khi chạy tác vụ: quét lại từ đĩa, trả hồ sơ nếu còn hợp lệ, ngược lại $null
function Resolve-UsableProfile([string]$Key, [string]$UserDataDir = (Get-DefaultUserDataDir), [string]$DataDir = (Get-DefaultDataDir)) {
    Get-ChromeProfiles $UserDataDir $DataDir | Where-Object { $_.Key -ceq $Key } | Select-Object -First 1
}

function Get-ChromePath {
    foreach ($root in 'HKCU:', 'HKLM:') {
        $k = "$root\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
        if (Test-Path $k) { $p = (Get-ItemProperty $k).'(default)'; if ($p -and (Test-Path -LiteralPath $p)) { return $p } }
    }
    foreach ($b in $env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA) {
        if ($b) { $p = Join-Path $b 'Google\Chrome\Application\chrome.exe'; if (Test-Path -LiteralPath $p) { return $p } }
    }
    $null
}

function Open-InProfile([string]$Key, [string]$Url) {
    if (-not (Resolve-UsableProfile $Key)) { throw "Hồ sơ '$Key' không còn hợp lệ (đã mất, đổi tên có 'die'…). Hãy bấm Quét hồ sơ." }
    if ($Url -notmatch '^https://([\w-]+\.)*facebook\.com(/|$)') { throw "Chỉ mở link https của facebook.com: $Url" }
    $chrome = Get-ChromePath; if (-not $chrome) { throw 'Không tìm thấy chrome.exe' }
    Start-Process -FilePath $chrome -ArgumentList "--profile-directory=`"$Key`"", "`"$($Url -replace '"','%22')`""
}
