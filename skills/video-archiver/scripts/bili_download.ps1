# bili_download.ps1
# B站合集批量下载（yt-dlp），多 P 用 URL ?p=<序号>，音画分离后合并 mp4，ffprobe 校验时长。
# 用法:
#   pwsh -File bili_download.ps1 -Url "https://www.bilibili.com/video/BV1FtUBzEEC8/" -Out "E:\归档\成片"
#   pwsh -File bili_download.ps1 -Url "BV1FtUBzEEC8" -Out "E:\归档\成片" -OnlyP 1,2
#   -YtDlp / -Ffprobe 可显式指定可执行路径；留空则在 PATH 查找。
param(
    [Parameter(Mandatory=$true)][string]$Url,
    [Parameter(Mandatory=$true)][string]$Out,
    [string]$YtDlp = "yt-dlp",
    [string]$Ffprobe = "",
    [int[]]$OnlyP = @()
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

# 归一化：提取 BV 号
$bv = ""
if ($Url -match "(BV[0-9A-Za-z]+)") { $bv = $Matches[1] }
if (-not $bv) { throw "未能从 URL 识别 BV 号: $Url" }
$base = "https://www.bilibili.com/video/$bv/"

# 解析 ffprobe 路径
if (-not $Ffprobe -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) { $Ffprobe = "ffprobe" }

Write-Host "[*] 合集 $base"

# 1) 拉 P 清单（flat，不下载）
$playlist = & $YtDlp --flat-playlist --print "%(playlist_index)s`t%(duration)s`t%(title)s" $base 2>$null
if (-not $playlist) { throw "未能拉取合集 P 清单（被风控或链接无效）" }

$rows = @()
foreach ($line in $playlist) {
    $p = $line -split "`t"
    if ($p.Count -ge 1 -and [int]::TryParse($p[0], [ref]$null)) {
        $dur = 0.0
        if ($p.Count -ge 2 -and [double]::TryParse($p[1], [ref]$null)) { $dur = [double]$p[1] }
        $title = if ($p.Count -ge 3) { ($p[2] -join " ") } else { "" }
        $rows += [pscustomobject]@{ Index=[int]$p[0]; Duration=$dur; Title=$title }
    }
}
Write-Host "[*] 共 $($rows.Count) P"

foreach ($r in $rows) {
    if ($OnlyP.Count -gt 0 -and $OnlyP -notcontains $r.Index) { continue }
    $idx = $r.Index
    $mp4 = Join-Path $Out ("p{0:00}.mp4" -f $idx)

    # 断点续跑：已存在且时长与清单匹配
    if (Test-Path $mp4) {
        if ($Ffprobe) {
            $dur = [double](& $Ffprobe -v error -show_entries format=duration -of csv=p=0 $mp4)
            if ($r.Duration -gt 0 -and [math]::Abs($dur - $r.Duration) -le 5) {
                Write-Host "[skip] p$idx 已存在 dur=$([math]::Round($dur,1))s"
                continue
            }
        } else {
            Write-Host "[skip] p$idx 已存在（未做时长校验）"
            continue
        }
    }

    $pageUrl = "$base`?p=$idx"
    Write-Host "[*] 下载 p$idx ($($r.Duration)s) $pageUrl"
    # 格式串: 30080=1080高码流 h264 / 30077=1080中码流 / 30064=720P 回落 + 最佳音频
    & $YtDlp -f "30080+bestaudio/30077+bestaudio/30064+bestaudio" `
        --merge-output-format mp4 `
        -o $mp4 `
        $pageUrl
    if ($LASTEXITCODE -ne 0) { Write-Warning "[FAIL] p$idx 下载失败 exit=$LASTEXITCODE"; continue }

    # 时长校验
    if ($Ffprobe -and (Test-Path $mp4)) {
        $dur = [double](& $Ffprobe -v error -show_entries format=duration -of csv=p=0 $mp4)
        if ($r.Duration -gt 0 -and [math]::Abs($dur - $r.Duration) -gt 5) {
            Write-Warning "[MISMATCH] p$idx 时长 $([math]::Round($dur,1))s 与清单 $($r.Duration)s 偏差 >5s"
        } else {
            Write-Host "[OK] p$idx dur=$([math]::Round($dur,1))s"
        }
    }
}
Write-Host "[*] 结束"
