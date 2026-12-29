# 從備份救回來：硬碟壞了、資料弄亂了才用。現在這份會改名收在旁邊，不刪。做的事寫在 home/backup.py。
#   -Day 20261229  指定哪一天    -Yes  不問問題，用最近的一份，正在拍也直接停
param([ValidatePattern('^(\d{8})?$')][string]$Day = '', [switch]$Yes)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'restore'
$py = Get-Python
if (-not (Test-Path -LiteralPath $py)) { Bad '工具還沒裝。先點「2 安裝工具」'; exit 2 }
$main = [IO.Path]::Combine($Root, 'home', 'main.py')
$r = Invoke-Quiet $py @('-s', '-X', 'utf8', $main, '--backups') $Root
if ($r.Code -ne 0) { throw "讀不到備份：$($r.Err.Trim())" }
$have = ConvertFrom-Json $r.Out
$days = @($have.days)
if (-not $days.Count) { Bad "找不到備份。平常放在 $($have.to)，先看那顆硬碟有沒有接上"; exit 2 }
if (-not $Day -and -not $Yes) {
    Say '有這幾天的備份：'
    $n = 0
    foreach ($d in $days) {
        $n++
        $at = [DateTime]::ParseExact($d.day, 'yyyyMMdd', [Globalization.CultureInfo]::InvariantCulture)
        Say ('  {0,2}　{1}/{2}（{3}）　{4} 支片，{5} 支 take' -f $n, $at.Month, $at.Day, '日一二三四五六'[[int]$at.DayOfWeek], $d.films, $d.takes)
    }
    Say ''
    Say '會回到那天的劇本、選角、判定。現在這份會先改名收著，不會刪。'
    $a = (Read-Host '打前面的號碼再按 Enter，直接按 Enter 是最近的一份，不要的話直接關掉視窗').Trim()
    if (-not $a) { $a = '1' }
    if ($a -notmatch '^\d{1,2}$' -or [int]$a -lt 1 -or [int]$a -gt $n) { Bad "沒有「$a」這個號碼，什麼都沒動"; exit 2 }
    $Day = $days[[int]$a - 1].day
}
$now = Get-Home
$was = [bool]$now                                             # 本來在跑的，救完要幫你開回去
if ($now -and $now.run -and -not $Yes) {
    Warn '現在正在拍片，要先停下來。拍到一半的那一支要重來'
    [void](Read-Host '按 Enter 停下來，不要的話直接關掉視窗')
}
if ($was) { Show-Line '  先把背景的主機程式停下來…'; Stop-Home; Show-Line '' }
Show-Line '  抄回來，片子多的話要幾分鐘，不要關掉視窗…'
$r = Invoke-Quiet $py (@('-s', '-X', 'utf8', $main, '--restore') + @($Day | Where-Object { $_ })) $Root
Show-Line ''
if ($r.Code -eq 0) { Good $r.Out.Trim() } else { Bad ($r.Out + $r.Err).Trim() }
if ($was) { Start-Home; Good '背景的主機程式開回來了' }
if ($r.Code -eq 0) { Say '手機下次連上會自己對一次。手機上有比較新的，會問你要留哪一份。' }
exit $r.Code
