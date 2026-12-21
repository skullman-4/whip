# Whip

VALORANT · 리그 오브 레전드용 로컬 보조 프로그램입니다. 내 PC에서만 동작하는 작은 서버(Python 표준 라이브러리만 사용)가 Riot 클라이언트의 로컬 API에 연결하고, 화면은 브라우저(`http://localhost:7373`)에서 봅니다.

- 다운로드와 소개: https://whipgg.com
- 라이선스: [MIT](LICENSE)

## 구성
| 폴더 | 내용 |
|---|---|
| [`whip/`](whip) | 앱 본체(Python 서버, 오버레이, 웹 화면). 실행 방법은 [whip/README.md](whip/README.md) |
| [`site/`](site) | whipgg.com 랜딩 페이지, 계정 페이지, Cloudflare Pages 워커(`site/server`), 설치 파일 빌드(`build.py`, `installer.iss`) |

## 주요 기능
- **VALORANT:** 요원 선택·인게임 정보(양 팀 티어, 최근 전적), 인스타락, 부계정 의심 표시, 파티·재대결 기록, 전적과 매치 분석, 상점·스킨, 경기 결과 카드, 지도 지역 이름
- **League of Legends:** 챔피언 선택·매치업 빌드(OP.GG), 자동 수락·밴·픽, 대기열 컨트롤, 실시간 게임 화면, 재대결 기록, 프로필
- **공통:** 휴대폰 연결, 채팅 애니메이션(승인제), 자동 업데이트

## 빌드
`python site/build.py`는 `whip/build.txt`, `site/public/whip-app.zip`, `site/public/version.json`을 만들고 Inno Setup(`ISCC`)이 있으면 설치 파일도 만듭니다. 이 산출물은 저장소에 포함하지 않습니다.

## 서버(whipgg.com)
`site/server/_worker.js`는 Cloudflare Pages 워커입니다. 비밀값은 코드에 없고 환경 변수로 받습니다: `GOOGLE_CLIENT_ID`, `ADMIN_EMAIL`, `CF_ZONE_ID`, `BASE_DOMAIN`, 비밀 `CF_TOKEN`. 데이터베이스 스키마는 `site/server/schema.sql`입니다.

## 주의
- Riot Games와 관계없는 비공식 프로젝트입니다. VALORANT, League of Legends는 Riot Games의 상표입니다.
- 인스타락, 자동 밴·픽, 자동 수락, 상대 정보 표시, 채팅 애니메이션은 Riot 약관상 제재(계정 정지 포함) 대상이 될 수 있습니다. 사용에 따른 책임은 사용자에게 있습니다. 자동화 기능은 기본값이 모두 꺼져 있습니다.
