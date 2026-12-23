# sync-skills.ps1 — 自建 skill 双端同步与体检
#
# 作用：把仓库里的 skills/ 拉到最新，并检查每个宿主目录里的 skill 是不是
#       指回仓库的 junction（目录联接），而不是各自一份复制品。
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1          # 拉取 + 体检
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1 -NoPull   # 只体检
#   powershell -ExecutionPolicy Bypass -File sync-skills.ps1 -Fix      # 体检并补齐缺失/纠正错误链接
#
param(
  [switch]$NoPull,
  [switch]$Fix
)

$ErrorActionPreference = 'Stop'
$Repo      = $PSScriptRoot
$SkillsDir = Join-Path $Repo 'skills'
$Git       = 'C:\Program Files\Git\cmd\git.exe'
if (-not (Test-Path $Git)) { $Git = 'git' }

$Hosts = @(
  @{ Name = '豆包';      Path = Join-Path $env:USERPROFILE '.agents\skills' },
  @{ Name = 'WorkBuddy'; Path = Join-Path $env:USERPROFILE '.workbuddy\skills' },
  @{ Name = '豆包会话级'; Path = Join-Path $env:USERPROFILE 'AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\.user_skills'; OnlyExisting = $true }
)

function Is-Junction($p) {
  if (-not (Test-Path $p)) { return $false }
  $i = Get-Item -LiteralPath $p -Force
  return (($i.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)
}

# 1. 拉取
if (-not $NoPull) {
  Write-Host '[1/3] git pull --rebase' -ForegroundColor Cyan
  Push-Location $Repo
  & $Git pull --rebase origin main
  Pop-Location
} else {
  Write-Host '[1/3] 跳过拉取' -ForegroundColor DarkGray
}

# 2. 体检
Write-Host '[2/3] 体检' -ForegroundColor Cyan
$skills = Get-ChildItem $SkillsDir -Directory | Select-Object -ExpandProperty Name
$problems = 0

foreach ($h in $Hosts) {
  Write-Host ("`n  宿主：{0}  {1}" -f $h.Name, $h.Path) -ForegroundColor Yellow
  if (-not (Test-Path $h.Path)) { Write-Host '    目录不存在，跳过'; continue }

  foreach ($s in $skills) {
    $link = Join-Path $h.Path $s
    $src  = Join-Path $SkillsDir $s

    # 会话级宿主只检查已存在的，不全量铺开
    if ($h.OnlyExisting -and -not (Test-Path $link)) { continue }

    if (-not (Test-Path $link)) {
      Write-Host ("    [缺失] {0}" -f $s) -ForegroundColor Red
      $problems++
      if ($Fix) { cmd /c mklink /J "$link" "$src" | Out-Null; Write-Host '          已补齐' -ForegroundColor Green }
      continue
    }

    if (Is-Junction $link) {
      $target = (Get-Item -LiteralPath $link -Force).Target
      if ($target -and ((Resolve-Path $target).Path -eq (Resolve-Path $src).Path)) {
        Write-Host ("    [正常] {0}" -f $s) -ForegroundColor Green
      } else {
        Write-Host ("    [指错] {0} -> {1}" -f $s, $target) -ForegroundColor Red
        $problems++
      }
    } else {
      Write-Host ("    [实体副本] {0}  （不是 junction，两端可能漂移）" -f $s) -ForegroundColor Red
      $problems++
      if ($Fix) {
        Remove-Item -LiteralPath $link -Recurse -Force
        cmd /c mklink /J "$link" "$src" | Out-Null
        Write-Host '          已改为 junction' -ForegroundColor Green
      }
    }
  }

  # 孤儿：宿主里有、仓库里没有
  Get-ChildItem $h.Path -Directory | ForEach-Object {
    if ($skills -notcontains $_.Name) {
      Write-Host ("    [非仓库项] {0}  （插件自带或手工放的，保持原样）" -f $_.Name) -ForegroundColor DarkYellow
    }
  }
}

# 3. 结论
Write-Host ''
if ($problems -eq 0) {
  Write-Host '[3/3] 全部正常：所有自建 skill 都指向仓库同一份文件' -ForegroundColor Green
  exit 0
} else {
  Write-Host ("[3/3] 发现 {0} 处问题，加 -Fix 可自动修正" -f $problems) -ForegroundColor Red
  exit 1
}
