# 啟動主機程式：在背景跑，沒有視窗。時間到了、你也離開電腦了，它才會開始拍片。
#   -AtLogin on／off  登入 Windows 時要不要自己啟動    -Yes  不問問題（排程或別的工具叫的時候用）
param([ValidateSet('', 'on', 'off')][string]$AtLogin = '', [switch]$Yes)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'start'
if ($AtLogin) { Set-AtLogin ($AtLogin -eq 'on'); Good $(if ($AtLogin -eq 'on') { '以後登入 Windows 就會自己在背景啟動' } else { '以後登入 Windows 不會自己啟動了' }) }
$now = Get-Home
if ($now) { Good '本來就在跑了' }
else {
    Show-Line '  開啟中，第一次要十幾秒…'
    Start-Home
    Show-Line ''
    Good '主機程式在背景跑了。這個視窗關掉沒關係'
}

# 對外通道要幾秒才會有網址
foreach ($n in 1..20) {
    $now = Get-Home
    if (-not $now -or $now.mood -ne 'wait') { break }
    Show-Line '  等手機連線的通道…'
    Start-Sleep -Seconds 2
}
Show-Line ''
if ($now) { if ($now.mood -eq 'ok') { Good $now.gate } else { Warn $now.gate } }
if ($now -and $now.hint) { Warn $now.hint }

$here = "$(Get-HomeUrl)/?k=$(Get-Key)"
Say ''
Write-Host "在這台電腦打開：$here"      # 網址裡有鑰匙，只印在畫面上，不寫進紀錄檔
Say '手機要連的話：先在這台電腦打開上面那一頁，點右上角的連線狀態，按「讓手機連進來」，用手機相機掃方塊碼。'
if ($Yes) { exit 0 }

# 只在還沒決定過的時候問一次
$asked = Get-Place 'logs' 'at-login.txt'
if (-not $AtLogin -and -not (Test-Path -LiteralPath (Get-Shortcut)) -and -not (Test-Path -LiteralPath $asked)) {
    Say ''
    $a = Read-Host '以後登入 Windows 就自己在背景啟動嗎？晚上要靠它拍片，建議要。按 Enter 是要，打 n 不要'
    $on = $a.Trim() -notmatch '^(n|N|不)'
    Set-AtLogin $on
    [IO.File]::WriteAllText($asked, $(if ($on) { 'on' } else { 'off' }), $Utf8)
    Good $(if ($on) { '好，以後會自己啟動。不想要了，點「停止」會再問你' } else { '好，要拍片的晚上記得先點「啟動」' })
}
Say ''
[void](Read-Host '按 Enter 在這台電腦打開分鏡桌，不用的話直接關掉視窗')
if ($OnWindows) { Start-Process $here }
exit 0
