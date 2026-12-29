# 停止主機程式，把顯示卡和記憶體都還給你。
#   -Yes  不問問題，正在拍也直接停
param([switch]$Yes)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'stop'
$now = Get-Home
if (-not $now -and -not (Get-HomeProcess)) { Good '本來就沒有在跑' }
else {
    if ($now -and $now.run -and -not $Yes) {
        Warn '正在拍片。現在停，拍到一半的那一支要重來，已經拍好的都在'
        [void](Read-Host '按 Enter 停掉，不要的話直接關掉視窗')
    }
    Show-Line '  收拾中，最多一分鐘…'
    Stop-Home
    Show-Line ''
    Good '停了，顯示卡和記憶體都還給你了'
}
Say '停著的時候晚上不會拍片，手機也連不回來。寫劇本不受影響，下次連上會自動送回家。'
if (-not $Yes -and (Test-Path -LiteralPath (Get-Shortcut))) {
    $a = Read-Host '下次登入 Windows 還是會自己啟動。以後都不要的話打 n，照舊就按 Enter'
    if ($a.Trim() -match '^(n|N|不)') { Set-AtLogin $false; Good '以後登入 Windows 不會自己啟動了' }
}
exit 0
