# 檢查這台電腦能不能裝。只看，不改任何東西。
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'check'
$stop = 0
Say '檢查這台電腦。只看，不會改任何東西。'
Say ''

$m = Get-Machine
if ($m.Build -ge 17763) { Good "$($m.Name)（$($m.Build)），PowerShell $($PSVersionTable.PSVersion)" }
else { Bad "Windows 版本太舊（$($m.Build)），請先更新到 1809 以後"; $stop++ }

# 顯示卡
$want = [string]$Cfg.device.name
$all = @(Get-Gpu)
$g = Select-Gpu $want
if (-not $all.Count) { Bad '找不到 NVIDIA 驅動程式。先到 nvidia.com 裝驅動，選「Studio」或「Game Ready」都可以，裝完再檢查一次'; $stop++ }
elseif (-not $g) { Bad "裝著的是 $(($all | ForEach-Object { $_.Name }) -join '、')，設定檔要找的是「$want」。換過卡的話，把 home\config.json 的 device.name 改掉"; $stop++ }
else {
    Good "$($g.Name)，$($g.Gb)GB，驅動 $($g.Driver)。之後都認這張卡的身分碼，不看編號"
    if ($g.Gb -lt 15) { Warn "這張是 $($g.Gb)GB 的版本，整條產線是照 16GB 規劃的" }
    if ([double](($g.Driver -split '\.')[0]) -lt 580) { Bad "驅動 $($g.Driver) 太舊，引擎需要 580 以後的版本"; $stop++ }
}

# 記憶體
$full = $m.Slots -gt 0 -and $m.Sticks -ge $m.Slots
if ($m.RamGb -ge 60) { Good "記憶體 $($m.RamGb)GB，用寬鬆的設定" }
elseif ($m.RamGb -ge 30) {
    Warn "記憶體 $($m.RamGb)GB。別人用 32GB 跑得動，但比較吃緊；會自動換成省記憶體的設定"
    if ($full) { Warn "主機板 $($m.Slots) 條插槽都插滿了，要升到 64GB 得整組換成 32GB 兩條" }
} else { Bad "記憶體只有 $($m.RamGb)GB，跑不動主線"; $stop++ }
if ($m.RamGb -lt 60 -and $m.PageGb -lt 16) { Warn "虛擬記憶體只有 $($m.PageGb)GB，記憶體吃緊時容易當。建議讓 Windows 自動管理分頁檔" }

# 硬碟
$base = Get-Place 'data'
$free = Get-FreeGb $base
$list = Read-Json "$PSScriptRoot/models.json"
$sum = Get-Sum ($list.files | Where-Object { $k = $_.set; @($list.sets | Where-Object { $_.key -eq $k -and $_.when -eq 'must' }).Count }) 'gb'
$had = @()
foreach ($r in $list.roles) {
    # 每個位子選的那一顆。影片一組有兩個檔，首尾幀和參考圖各算各的；兩格靜圖選同一顆只算一次；自己指定的不知道多大，就不算
    $k = [string]$Cfg.models.($r.key)
    $mine = @($list.files | Where-Object { $as = $_.PSObject.Properties['as']; $_.set -eq $k -and $had -notcontains "$k $($_.what)" -and -not ($as -and $as.Value -ne $r.key -and @('fl', 'ref') -contains $as.Value) })
    $had += @($mine | ForEach-Object { "$k $($_.what)" })
    $sum += Get-Sum $mine 'gb'
}
$need = [Math]::Ceiling($sum) + 15 + 40
$drive = [IO.Path]::GetPathRoot($base)
if ($free -lt 0) { Bad "找不到 $drive 這顆硬碟。素材和模型預設放在 $(Split-Path -Parent $base)"; $stop++ }
elseif ($free -lt $need) { Bad "$drive 剩 $free GB，至少要 $need GB（模型、程式，加上四十 GB 給影片）"; $stop++ }
else { Good "$drive 剩 $free GB，需要約 $need GB" }
$home0 = Split-Path -Parent $base
if ($home0.Length -gt 40) { Warn "路徑有點長（$home0），引擎的檔名很深，太長會解不開。建議放在磁碟的第一層" }
if ($home0 -match '[^\x20-\x7E]') { Warn "路徑裡有中文（$home0），有些程式讀不到。建議用英文資料夾名稱" }
$back = [IO.Path]::GetPathRoot([Environment]::ExpandEnvironmentVariables([string]$Cfg.backup))
if ((Get-FreeGb $back) -lt 0) { Warn "找不到備份用的 $back，先不會備份" } else { Good "備份放 $($Cfg.backup)" }

# 手機連回家要靠 Git 把新網址放上網頁。沒有也能用，只是每次重開主機，手機都要重掃一次
if (Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue) { Good '有 Git，手機的網址不會變' }
else { Warn '沒有 Git。這台電腦上照常能用，但主機每次重開，手機都要重掃一次方塊碼。要固定的話，到 git-scm.com 裝一次' }

# 網路
if ($OnWindows -and -not (Test-Path -LiteralPath $Curl)) { Bad '少了 Windows 內建的 curl.exe，請先更新 Windows'; $stop++ }
else {
    foreach ($site in 'https://github.com', $HubSite) {
        $r = Invoke-Quiet $Curl @('-sS', '-L', '-o', $Nowhere, '-m', '15', '-w', '%{http_code}', $site)
        if ($r.Code -eq 0) { Good "連得到 $site" } else { Bad "連不到 ${site}：$($r.Err.Trim())"; $stop++ }
    }
}
if ($OnWindows) {
    foreach ($dll in 'msvcp140.dll', 'vcruntime140_1.dll') {
        if (-not (Test-Path -LiteralPath ([IO.Path]::Combine($env:SystemRoot, 'System32', $dll)))) {
            Bad "少了微軟的共用元件（$dll）。到 https://aka.ms/vc14/vc_redist.x64.exe 下載安裝，再檢查一次"; $stop++; break
        }
    }
    # 夜班最怕半夜自動重開
    $ux = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings' -ErrorAction SilentlyContinue
    if ($ux -and $ux.PSObject.Properties['ActiveHoursStart'] -and $ux.PSObject.Properties['ActiveHoursEnd']) {
        $a = [int]$ux.ActiveHoursStart; $b = [int]$ux.ActiveHoursEnd
        $inside = { param($h) if ($a -le $b) { $h -ge $a -and $h -lt $b } else { $h -ge $a -or $h -lt $b } }
        $h0 = [int]([string]$Cfg.night.start).Split(':')[0]; $h1 = [int]([string]$Cfg.night.end).Split(':')[0]
        if (-not ((& $inside $h0) -and (& $inside $h1))) {
            Warn "Windows 的使用時間是 $a 點到 $b 點，夜班 $($Cfg.night.start) 到 $($Cfg.night.end) 不在裡面，更新可能半夜自動重開。到「設定 > 更新與安全性 > Windows Update > 變更使用時間」把夜班包進去，最多可以設 18 小時"
        } else { Good 'Windows 更新不會在夜班時段自動重開' }
    }
}
foreach ($port in $Cfg.server.port, $Cfg.engine.port) { if (Test-Port $port) { Warn "連接埠 $port 已經有程式在用。如果不是這套工具自己，要在 home\config.json 換一個號碼" } }

Say ''
if ($stop) { Say "有 $stop 件事要先處理。處理完再執行一次這個檢查。" } else { Say '可以裝了。' }
Say "紀錄在 $LogFile"
exit $stop
