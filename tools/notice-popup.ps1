# 신상 레이더 장기 문제 알림창 (Windows)
#
# 깃허브에 올라간 data/notice.json을 하루 한 번 읽어, 장기 문제가 켜져 있으면 알림창을 띄운다.
# 사용자가 메일을 잘 안 봐서 만들었다(2026-12-04). Claude를 부르지 않으므로 토큰을 안 쓴다.
#
# 띄우는 경우
#   1) notice.json이 켜져 있다 (이틀 밤 연속 수집 실패, 사흘째 안 풀리는 문제)
#   2) health.json이 사흘 넘게 안 바뀌었다 (수집이 아예 안 돌아서 실패 기록조차 없는 경우)
# 같은 문제는 하루 한 번까지만 띄우고, '아니요'를 누르면 그 문제는 다시 안 띄운다.
#
#   -DryRun   알림창 대신 무엇을 띄울지만 출력한다
#   -Base     시험할 때만 바꾼다(자료 주소)

param(
    [switch]$DryRun,
    [string]$Base = "https://raw.githubusercontent.com/w37389952/mj_github_v1/main/data"
)

$ErrorActionPreference = "Stop"
$Site = "https://w37389952.github.io/mj_github_v1/"
$StateDir = Join-Path $env:LOCALAPPDATA "seoul-radar"
$StateFile = Join-Path $StateDir "popup-state.json"
$Today = (Get-Date).ToString("yyyy-MM-dd")

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Get-RadarJson($name) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 20 -Uri "$Base/$name"
        $text = [Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
        return $text | ConvertFrom-Json
    } catch {
        return $null      # 인터넷이 끊겼거나 아직 파일이 없다. 조용히 넘어간다.
    }
}

$state = @{ shownKey = ""; shownOn = ""; muted = "" }
if (Test-Path $StateFile) {
    try {
        $s = Get-Content $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json
        foreach ($k in "shownKey", "shownOn", "muted") { if ($s.$k) { $state[$k] = [string]$s.$k } }
    } catch {}
}

$key = ""; $title = ""; $body = ""
$notice = Get-RadarJson "notice.json"
if ($notice -and $notice.active) {
    $key = [string]$notice.key
    $title = [string]$notice.title
    $body = [string]$notice.message
} else {
    $health = Get-RadarJson "health.json"
    if ($health -and $health.checkedAt) {
        $day = ([string]$health.checkedAt).Substring(0, 10)
        $last = [datetime]::ParseExact($day, "yyyy-MM-dd", $null)
        $days = ((Get-Date).Date - $last).Days
        if ($days -ge 3) {
            $key = "stale:" + $day
            $title = "신상 레이더: 수집이 ${days}일째 안 돌았어요"
            $body = "마지막 수집이 ${day}예요. 깃허브 수집 작업이 멈췄을 수 있어요."
        }
    }
}

if (-not $key) { if ($DryRun) { "띄울 것 없음" }; exit 0 }
if ($key -eq $state.muted) { if ($DryRun) { "그만 보기로 한 문제: $key" }; exit 0 }
if ($key -eq $state.shownKey -and $state.shownOn -eq $Today) { if ($DryRun) { "오늘 이미 띄움: $key" }; exit 0 }

$text = "$body`n`n레이더 창에서 Claude에게 '현황판 비상등 봐 줘'라고 하면 살펴봐요.`n사이트: $Site`n`n내일도 알려 드릴까요?`n(아니요 = 이 문제는 다시 안 띄워요)"
if ($DryRun) { "[$title]"; $text; exit 0 }

Add-Type -AssemblyName System.Windows.Forms
$answer = [System.Windows.Forms.MessageBox]::Show($text, $title, "YesNo", "Warning",
    "Button1", "DefaultDesktopOnly")

$state.shownKey = $key
$state.shownOn = $Today
if ($answer -eq "No") { $state.muted = $key }
New-Item -ItemType Directory -Force $StateDir | Out-Null
($state | ConvertTo-Json) | Set-Content -Path $StateFile -Encoding UTF8
