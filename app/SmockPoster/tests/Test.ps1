# Kiểm thử với thư mục Chrome giả trong %TEMP%; không đụng dữ liệu Chrome thật.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
. "$root\src\Profiles.ps1"; . "$root\src\Tasks.ps1"
$pass = 0; $fail = 0
function Ok($c, $m) { if ($c) { $script:pass++; "  OK   $m" } else { $script:fail++; "  FAIL $m" } }
function Throws([scriptblock]$b) { try { & $b | Out-Null; $false } catch { $true } }

$t = Join-Path $env:TEMP ("smockposter-test-" + [guid]::NewGuid().ToString('N')); $ud = "$t\User Data"; $dd = "$t\data"
New-Item -ItemType Directory -Force $ud | Out-Null
function Set-State($map, [string[]]$missing = @()) {
    $parts = foreach ($k in $map.Keys) { '"{0}":{{"name":"{1}"}}' -f $k, $map[$k]; if ($missing -notcontains $k) { New-Item -ItemType Directory -Force "$ud\$k" | Out-Null } }
    [IO.File]::WriteAllText("$ud\Local State", '{"profile":{"info_cache":{' + ($parts -join ',') + '}},"x":{"":1}}', (New-Object Text.UTF8Encoding $false))
}
$m = [ordered]@{ 'Default' = 'SM01'; 'Profile 1' = 'Trùng tên'; 'Profile 2' = 'trùng tên'; 'Profile 3' = 'Đã mất'; 'Profile 4' = 'Trang die'
    'Profile 5' = 'VIA-DIE'; 'Profile 6' = 'xDiEx'; 'Profile 7' = 'dIe'; 'Profile 8' = 'd i e'; 'Guest Profile' = 'Guest'; 'System Profile' = 'Sys' }
Set-State $m @('Profile 3')
$p = Get-ChromeProfiles $ud $dd; $keys = @($p.Key)
Ok ($keys -contains 'Default' -and $keys -contains 'Profile 8' -and $keys.Count -eq 4) "lọc đúng: $($keys -join ', ')"
Ok ($keys -notcontains 'Profile 3') 'bỏ hồ sơ đã mất thư mục'
Ok (-not ($keys | Where-Object { $_ -in 'Profile 4', 'Profile 5', 'Profile 6', 'Profile 7' })) 'loại die ở mọi vị trí, mọi cách viết hoa thường'
Ok ($keys -notcontains 'Guest Profile' -and $keys -notcontains 'System Profile') 'bỏ Guest và System'
$dup = @($p | Where-Object { $_.Key -in 'Profile 1', 'Profile 2' })
Ok ($dup[0].Display -match '\[Profile' -and $dup[1].Display -match '\[Profile') 'trùng tên → hiện thêm tên thư mục'
$m['Profile 9'] = 'Hồ sơ mới'; Set-State $m @('Profile 3')
Ok (@((Get-ChromeProfiles $ud $dd).Key) -contains 'Profile 9') 'hồ sơ mới xuất hiện sau khi quét lại'
$before = (Get-FileHash "$ud\Local State").Hash
Set-CustomName 'Default' 'SM01 chính' $dd
Ok ((Resolve-UsableProfile 'Default' $ud $dd).Name -eq 'SM01 chính') 'tên tuỳ chỉnh đọc lại từ profiles.json (như sau khi đóng mở app)'
$child = powershell -NoProfile -Command ". '$root\src\Profiles.ps1'; (Get-ChromeProfiles '$ud' '$dd' | Where-Object Key -eq 'Default').Name.Length"
Ok ([int]$child -eq 'SM01 chính'.Length) 'tiến trình mới vẫn thấy tên tuỳ chỉnh'
Set-CustomName 'Profile 9' 'nick DiE rồi' $dd
Ok (-not (Resolve-UsableProfile 'Profile 9' $ud $dd)) 'tên tuỳ chỉnh có die → bị loại, kể cả ở bước kiểm trước khi chạy'
Set-CustomName 'Profile 4' 'Tên sạch' $dd
Ok (-not (Resolve-UsableProfile 'Profile 4' $ud $dd)) 'tên Chrome gốc có die → đổi tên vẫn bị loại'
Ok ($before -eq (Get-FileHash "$ud\Local State").Hash) 'không ghi vào Local State'
Remove-Item "$ud\Default" -Recurse -Force
Ok (-not (Resolve-UsableProfile 'Default' $ud $dd)) 'hồ sơ mất thư mục sau khi quét → chặn ngay trước khi chạy'

"Hàng đợi và chia sẻ"
$pk = "$t\K999"; New-Item -ItemType Directory -Force "$pk\remake" | Out-Null
Set-Content "$pk\caption.txt" 'goc' -Encoding utf8; Set-Content "$pk\caption-remake.txt" 'ban moi' -Encoding utf8; Set-Content "$pk\remake\01.jpg" 'x'
$r = Read-PostPackage $pk
Ok ($r.IsRemake -and $r.Caption -eq 'ban moi' -and $r.Images.Count -eq 1) 'gói bài ưu tiên bản remake'
$it = New-QueueItem 'Profile 1' $pk
Ok (Throws { Set-WallPosted $it 'https://evil.com/x' }) 'chỉ nhận link facebook.com'
Set-WallPosted $it 'https://www.facebook.com/x/posts/1'
Save-Queue @($it) $dd; $it = (Get-Queue $dd)[0]
Ok ($it.Status -eq 'Đã đăng tường' -and @($it.Shared).Count -eq 0) 'lưu và đọc lại hàng đợi'
$now = Get-Date
1..5 | ForEach-Object { Add-SharedGroup $it "https://www.facebook.com/groups/$_/" $now $dd }
$s = Get-ShareState $it $now $dd
Ok (-not $s.CanShare -and $s.Wait -ge 147 -and $s.Wait -le 213) "sau 5 group phải nghỉ 3 phút ± 33 giây (còn $($s.Wait)s)"
$later = $now.AddSeconds(214)
6..10 | ForEach-Object { Add-SharedGroup $it "https://www.facebook.com/groups/$_/" $later $dd }
Ok ($it.Status -eq 'Xong' -and (Throws { Add-SharedGroup $it 'https://www.facebook.com/groups/11/' $later $dd })) 'tối đa 10 group mỗi bài'
$it2 = New-QueueItem 'Profile 2' $pk; Set-WallPosted $it2 'https://www.facebook.com/x/posts/2'
Set-ShareBlocked 'Profile 2' $dd
Ok (-not (Get-ShareState $it2 (Get-Date) $dd).CanShare -and (Get-ShareState $it2 (Get-Date).AddDays(1) $dd).CanShare) 'Facebook chặn → khoá hết ngày'
$g = @(ConvertFrom-GroupText "Smocks | https://www.facebook.com/groups/123/?ref=1`nhttps://web.facebook.com/groups/abc`nrác`nSmocks 2 | https://www.facebook.com/groups/123")
Ok ($g.Count -eq 2 -and $g[0].Name -eq 'Smocks' -and $g[1].Name -eq 'abc') 'đọc danh sách group dán vào, bỏ trùng'
Save-Groups 'Profile 1' $g $dd
Ok (@(Get-Groups 'Profile 1' $dd).Count -eq 2) 'lưu group theo hồ sơ'

Remove-Item $t -Recurse -Force
"$pass đạt, $fail lỗi"
if ($fail) { exit 1 }
