# 把資料夾拖到「匯入角色.cmd」或「匯入空景.cmd」上：先檢查，沒有大問題才匯入。裡面是角色還是空景，程式自己認。
param([string]$Folder = '')
. "$PSScriptRoot/lib.ps1"
trap { Stop-Nicely $_ }
if (-not $Folder -or -not (Test-Path -LiteralPath $Folder -PathType Container)) { Bad '把放圖的資料夾，用滑鼠拖到「匯入角色」或「匯入空景」這個檔案上面放開'; exit 1 }
$run = [IO.Path]::Combine($Root, 'home', 'seeds.py')
foreach ($do in 'check', 'import') {
    $r = Invoke-Quiet (Get-Python) @('-s', '-X', 'utf8', $run, $do, $Folder.TrimEnd('\')) $Root
    Say $r.Out.Trim()
    if ($r.Err.Trim()) { Say $r.Err.Trim() }
    if ($r.Code -ne 0) { exit $r.Code }
    if ($do -eq 'check') { Say ''; [void](Read-Host '按 Enter 開始匯入，不要的話直接關掉視窗') }
}
exit 0
