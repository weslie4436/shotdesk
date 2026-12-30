# 比靜圖：同一組題目，電腦裡抓齊的靜圖模型每一顆都考一輪，分數放在同一頁直接比。做的事寫在 home/exam.py。
#   第一次把題目包（資料夾或 zip）拖到「比靜圖.cmd」上，放過一次之後直接點兩下就好
#   -Count 4  每題出幾張    -Only klein4,qwen21  只考這幾顆    -Yes  不問問題，正在拍也直接停下來考
param([string]$Pack = '', [ValidateRange(1, 9)][int]$Count = 4, [string]$Only = '', [switch]$Yes)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'exam-start'
$py = Get-Python
if (-not (Test-Path -LiteralPath $py)) { Bad '工具還沒裝。先點「2 安裝工具」'; exit 2 }
$now = Get-Home
$was = [bool]$now                                             # 本來在跑的，考完要幫你開回去
if ($now -and $now.run -and -not $Yes) {
    Warn '現在正在拍片，要先停下來才能考。拍到一半的那一支要重來'
    [void](Read-Host '按 Enter 停下來考，不要的話直接關掉視窗')
}
if ($was) { Show-Line '  先把背景的主機程式停下來…'; Stop-Home; Show-Line '' }
$with = @('-s', '-X', 'utf8', [IO.Path]::Combine($Root, 'home', 'main.py'), '--exam', $Count)
if ($Only) { $with += '--only', $Only }
if ($Pack) { $with += $Pack.TrimEnd('\') }
& $py $with
$code = $LASTEXITCODE
Add-Note "比靜圖結束，代碼 $code"
if ($was) { Start-Home; Good '背景的主機程式開回來了' }
$page = [IO.Path]::GetFullPath([IO.Path]::Combine((Get-Place 'data'), '..', 'exam', '成績.html'))
if (-not $Yes -and $code -ne 2 -and (Test-Path -LiteralPath $page)) {
    Say ''
    [void](Read-Host '按 Enter 打開成績，不用的話直接關掉視窗')
    if ($OnWindows) { Start-Process -FilePath $page }
}
exit $code
