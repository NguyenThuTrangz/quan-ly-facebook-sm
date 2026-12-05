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

"Edge và loại trừ hồ sơ"
$ed = "$t\Edge"; New-Item -ItemType Directory -Force "$ed\Default", "$ed\Profile 2", "$ud\Default" | Out-Null   # Default Chrome đã bị xoá ở test trên
[IO.File]::WriteAllText("$ed\Local State", '{"profile":{"info_cache":{"Default":{"name":"SM03"},"Profile 2":{"name":"edge DIE"}}}}', (New-Object Text.UTF8Encoding $false))
$e = @(Get-ChromeProfiles $ud $dd $ed)
$sm3 = $e | Where-Object { $_.Key -ceq 'edge:Default' }
Ok ($sm3 -and $sm3.Browser -eq 'Edge' -and $sm3.Name -eq 'SM03' -and $sm3.Display -match 'Edge$') 'quét được hồ sơ Edge, định danh riêng'
Ok (-not ($e | Where-Object { $_.Key -ceq 'edge:Profile 2' })) 'quy tắc die áp cho cả Edge'
Ok (@($e | Where-Object { $_.Dir -eq 'Default' }).Count -eq 2) 'Default của Chrome và Edge cùng tồn tại'
Set-ExcludedKeys @('edge:Default') $dd
Ok (-not (Resolve-UsableProfile 'edge:Default' $ud $dd $ed) -and (Resolve-UsableProfile 'Default' $ud $dd $ed)) 'loại trừ đúng hồ sơ, chặn cả bước kiểm trước khi chạy'
Ok ((@(Get-ChromeProfiles $ud $dd $ed -IncludeExcluded) | Where-Object { $_.Key -ceq 'edge:Default' }).Excluded) 'hộp thoại vẫn thấy hồ sơ đã loại để bật lại'
Set-ExcludedKeys @() $dd
Ok ([bool](Resolve-UsableProfile 'edge:Default' $ud $dd $ed)) 'bỏ loại trừ → dùng lại được'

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

"Kho bài viết"
. "$root\src\Content.ps1"; . "$root\src\ProfileKit.ps1"
$packs = "$t\packs"; $src = "$t\src"; $repo = "$t\copilot"; New-Item -ItemType Directory -Force $packs, $src, "$repo\inbox\captions", "$repo\outbox\captions", "$repo\done" | Out-Null
Set-Content "$src\a.jpg" 'x'
$dir = New-Package $packs $src "Little dress`nWhatsApp: +84 855 555 229`n👉 https://wa.me/84855555229`nMOQ 15"
Ok ((Get-Packages $packs)[0].Status -eq 'Chờ ảnh') 'gói mới chưa có ảnh remake → Chờ ảnh'
New-Item -ItemType Directory -Force "$dir\remake" | Out-Null; Set-Content "$dir\remake\01.jpg" 'x'; Set-Content "$dir\remake\02.jpg" 'y'
Ok (Throws { New-QueueItem 'Profile 1' $dir }) 'bài chưa duyệt không vào được luồng đăng'
$id = New-CaptionJob $dir $repo
$job = Read-Json "$repo\inbox\captions\$id.json"
Ok ($id -match '^CAP-\d{8}-5\d\d$' -and $job.type -eq 'wall' -and $job.source_caption -notmatch '\d{6}|wa\.me') 'việc gửi Copilot: đúng mã, không kèm số điện thoại / link'
Ok (-not (Receive-Caption $dir $repo)) 'chưa có kết quả thì không đổi trạng thái'
$v = "Title line`n`nBody text here.`n`n#A #B"
[IO.File]::WriteAllText("$repo\done\$id.json", (ConvertTo-Json @{ source_code = (Split-Path $dir -Leaf); variants = @(@{ angle = 'a'; caption = $v }, @{ angle = 'b'; caption = "$v DM us code {{MA_BAI}} now." }) } -Depth 4), (New-Object Text.UTF8Encoding $false))
Ok ((Receive-Caption $dir $repo) -and (Get-Review $dir).Status -eq 'Chờ duyệt') 'nhận kết quả (cả khi n8n đã chuyển sang done)'
$c = @((Get-Review $dir).Variants)[0]
Ok ($c -match '(?s)Body text.*wa\.me/84855555490.*#A #B$' -and @((Get-Review $dir).Variants)[1] -notmatch 'MA_BAI') 'caption ghép đúng cấu trúc: thân bài → liên hệ 490 → hashtag'
Ok (Throws { Approve-Package $dir 'khong co so' }) 'duyệt phải có số WhatsApp chung'
Ok (Throws { Approve-Package $dir "$c K123" }) 'duyệt chặn mã bài nội bộ'
Remove-PackageImage "$dir\remake\02.jpg"
Ok (@(Get-PackageImages $dir).Count -eq 1 -and (Test-Path "$dir\remake\bo\02.jpg")) 'bỏ ảnh: chuyển sang remake\bo, không xoá'
Approve-Package $dir $c
Ok ((New-QueueItem 'Profile 1' $dir).Status -eq 'Chờ đăng' -and (Read-PostPackage $dir).IsRemake) 'đã duyệt → vào luồng, dùng bản remake'
$today = [datetime]'2026-12-05'
$rows = @([pscustomobject]@{A='Ngày'}, [pscustomobject]@{A='2026-12-04';B='07:00';C='SM01';F='đăng tường K100';G='Có';H='Chờ'}, [pscustomobject]@{A='2026-12-05';B='07:00';C='SM03';F='đăng tường K200 (remake CG1)';G='Có';H='Chờ'}, [pscustomobject]@{A='2026-12-05';C='SM01';F='story tim';G='Có';H='Chờ'})
$j = @(ConvertFrom-ScheduleRows $rows $today)
Ok ($j.Count -eq 1 -and $j[0].Code -eq 'K200' -and $j[0].Row -eq 3) 'lịch n8n: lấy đúng bài tường từ hôm nay, đúng số dòng'
New-Item -ItemType Directory -Force "$packs\K200" | Out-Null; Set-Content "$packs\K200\caption.txt" 'x'
$s = Sync-Schedule $j $packs
Ok ($s.New -eq 1 -and (Get-Review "$packs\K200").LichRow -eq 3 -and (Sync-Schedule $j $packs).New -eq 0) 'đồng bộ gói n8n, chạy lại không tạo trùng'

"Chuẩn hoá profile"
$k = New-Kit 'Profile 1' 'SM05 Olivia'
Ok ($k.SmockName -eq 'Olivia' -and -not @(Test-Kit $k).Count -and $k.Bio.Length -le 101) 'mẫu tiểu sử ≤ 101 ký tự, đúng số chung'
$k.Bio = 'x' * 102; Ok (@(Test-Kit $k).Count) 'cảnh báo tiểu sử quá dài'
Set-KitStepDone $k 'avatar'; Save-Kits @($k) $dd
Ok ((Get-NextKitStep (Get-Kits $dd)[0]).Id -eq 'cover') 'lưu tiến độ từng bước'
Add-Type -AssemblyName System.Drawing
$bmp = New-Object Drawing.Bitmap 600, 600; $g2 = [Drawing.Graphics]::FromImage($bmp); $g2.Clear([Drawing.Color]::Pink); $av = "$t\avatar.png"; $bmp.Save($av); $bmp.Dispose()
$k.Avatar = $av
$cover = New-Cover $k (Join-Path (Get-ProjectRoot $root) 'thiet-ke\anh-bia\tao_anh_bia.py') "$t\covers"
$im = [Drawing.Image]::FromFile($cover); Ok ($im.Width -eq 1640 -and $im.Height -eq 624) 'tạo ảnh bìa theo khung có sẵn 1640x624'; $im.Dispose()

"Kết bạn"
. "$root\src\Friends.ps1"
$f = @(ConvertFrom-FriendText "Anna Boutique | kids shop owner, mail a@b.com +1 555 123 4567 | https://web.facebook.com/anna.shop?ref=1`nhttps://www.facebook.com/profile.php?id=100012345`nhttps://www.facebook.com/groups/123`nrác")
Ok ($f.Count -eq 2 -and $f[0].Url -eq 'https://www.facebook.com/anna.shop' -and $f[1].Url -match 'id=100012345$') 'đọc link trang cá nhân, bỏ link group'
Ok ($f[0].Note -notmatch '@|555') 'không lưu email / số điện thoại'
Ok (@(Add-Candidates $f @(ConvertFrom-FriendText 'https://facebook.com/anna.shop')).Count -eq 2) 'bỏ ứng viên trùng'
$repo2 = "$t\copilot2"; New-Item -ItemType Directory -Force "$repo2\inbox", "$repo2\outbox\friends", "$repo2\done" | Out-Null
$fid = New-FriendJob $f $repo2
$raw = [IO.File]::ReadAllText("$repo2\inbox\friends\$fid.json")
Ok ($raw -notmatch 'facebook\.com|@b\.com' -and $f[0].Status -eq 'Đang lọc') 'việc gửi Copilot không kèm link / thông tin liên hệ'
[IO.File]::WriteAllText("$repo2\outbox\friends\$fid.json", (ConvertTo-Json @{ task_id = $fid; kind = 'friends'; items = @(@{ id = $f[0].Id; keep = $true; score = 85; reason = 'shop' }) } -Depth 4), (New-Object Text.UTF8Encoding $false))
Ok ((Receive-FriendResults $f $repo2) -eq 1 -and $f[0].Status -eq 'Đề xuất') 'nhận kết quả lọc'
$many = @(ConvertFrom-FriendText ((1..5 | ForEach-Object { "https://www.facebook.com/user$_" }) -join "`n"))
$n0 = Get-Date '2026-12-05 08:00'
Set-FriendSent $many $many[0] 'Profile 1' $dd 'Đã gửi lời mời' $n0
Ok (Throws { Set-FriendSent $many $many[1] 'Profile 1' $dd 'Đã gửi lời mời' $n0.AddMinutes(5) }) 'cách nhau tối thiểu 20 phút'
Set-FriendSent $many $many[1] 'Profile 1' $dd 'Đã gửi lời mời' $n0.AddMinutes(21); Set-FriendSent $many $many[2] 'Profile 1' $dd 'Chỉ follow' $n0.AddMinutes(45)
Ok (Throws { Set-FriendSent $many $many[3] 'Profile 1' $dd 'Đã gửi lời mời' $n0.AddMinutes(90) }) 'tối đa 3 lời mời mỗi hồ sơ mỗi ngày'
Set-ShareBlocked 'friend:Profile 7' $dd $n0
Ok (-not (Get-FriendState $many 'Profile 7' $dd $n0).CanSend -and -not (Test-ShareBlocked 'Profile 7' $dd $n0)) 'FB chặn kết bạn → khoá riêng kết bạn'

Remove-Item $t -Recurse -Force
"$pass đạt, $fail lỗi"
if ($fail) { exit 1 }
