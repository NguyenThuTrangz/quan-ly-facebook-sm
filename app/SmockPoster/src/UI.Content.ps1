# Tab "Kho bài viết" (duyệt bài). Logic ở Content.ps1.
function Get-Pack { if ($ui.packs.SelectedRows.Count) { $f = $ui.packs.SelectedRows[0].Cells['Folder'].Value; $ui.packList | Where-Object { $_.Folder -eq $f } | Select-Object -First 1 } }
function Need-Pack { $p = Get-Pack; if (-not $p) { throw 'Chọn một bài trong kho.' }; $p }

function Update-Packages([string]$Select) {
    if (-not $Select) { $c = Get-Pack; if ($c) { $Select = $c.Folder } }
    $ui.packList = @(Get-Packages $ui.paths.Packs)
    $order = @{ 'Chờ duyệt' = 0; 'Đã gửi Copilot' = 1; 'Chờ caption' = 2; 'Chờ ảnh' = 3; 'Đã duyệt' = 4; 'Bỏ' = 5 }
    $ui.loading = $true; $ui.packs.Rows.Clear()
    foreach ($p in ($ui.packList | Sort-Object @{ e = { $order[$_.Status] } }, @{ e = 'Code'; Descending = $true })) { $null = $ui.packs.Rows.Add($p.Folder, $p.Code, $p.Nick, $p.Status) }
    $ui.packs.ClearSelection()
    foreach ($row in $ui.packs.Rows) { if ($row.Cells['Folder'].Value -eq $Select) { $row.Selected = $true } }
    if (-not $ui.packs.SelectedRows.Count -and $ui.packs.Rows.Count) { $ui.packs.Rows[0].Selected = $true }
    $ui.loading = $false; Update-Preview
}
function Update-Preview {
    foreach ($c in @($ui.thumbs.Controls)) { if ($c.Image) { $c.Image.Dispose() }; $c.Dispose() }
    $ui.thumbs.Controls.Clear(); $ui.variant.Items.Clear(); $ui.draft.Text = ''; $ui.thumbSel = $null
    $p = Get-Pack
    if (-not $p) { $ui.packInfo.Text = 'Kho trống. Bấm "Đồng bộ n8n" hoặc "Tạo bài mới".'; return }
    foreach ($f in (Get-PackageImages $p.Folder)) {
        $ms = New-Object IO.MemoryStream(, [IO.File]::ReadAllBytes($f))
        $pb = New-Object Windows.Forms.PictureBox; $pb.Size = '130,130'; $pb.SizeMode = 'Zoom'; $pb.Tag = $f; $pb.Cursor = 'Hand'; $pb.Padding = '3,3,3,3'
        try { $pb.Image = [Drawing.Image]::FromStream($ms) } catch { }
        $pb.Add_Click({ foreach ($c in $ui.thumbs.Controls) { $c.BackColor = [Drawing.Color]::Transparent }; $this.BackColor = [Drawing.Color]::Orange; $ui.thumbSel = $this.Tag })
        $pb.Add_DoubleClick({ Start-Process $this.Tag })
        $ui.thumbs.Controls.Add($pb)
    }
    $n = 1; foreach ($v in @($p.Review.Variants)) { $null = $ui.variant.Items.Add("Bản $n"); $n++ }
    $final = Join-Path $p.Folder 'caption-remake.txt'; $src = Join-Path $p.Folder 'caption.txt'
    if ($p.Status -eq 'Đã duyệt' -and (Test-Path -LiteralPath $final)) { $ui.draft.Text = [IO.File]::ReadAllText($final) -replace "`r?`n", "`r`n" }
    elseif ($ui.variant.Items.Count) { $ui.variant.SelectedIndex = 0 }
    elseif (Test-Path -LiteralPath $src) { $ui.draft.Text = [IO.File]::ReadAllText($src) -replace "`r?`n", "`r`n" }
    $hint = switch ($p.Status) { 'Chờ ảnh' { 'bấm "Tạo ảnh KE Studio".' } 'Chờ caption' { 'đang hiện caption NGUỒN; bấm "Gửi Copilot viết".' }
        'Đã gửi Copilot' { 'chờ Copilot, rồi bấm "Nhận kết quả".' } 'Chờ duyệt' { 'chọn bản, sửa, rồi bấm "Duyệt".' } default { '' } }
    $ui.packInfo.Text = "$($p.Code) · $($p.Nick) · $($p.Status) · $(@($ui.thumbs.Controls).Count) ảnh. $hint"
}

# Việc chạy lâu (KE Studio, Copilot) chạy nền; đồng hồ giao diện kiểm tra khi xong
function Start-Work([string]$Title, [string]$Exe, [string]$ArgLine, [string]$Select) {
    if ($ui.work) { throw "Đang chạy: $($ui.work.Title). Chờ xong đã." }
    $p = Start-Process -FilePath $Exe -ArgumentList $ArgLine -WindowStyle Hidden -PassThru
    $null = $p.Handle
    $ui.work = @{ Proc = $p; Title = $Title; Select = $Select }
    Show-Status "$Title … (chạy nền)"
}
function Watch-Work {
    if (-not $ui.work -or -not $ui.work.Proc.HasExited) { return }
    $w = $ui.work; $ui.work = $null
    $got = 0; foreach ($p in @(Get-Packages $ui.paths.Packs)) { if (Receive-Caption $p.Folder $ui.paths.Copilot) { $got++ } }
    Update-Packages $w.Select
    $got += Receive-FriendResults $ui.friends $ui.paths.Copilot; Save-FriendState
    if ($w.Proc.ExitCode -ne 0) { Show-Status "$($w.Title): lỗi (mã $($w.Proc.ExitCode))." $true } else { Show-Status "$($w.Title): xong. Nhận thêm $got kết quả." }
}

function Sync-All {
    $jobs = @(ConvertFrom-ScheduleRows (Get-ScheduleFromSheet $script:SheetId))
    $s = Sync-Schedule $jobs $ui.paths.Packs
    $got = 0; foreach ($p in @(Get-Packages $ui.paths.Packs)) { if (Receive-Caption $p.Folder $ui.paths.Copilot) { $got++ } }
    Update-Packages
    $m = "Đồng bộ: $($jobs.Count) bài tường trong lịch, $($s.New) gói mới, $got caption mới."
    if ($s.Missing.Count) { $m += " n8n chưa chuẩn bị gói: $($s.Missing -join ', ')." }
    Show-Status $m
}

# Gửi việc cho Copilot rồi chạy cấp 2
function Send-ToCopilot($Packs) {
    if ($ui.work) { throw "Đang chạy: $($ui.work.Title)." }
    if (-not $Packs.Count) { throw 'Không có bài nào đang "Chờ caption".' }
    $repo = $ui.paths.Copilot
    foreach ($p in $Packs) { $null = New-CaptionJob $p.Folder $repo }
    Start-CopilotRun "Copilot viết caption cho $($Packs.Count) bài" $Packs[0].Folder
    Update-Packages $Packs[0].Folder
}
# Đẩy inbox lên repo cấp 2 rồi chạy Copilot (chạy nền)
function Start-CopilotRun([string]$Title, [string]$Select) {
    $repo = $ui.paths.Copilot
    $cmd = "git -C '$repo' add inbox; git -C '$repo' commit -m 'inbox tu SmockPoster' -q; git -C '$repo' pull --rebase --autostash -q; git -C '$repo' push -q; & '$repo\scripts\run-level2.ps1'"
    Start-Work $Title 'powershell.exe' "-NoProfile -ExecutionPolicy Bypass -Command `"$cmd`"" $Select
}

function New-ContentTab {
    $tab = New-Object Windows.Forms.TabPage; $tab.Text = 'Kho bài viết (duyệt)'
    $rows = New-Rows @('auto', '100')
    $top = New-Bar
    $top.Controls.AddRange(@(
        (New-Button 'Đồng bộ n8n' { Sync-All }),
        (New-Button 'Tạo bài mới…' {
            $d = New-Object Windows.Forms.FolderBrowserDialog; $d.Description = 'Chọn thư mục ảnh GỐC của bài (kèm caption.txt nếu có)'; $d.SelectedPath = $ui.paths.Packs
            if ($d.ShowDialog() -ne 'OK') { return }
            $c = Join-Path $d.SelectedPath 'caption.txt'
            $text = if (Test-Path -LiteralPath $c) { [IO.File]::ReadAllText($c) } else { [Windows.Forms.Clipboard]::GetText() }
            if (-not $text) { throw 'Chép caption nguồn vào clipboard trước, hoặc đặt caption.txt trong thư mục.' }
            $dir = New-Package $ui.paths.Packs $d.SelectedPath $text
            Start-Work "Tạo ảnh KE Studio cho $(Split-Path $dir -Leaf)" 'node.exe' "`"$($ui.paths.Remake)`" `"$dir`" `"$dir\remake`"" $dir
            Update-Packages $dir }),
        (New-Button 'Gửi Copilot viết (tất cả bài chờ)' { Send-ToCopilot @($ui.packList | Where-Object { $_.Status -eq 'Chờ caption' }) }),
        (New-Button 'Nhận kết quả' { & git -C $ui.paths.Copilot pull --rebase --autostash -q 2>$null; $got = 0; foreach ($p in @($ui.packList)) { if (Receive-Caption $p.Folder $ui.paths.Copilot) { $got++ } }; Update-Packages; Show-Status "Nhận $got caption." })
    ))
    $rows.Controls.Add($top, 0, 0)

    $split = New-Object Windows.Forms.SplitContainer; $split.Dock = 'Fill'; $split.FixedPanel = 'Panel1'; $ui.contentSplit = $split
    $g = New-Object Windows.Forms.DataGridView; $ui.packs = $g
    $g.Dock = 'Fill'; $g.ReadOnly = $true; $g.AllowUserToAddRows = $false; $g.RowHeadersVisible = $false; $g.SelectionMode = 'FullRowSelect'; $g.MultiSelect = $false; $g.AutoSizeColumnsMode = 'Fill'; $g.BackgroundColor = [Drawing.Color]::White; $g.ColumnHeadersHeightSizeMode = 'AutoSize'
    foreach ($c in @(@('Folder', 'F', 1), @('Code', 'Bài', 30), @('Nick', 'Nick', 24), @('Status', 'Trạng thái', 46))) { $i = $g.Columns.Add($c[0], $c[1]); $g.Columns[$i].FillWeight = $c[2] }
    $g.Columns['Folder'].Visible = $false
    $g.Add_SelectionChanged({ if (-not $ui.loading) { Update-Preview } })
    $split.Panel1.Controls.Add($g)

    $r = New-Rows @('auto', '42', 'auto', '58', 'auto')
    $ui.packInfo = New-Label ''; $ui.packInfo.Dock = 'Fill'; $ui.packInfo.MaximumSize = '500,0'; $r.Controls.Add($ui.packInfo, 0, 0)
    $ui.thumbs = New-Object Windows.Forms.FlowLayoutPanel; $ui.thumbs.Dock = 'Fill'; $ui.thumbs.AutoScroll = $true; $ui.thumbs.BackColor = [Drawing.Color]::White; $r.Controls.Add($ui.thumbs, 0, 1)
    $vb = New-Bar; $vb.Controls.Add((New-Label 'Bản caption:'))
    $ui.variant = New-Object Windows.Forms.ComboBox; $ui.variant.DropDownStyle = 'DropDownList'; $ui.variant.Width = 110
    $ui.variant.Add_SelectedIndexChanged({ $p = Get-Pack; if ($p -and $ui.variant.SelectedIndex -ge 0) { $ui.draft.Text = @($p.Review.Variants)[$ui.variant.SelectedIndex] -replace "`r?`n", "`r`n" } })
    $vb.Controls.Add($ui.variant); $r.Controls.Add($vb, 0, 2)
    $ui.draft = New-Object Windows.Forms.TextBox; $ui.draft.Multiline = $true; $ui.draft.ScrollBars = 'Vertical'; $ui.draft.Dock = 'Fill'; $r.Controls.Add($ui.draft, 0, 3)
    $ab = New-Bar
    $ab.Controls.AddRange(@(
        (New-Button '✔ Duyệt' {
            $p = Need-Pack
            if ($p.Status -notin 'Chờ duyệt', 'Đã duyệt' -and [Windows.Forms.MessageBox]::Show('Bài chưa qua Copilot. Duyệt caption đang hiện?', 'Duyệt', 'YesNo') -ne 'Yes') { return }
            $prof = $null; if ($p.Nick) { $prof = $ui.list | Where-Object { $_.Name -match "^$($p.Nick)" } | Select-Object -First 1 }
            if (-not $prof) { $prof = Need-Profile }
            Approve-Package $p.Folder $ui.draft.Text
            if (-not ($ui.items | Where-Object { $_.Folder -eq $p.Folder })) {
                $it = New-QueueItem $prof.Key $p.Folder
                $it | Add-Member -NotePropertyName LichRow -NotePropertyValue ([int]$p.Review.LichRow) -Force
                $ui.items = @($ui.items) + $it; Save-Items }
            Update-Packages; Show-Status "Đã duyệt $($p.Code), đưa vào luồng của $($prof.Display)." }),
        (New-Button 'Bỏ bài' { $p = Need-Pack; Set-PackageStatus $p.Folder 'Bỏ'; Update-Packages }),
        (New-Button 'Bỏ ảnh đang chọn' { $p = Need-Pack; if (-not $ui.thumbSel) { throw 'Bấm vào một ảnh trước.' }; $f = $ui.thumbSel; Remove-PackageImage $f; Update-Preview }),
        (New-Button 'Tạo ảnh KE Studio' { $p = Need-Pack
            if ($p.Status -eq 'Đã duyệt') { throw 'Bài đã duyệt. Không đổi ảnh nữa.' }
            Start-Work "Tạo ảnh KE Studio cho $($p.Code)" 'node.exe' "`"$($ui.paths.Remake)`" `"$($p.Folder)`" `"$($p.Folder)\remake`"" $p.Folder }),
        (New-Button 'Mở KE Studio' { Start-Process 'https://nguyenthutrangz.github.io/KE-Studio/'; Start-Process explorer.exe "`"$((Need-Pack).Folder)`"" })
    ))
    $r.Controls.Add($ab, 0, 4)
    $split.Panel2.Controls.Add($r)
    $split.Panel2.Add_SizeChanged({ $ui.packInfo.MaximumSize = New-Object Drawing.Size(([Math]::Max(200, $this.ClientSize.Width - 12)), 0) })
    $rows.Controls.Add($split, 0, 1); $tab.Controls.Add($rows)
    $tab
}
