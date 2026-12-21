# Whip (app)

A local companion for VALORANT and League of Legends. It uses only the Python standard library, and the UI runs in your browser at `http://localhost:7373`. (한국어 설명은 [아래](#한국어))

## Run
```
run.bat
```
If Python (3.10+) is missing, the first launch asks and installs it from the official python.org installer (`ensure_python.ps1`). Or run `python server.py` (`--no-browser` to stop the browser from opening, env var `WHIP_PORT` to change the port).

### Auto-start with administrator rights (optional)
If VALORANT runs as administrator, a normal-privilege program cannot read keys on top of it, so the overlay hotkey won't work. Run `install.bat` once (one UAC prompt) and Whip is registered as a Windows scheduled task that **starts with administrator rights at every login**, without asking again. `run.bat` also launches through this task. Use `uninstall.bat` to undo it.

You need to be signed in to the Riot Client to connect. Settings, presets and logs are stored in `%LOCALAPPDATA%\Whip\`.

## Features
| Area | What it does |
|---|---|
| VALORANT live | Lobby (party ranks, mode select, start/cancel queue), agent select (pick/lock, dodge, your team's ranks), in-game (all 10 players' rank, peak rank, RR, level, party, Vandal skin, smurf alert, rematch history) |
| Stats | Last 10 matches, RR changes, detailed analysis on click (grade, ACS, ADR, HS%, first kills/deaths, round flow, scoreboard) |
| Shop | Balance, bundles, daily shop, night market |
| Skins | Current loadout, save/apply/delete presets |
| League of Legends | Lobby and queue, champion select with matchup builds, auto accept/ban/pick presets per lane, live game view, rematch history, profile |
| In-game overlay | Your team's ranks during agent select, a 10-player table while holding Tab (configurable), post-match result card. Only visible in borderless or windowed mode, click-through. Preview with `overlay.py --demo table|pregame|post` |
| Automation | VALORANT instalock (priority, delay, select-only/lock), LoL auto accept / ban / pick (per-lane lists) |

## Warning
Instalock, auto pick/ban, auto accept and enemy info display may violate Riot's terms and could lead to penalties. All automation features are off by default.

## Security
- Listens only on `127.0.0.1` (not reachable from other devices on your network).
- Host header check (blocks DNS rebinding); POST only accepts JSON from its own origin (blocks CSRF).
- No telemetry. The installed app checks whipgg.com for new versions (choose notify-then-update or fully automatic in settings; SHA-256 verified). External connections: Riot servers, valorant-api.com, Community Dragon, Data Dragon, OP.GG. If you turn on translation, chat text goes to Google Translate; if you connect chat animations (an account approved on whipgg.com), it also connects to whipgg.com and Let's Encrypt.

## Structure
- `server.py` – HTTP server and routes
- `valorant.py` – Riot Client local auth, PVP API (ranks, matches, shop, loadout, party)
- `league.py` – LCU + Live Client Data API
- `league_match.py`, `encounters.py`, `opgg.py` – LoL post-game analysis, rematch memory, OP.GG builds
- `automation.py` – instalock, LoL automation threads, settings storage
- `updater.py` – self-update
- `web/` – UI (index.html, app.js, style.css)

---

<a id="한국어"></a>

## 한국어

VALORANT · 리그 오브 레전드용 로컬 보조 프로그램. Python 기본 라이브러리만 사용하고, 화면은 브라우저(`http://localhost:7373`)에서 봅니다.

## 실행
```
run.bat
```
Python(3.10 이상)이 없으면 처음 실행할 때 물어본 뒤 python.org의 공식 설치 파일을 받아 설치합니다(`ensure_python.ps1`).
또는 `python server.py` (브라우저 자동 열기 끄기: `--no-browser`, 포트 변경: 환경변수 `WHIP_PORT`).

### 관리자 권한 자동 실행 (선택)
VALORANT가 관리자 권한으로 돌고 있으면 일반 권한 프로그램은 그 위에서 키를 읽을 수 없어 오버레이 표 키가 안 먹습니다.
`install.bat`을 한 번 실행하면(UAC 승인 1회) Whip이 Windows 예약 작업으로 등록돼 **로그인할 때마다 관리자 권한으로 자동 실행**되고, 그 뒤로는 묻지 않습니다. `run.bat`도 이 작업을 통해 실행합니다. 되돌리려면 `uninstall.bat`.

Riot Client에 로그인돼 있어야 연결됩니다. 설정·프리셋·로그는 `%LOCALAPPDATA%\Whip\`에 저장돼요.

## 기능
| 탭 | 내용 |
|---|---|
| 실시간 | 로비(파티 랭크, 모드 선택, 매칭 시작/취소) · 요원 선택(선택/확정, 닷지, 우리 팀 랭크) · 게임 중(10명 랭크·최고 랭크·RR·레벨·파티·밴달 스킨) |
| 전적 | 최근 10경기, RR 변화, 클릭하면 상세 분석(등급, ACS, ADR, HS%, 퍼스트 킬/데스, 라운드 흐름, 점수판) |
| 상점 | 잔액, 번들, 오늘의 상점, 야시장 |
| 스킨 | 현재 로드아웃, 프리셋 저장/적용/삭제 |
| 리그 오브 레전드 | 로비·매칭, 챔피언 선택(우리 팀 랭크, 밴), 게임 중(KDA·CS·랭크) |
| 인게임 오버레이 | 요원 선택 때 우리 팀 랭크, Tab(설정 가능) 누르는 동안 10명 표, 매치 후 결과 카드. 테두리 없는 창/창 모드에서만 보임, 클릭 통과. `overlay.py --demo table|pregame|post`로 미리보기 |
| 자동화 | VALORANT 인스타락(우선순위, 대기 시간, 선택만/확정), LoL 자동 수락·자동 밴·자동 픽(라인별 목록) |

## 주의
인스타락, 자동 픽·밴, 자동 수락, 상대 정보 표시는 라이엇 약관상 제재 대상이 될 수 있습니다. 자동화 기능은 기본값이 모두 꺼져 있습니다.

## 보안
- `127.0.0.1`에서만 열립니다 (같은 네트워크의 다른 기기에서 접속 불가).
- Host 헤더 검사(DNS 리바인딩 차단), POST는 JSON + 자기 Origin만 허용(CSRF 차단).
- 텔레메트리 없음. 설치본은 whipgg.com에서 새 버전을 확인합니다(설정에서 알림 후 업데이트 또는 완전 자동 선택, SHA-256 확인). 외부 연결: Riot 서버, valorant-api.com, Community Dragon, Data Dragon, OP.GG. 번역을 켜면 Google 번역(채팅 내용 전송), 채팅 모션(whipgg.com에서 승인받은 계정)을 연결하면 whipgg.com·Let's Encrypt에도 연결합니다.

## 구조
- `server.py` – HTTP 서버와 라우트
- `valorant.py` – Riot Client 로컬 인증, PVP API(랭크, 매치, 상점, 로드아웃, 파티)
- `league.py` – LCU + Live Client Data API
- `automation.py` – 인스타락, LoL 자동화 스레드, 설정 저장
- `web/` – UI (index.html, app.js, style.css)
