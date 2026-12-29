# 安裝工具。可以一直重複執行：裝好的會跳過，斷掉的會接著做。
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'install'
$list = Read-Json "$PSScriptRoot/tools.json"
$verFile = Get-Place 'tools' 'versions.json'
$have = if (Test-Path -LiteralPath $verFile) { Read-Json $verFile } else { New-Object PSObject }

if (Test-Port $Cfg.server.port) { Bad '主機程式正在跑，檔案會被鎖住。先點「停止」再裝'; exit 1 }

$todo = @($list.tools | Where-Object {
    $n = $have.PSObject.Properties[$_.key]
    $at = Get-Place $_.place $_.to
    if ($_.PSObject.Properties['proof']) { $at = [IO.Path]::Combine($at, $_.proof) }
    -not ($n -and $n.Value -eq $_.sha256 -and (Test-Path -LiteralPath $at))
})
$down = (Get-Sum $todo 'bytes') / 1e9
$size = [Math]::Ceiling((Get-Sum $todo 'unpacked_gb'))
$need = [Math]::Ceiling($down + $size)
Say ('安裝到 {0}。要下載 {1:N1} GB，裝好後佔 {2} GB 左右。' -f (Split-Path -Parent (Get-Place 'data')), $down, $size)
Say '不需要系統管理員，也不會改系統設定。不想要了，把整個資料夾刪掉就好。'
Say ''
$free = Get-FreeGb (Get-Place 'tools')
if ($free -lt $need) { Bad "硬碟只剩 $free GB，不夠裝"; exit 1 }
Set-Awake

foreach ($t in $list.tools) {
    if (@($todo | Where-Object { $_.key -eq $t.key }).Count -eq 0) { Good "$($t.name) $($t.ver)，已經裝好"; continue }
    $to = Get-Place $t.place $t.to
    if ($t.PSObject.Properties['unpack']) {
        $pack = Get-Place 'tools' ('_download/' + ($t.url -split '/')[-1])
        [void](Get-File $t.url $pack $t.bytes $t.sha256 $t.name)
        Show-Line "  $($t.name)　解開中，檔案多的要幾分鐘…"
        Install-Pack $pack $t.unpack $t.inside $to
        Show-Line ''
        if (-not (Test-Path -LiteralPath ([IO.Path]::Combine($to, $t.proof)))) { throw "「$($t.name)」解開了，但裡面少了 $($t.proof)。" }
        Remove-Item -LiteralPath $pack
    } else { [void](Get-File $t.url $to $t.bytes $t.sha256 $t.name) }
    Add-Member -InputObject $have -NotePropertyName $t.key -NotePropertyValue $t.sha256 -Force
    Write-Json $verFile $have
    Good "$($t.name) $($t.ver)"
}

# 引擎自己帶了一套 Python，主機程式也用它，不用另外裝。
$py = Get-Python
foreach ($k in $list.python) {
    $r = Invoke-Quiet $py @('-s', '-m', 'pip', 'install', '--no-deps', '--no-warn-script-location', '--disable-pip-version-check', "$($k.name)==$($k.ver)")
    if ($r.Code -ne 0) { Add-Note $r.Err; throw "「$($k.name)」裝不起來，原因記在 $LogFile" }
    Good "$($k.why)用的 $($k.name) $($k.ver)"
}

# 這台電腦自己的設定和鑰匙。已經有就不碰。
$mine = [IO.Path]::Combine($Root, 'home', 'config.json')
if (Test-Path -LiteralPath $mine) { Good '設定檔已經有了，沒有動它' }
else {
    [IO.File]::WriteAllText($mine, "{`r`n  `"base`": `"$($Cfg.base)`",`r`n  `"backup`": `"$($Cfg.backup)`",`r`n  `"device`": { `"name`": `"$($Cfg.device.name)`" }`r`n}`r`n", $Utf8)
    Good '建立設定檔 home\config.json。要換硬碟或換卡，改這個檔'
}
$keyFile = [IO.Path]::Combine($Root, 'home', 'key.txt')
if (Test-Path -LiteralPath $keyFile) { Good '鑰匙已經有了，沒有動它' }
else {
    $b = New-Object byte[] 24
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($b); $rng.Dispose()
    [IO.File]::WriteAllText($keyFile, [Convert]::ToBase64String($b).Replace('+', '-').Replace('/', '_'), $Utf8)
    Good '產生一把只有你知道的鑰匙 home\key.txt。手機連回家要用，不會上傳'
}

# 最後確認：引擎真的看得到那張顯示卡
$g = Select-Gpu $Cfg.device.name
if (-not $g) { Warn "還沒看到「$($Cfg.device.name)」，裝好顯示卡和驅動後再執行一次" }
else {
    $ask = 'import torch; ok = torch.cuda.is_available(); print(torch.__version__, torch.cuda.device_count() if ok else 0, torch.cuda.get_device_name(0) if ok else "")'
    $r = Invoke-Quiet $py @('-s', '-X', 'utf8', '-c', $ask) '' (Get-GpuVars $g)
    $a = @($r.Out.Trim() -split '\s+', 3)
    if ($r.Code -eq 0 -and $a.Count -eq 3 -and $a[1] -eq '1') { Good "引擎認得 $($a[2])（$($a[0])）" }
    else { Add-Note ($r.Out + $r.Err); Bad "引擎看不到 $($g.Name)，原因記在 $LogFile"; exit 1 }
}
Show-Line '  主機程式自己測一遍，大約兩分鐘…'
$r = Invoke-Quiet $py @('-s', '-X', 'utf8', '-m', 'unittest', 'discover', '-s', 'home/tests') $Root
Show-Line ''
$last = @($r.Err.Trim() -split "`r?`n")[-1]
if ($r.Code -eq 0) { Good "主機程式的自動測試都過（$last）" } else { Add-Note $r.Err; Bad "主機程式的自動測試沒過（$last），細節在 $LogFile"; exit 1 }

Say ''
Say '工具裝好了。下一步是「3 下載模型」。'
exit 0
