# 試跑：真的唸一句、出一張圖、拍三支片，量這台電腦一支要多久、記憶體夠不夠。做的事寫在 home/trial.py。
#   -Takes 1  只拍一支    -Yes  不問問題，正在拍也直接停下來試跑
param([ValidateRange(1, 9)][int]$Takes = 3, [switch]$Yes)
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
Open-Note 'trial-start'
$py = Get-Python
if (-not (Test-Path -LiteralPath $py)) { Bad '工具還沒裝。先點「2 安裝工具」'; exit 2 }
$now = Get-Home
$was = [bool]$now                                             # 本來在跑的，試完要幫你開回去
if ($now -and $now.run -and -not $Yes) {
    Warn '現在正在拍片，試跑要先停下來。拍到一半的那一支要重來'
    [void](Read-Host '按 Enter 停下來試跑，不要的話直接關掉視窗')
}
if ($was) { Show-Line '  先把背景的主機程式停下來…'; Stop-Home; Show-Line '' }
$main = [IO.Path]::Combine($Root, 'home', 'main.py')
& $py -s -X utf8 $main --trial $Takes
$code = $LASTEXITCODE
Add-Note "試跑結束，代碼 $code"
if ($was) { Start-Home; Good '背景的主機程式開回來了' }
$trial = [IO.Path]::GetFullPath([IO.Path]::Combine((Get-Place 'data'), '..', 'trial'))
if (-not $Yes -and $code -ne 2 -and (Test-Path -LiteralPath $trial)) {
    Say ''
    [void](Read-Host '按 Enter 打開成品的資料夾，不用的話直接關掉視窗')
    $new = @(Get-ChildItem -LiteralPath $trial -Directory | Sort-Object -Property Name)[-1]
    if ($OnWindows) { Start-Process -FilePath 'explorer.exe' -ArgumentList (Format-Arg $new.FullName) }
}
exit $code
