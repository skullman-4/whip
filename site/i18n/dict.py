# key = normalized Korean textContent of the unit; value = (en, zh, ja, fr) innerHTML
D = {}
def t(k, en, zh, ja, fr): D[k] = (en, zh, ja, fr)

t("기능","Features","功能","機能","Fonctionnalités")
t("설치","Install","安装","インストール","Installation")
t("주의사항","Notice","注意事项","注意事項","Avertissement")
t("계정","Account","账户","アカウント","Compte")
t("다운로드","Download","下载","ダウンロード","Télécharger")
t("남들보다앞서나가세요","Get ahead<br><em>of everyone else</em>","领先<br><em>别人一步</em>","誰よりも<br><em>一歩先へ</em>","Prenez de l'avance<br><em>sur les autres</em>")
t("VALORANT와 리그 오브 레전드의 전적, 상점, 인게임 정보를 내 PC에서 바로 보는 프로그램이에요.",
  "See your VALORANT and League of Legends stats, shop and in-game info right on your PC.",
  "在你的电脑上直接查看 VALORANT 与英雄联盟的战绩、商店和游戏内信息。",
  "VALORANT とリーグ・オブ・レジェンドの戦績・ショップ・ゲーム内情報を、PC でそのまま確認できます。",
  "Consultez directement sur votre PC vos stats, la boutique et les infos en jeu de VALORANT et League of Legends.")
t("Windows용 다운로드","Download for Windows","下载 Windows 版","Windows 版をダウンロード","Télécharger pour Windows")
t("기능 둘러보기 ↓","Explore features ↓","浏览功能 ↓","機能を見る ↓","Voir les fonctionnalités ↓")
t("무료","Free","免费","無料","Gratuit")
t("BUILD상대 기준 추천","<b>BUILD</b><small>Matchup-based picks</small>","<b>BUILD</b><small>按对手推荐</small>","<b>BUILD</b><small>相手に合わせた推奨</small>","<b>BUILD</b><small>Selon l'adversaire</small>")
t("PICK챔피언 선택","<b>PICK</b><small>Champion select</small>","<b>PICK</b><small>英雄选择</small>","<b>PICK</b><small>チャンピオン選択</small>","<b>PICK</b><small>Sélection des champions</small>")
t("REVIEW종료 분석","<b>REVIEW</b><small>Post-game analysis</small>","<b>REVIEW</b><small>赛后分析</small>","<b>REVIEW</b><small>試合後の分析</small>","<b>REVIEW</b><small>Analyse post-partie</small>")
t("원","KRW","韩元","ウォン","KRW")
t("가격 · 광고 없음","Price · No ads","价格 · 无广告","価格 · 広告なし","Prix · Sans publicité")
t("MIT · GitHub에서 보기 ↗","MIT · View on GitHub ↗","MIT · 在 GitHub 查看 ↗","MIT · GitHub で見る ↗","MIT · Voir sur GitHub ↗")
t("수집하는 개인정보","Personal data collected","收集的个人信息","収集する個人情報","Données personnelles collectées")
t("설치 파일 크기","Installer size","安装包大小","インストーラーのサイズ","Taille de l'installateur")
t("VALORANT전적 · 인게임 · 자동화","<b>VALORANT</b><small>Stats · In-game · Automation</small><i></i>","<b>VALORANT</b><small>战绩 · 游戏内 · 自动化</small><i></i>","<b>VALORANT</b><small>戦績 · ゲーム内 · 自動化</small><i></i>","<b>VALORANT</b><small>Stats · En jeu · Automatisation</small><i></i>")
t("전적과 매치 분석","Stats & match analysis","战绩与对局分析","戦績と試合分析","Stats et analyse de match")
t("랭크 게임 기록, RR 변화, ACS·ADR·헤드샷, 라운드 흐름과 오늘의 승패까지 한 화면에서 봐요.",
  "Ranked history, RR changes, ACS·ADR·headshots, round flow and today's wins and losses, all on one screen.",
  "排位记录、RR 变化、ACS·ADR·爆头率、回合走势以及今日胜负，一屏尽览。",
  "ランク戦の履歴、RR の変動、ACS・ADR・ヘッドショット、ラウンドの流れ、今日の勝敗まで 1 画面で確認できます。",
  "Historique classé, variations de RR, ACS·ADR·headshots, déroulé des rounds et victoires/défaites du jour sur un seul écran.")
t("요원 선택 · 인게임 정보","Agent select · In-game info","选择特工 · 游戏内信息","エージェント選択 · ゲーム内情報","Sélection d'agent · Infos en jeu")
t("양 팀 티어, 최고 티어, 최근 5경기, 스킨을 요원 선택 중에도 게임 위 오버레이와 웹 화면에서 확인해요.",
  "See both teams' ranks, peak ranks, last 5 matches and skins, even during agent select, in the in-game overlay and the web view.",
  "双方队伍的段位、最高段位、最近 5 场对局和皮肤，选择特工时就能在游戏悬浮层与网页中查看。",
  "両チームのランク、最高ランク、直近 5 試合、スキンを、エージェント選択中でもゲーム上のオーバーレイと Web 画面で確認できます。",
  "Rangs, rangs maximum, 5 derniers matchs et skins des deux équipes, même pendant la sélection d'agent, dans l'overlay en jeu et sur la page web.")
t("인스타락","Instalock","秒锁","インスタロック","Instalock")
t("요원을 골라 두면 선택이 시작될 때 대신 확정해요. 팀원이 먼저 고르면 즐겨찾기 순서로 다음 요원을 시도해요.",
  "Pick an agent in advance and Whip locks it in when selection starts. If a teammate takes it first, it tries your favorites in order.",
  "提前选好特工，选人开始时自动锁定。如果队友先选了，会按收藏顺序尝试下一位。",
  "あらかじめエージェントを選んでおくと、選択開始時に代わって確定します。味方に先に取られたら、お気に入りの順に次を試します。",
  "Choisissez un agent à l'avance et Whip le verrouille dès le début de la sélection. Si un coéquipier le prend, il essaie vos favoris dans l'ordre.")
t("부계정 의심 표시","Smurf alert","小号嫌疑提示","サブ垢の疑い表示","Alerte smurf")
t("레벨은 낮은데 전적이 수상하게 좋은 플레이어에게 경고와 근거를 보여줘요.",
  "Flags players whose level is low but whose stats look suspiciously good, and shows why.",
  "对等级很低但战绩异常出色的玩家给出警告并说明依据。",
  "レベルは低いのに戦績が怪しいほど良いプレイヤーに、警告とその根拠を表示します。",
  "Signale les joueurs de bas niveau aux stats suspectes, avec les raisons.")
t("파티와 재대결 기록","Parties & rematch history","组队与重逢记录","パーティと再戦記録","Groupes et historique des rencontres")
t("듀오·트리오로 같이 큐 돌리는 사람을 표시하고, 과거 매치에서 만난 상대를 몇 번 만났는지 알려줘요.",
  "Shows who is queuing together as a duo or trio, and how many times you've met each player in past matches.",
  "标出双排、三排的组队玩家，并告诉你与对方在过去的对局中遇到过几次。",
  "デュオ・トリオで一緒にキューに入っている人を表示し、過去の試合で何回対戦・同チームになったかを教えます。",
  "Indique qui joue en duo ou en trio, et combien de fois vous avez croisé chaque joueur lors de matchs passés.")
t("로비 · 대기열 컨트롤","Lobby & queue controls","大厅与匹配队列控制","ロビー · キュー操作","Lobby et contrôle de la file")
t("Whip에서 파티를 확인하고 대기열을 고르고 큐를 시작하거나 취소해요.",
  "Check your party, choose a queue, and start or cancel matchmaking from Whip.",
  "在 Whip 中查看队伍、选择队列，并开始或取消匹配。",
  "Whip からパーティの確認、キューの選択、キューの開始・キャンセルができます。",
  "Consultez votre groupe, choisissez une file et lancez ou annulez la recherche depuis Whip.")
t("경기 결과 카드","Match result card","对局结果卡片","試合結果カード","Carte de résultat")
t("경기가 끝나면 등급과 주요 기록을 바로 보여 줘요. 원하는 곳으로 옮길 수 있어요.",
  "When a match ends, it shows your grade and key stats right away. You can move it wherever you like.",
  "对局结束后立即显示评级和主要数据，还可以拖到你喜欢的位置。",
  "試合が終わるとすぐにグレードと主要な記録を表示します。好きな位置に移動できます。",
  "À la fin du match, votre note et vos stats clés s'affichent aussitôt. Vous pouvez la déplacer où vous voulez.")
t("상점과 스킨","Shop & skins","商店与皮肤","ショップとスキン","Boutique et skins")
t("오늘의 상점, 번들, 야시장, 잔액을 확인하고 로드아웃 프리셋을 저장해요.",
  "Check today's shop, bundles, the Night Market and your balance, and save loadout presets.",
  "查看今日商店、礼包、黑市和余额，并保存装备预设。",
  "今日のショップ、バンドル、ナイトマーケット、残高を確認し、ロードアウトのプリセットを保存できます。",
  "Consultez la boutique du jour, les lots, le Marché de nuit et votre solde, et enregistrez des équipements prédéfinis.")
t("지도 지역 이름베타","Map callouts<span class=\"tag\">Beta</span>","地图区域名称<span class=\"tag\">测试版</span>","マップの地名表示<span class=\"tag\">ベータ</span>","Noms de zones<span class=\"tag\">Bêta</span>")
t("미니맵과 큰 지도 위에 지역 이름을 띄워요. 처음 한 번 위치를 맞춰야 해요.",
  "Shows area names on the minimap and the big map. You need to align it once the first time.",
  "在小地图和大地图上显示区域名称。首次使用需要校准一次位置。",
  "ミニマップと大きなマップの上にエリア名を表示します。初回のみ位置合わせが必要です。",
  "Affiche les noms de zones sur la minicarte et la grande carte. Un réglage de position est nécessaire la première fois.")
t("LEAGUE OF LEGENDS빌드 · 자동 밴픽 · 실시간","<b>LEAGUE OF LEGENDS</b><small>Builds · Auto ban/pick · Live</small><i></i>","<b>LEAGUE OF LEGENDS</b><small>出装 · 自动禁选 · 实时</small><i></i>","<b>LEAGUE OF LEGENDS</b><small>ビルド · 自動バン/ピック · リアルタイム</small><i></i>","<b>LEAGUE OF LEGENDS</b><small>Builds · Ban/pick auto · En direct</small><i></i>")
t("챔피언 선택 · 매치업 빌드","Champion select · Matchup builds","英雄选择 · 对线出装","チャンピオン選択 · マッチアップビルド","Sélection · Builds par matchup")
t("상대 챔피언 기준(또는 전체 상대 기준) 룬, 주문, 아이템, 스킬 빌드를 보여주고 클라이언트에 바로 적용해요.",
  "Shows runes, summoner spells, items and skill order against your opponent (or against everyone) and applies them to the client in one click.",
  "按对手英雄（或针对所有对手）显示符文、召唤师技能、装备和技能加点，并直接应用到客户端。",
  "相手チャンピオン基準（または全体基準）のルーン、サモナースペル、アイテム、スキルビルドを表示し、クライアントにそのまま適用します。",
  "Affiche runes, sorts d'invocateur, objets et ordre des compétences contre votre adversaire (ou en général) et les applique au client en un clic.")
t("자동 수락 · 밴 · 픽","Auto accept · ban · pick","自动接受 · 禁用 · 选择","自動承諾 · バン · ピック","Acceptation · ban · pick auto")
t("매치 수락, 밴, 픽을 라인별 프리셋(주 1명 + 대체 2명)대로 자동 실행해요. 라인 분류와 검색도 돼요.",
  "Automatically accepts the match and bans/picks from per-lane presets (1 main + 2 backups). Lane filters and search included.",
  "按分路预设（1 个主选 + 2 个备选）自动接受对局、禁用和选择英雄，并支持分路筛选与搜索。",
  "レーンごとのプリセット（メイン 1 体 + 代替 2 体）に従って、マッチ承諾・バン・ピックを自動で行います。レーン分類と検索にも対応。",
  "Accepte la partie et bannit/choisit selon des préréglages par voie (1 principal + 2 de secours). Filtre par voie et recherche inclus.")
t("대기열과 1·2순위 라인을 고르고 큐를 시작하거나 취소해요. 파티 카드에 최근 10판 대표 챔피언이 나와요.",
  "Choose a queue and your 1st/2nd lane, then start or cancel matchmaking. Party cards show your most-played champion from the last 10 games.",
  "选择队列与第 1、2 志愿位置，并开始或取消匹配。队伍卡片会显示最近 10 场最常用的英雄。",
  "キューと第 1・第 2 希望のレーンを選んで、キューの開始・キャンセルができます。パーティカードには直近 10 試合の使用チャンピオンが表示されます。",
  "Choisissez une file et vos voies 1 et 2, puis lancez ou annulez la recherche. Les cartes de groupe montrent le champion le plus joué sur les 10 dernières parties.")
t("실시간 게임 화면","Live game view","实时对局画面","リアルタイム試合画面","Vue de la partie en direct")
t("라인별 맞대결로 챔피언, 레벨, 티어, KDA, CS 차이와 팀 킬 비교를 보여줘요.",
  "Lane-by-lane matchups with champions, levels, ranks, KDA, CS difference and a team kill comparison.",
  "按分路对位展示英雄、等级、段位、KDA、补刀差距和双方击杀对比。",
  "レーンごとの対面で、チャンピオン、レベル、ランク、KDA、CS 差、チームキル比較を表示します。",
  "Face-à-face voie par voie : champions, niveaux, rangs, KDA, écart de CS et comparaison des kills d'équipe.")
t("재대결 기록","Rematch history","重逢记录","再戦記録","Historique des rencontres")
t("과거 게임에서 같은 팀이나 상대팀으로 만난 사람을 몇 번 만났는지 알려줘요.",
  "Tells you how many times you've met a player in past games, as teammates or opponents.",
  "告诉你与某位玩家在过去的对局中作为队友或对手遇到过几次。",
  "過去の試合で、同じチームまたは相手チームとして何回会った人かを教えます。",
  "Indique combien de fois vous avez croisé un joueur lors de parties passées, comme coéquipier ou adversaire.")
t("프로필 · 게임 종료 분석","Profile · Post-game analysis","个人资料 · 赛后分析","プロフィール · 試合後の分析","Profil · Analyse post-partie")
t("내 랭크와 최근 전적(경쟁전)을 보고, 게임이 끝나면 분석을 확인해요.",
  "View your rank and recent ranked results, and check the analysis when a game ends.",
  "查看你的段位和最近的排位战绩，对局结束后查看分析。",
  "自分のランクと直近の戦績（ランク戦）を確認し、試合終了後に分析を見られます。",
  "Consultez votre rang et vos résultats classés récents, puis l'analyse à la fin de la partie.")
t("공통두 게임 모두","<b>Common</b><small>Both games</small><i></i>","<b>通用</b><small>两款游戏</small><i></i>","<b>共通</b><small>両ゲーム対応</small><i></i>","<b>Commun</b><small>Les deux jeux</small><i></i>")
t("휴대폰 연결","Phone link","手机连接","スマートフォン連携","Liaison téléphone")
t("같은 Wi-Fi의 휴대폰에서 연결 코드를 입력해 볼 수 있어요.",
  "Enter a pairing code on a phone on the same Wi-Fi to view it there.",
  "在同一 Wi-Fi 下的手机上输入连接码即可查看。",
  "同じ Wi-Fi 内のスマートフォンで接続コードを入力すると表示できます。",
  "Saisissez un code de connexion sur un téléphone connecté au même Wi-Fi pour tout voir dessus.")
t("채팅 애니메이션베타","Chat animations<span class=\"tag\">Beta</span>","聊天动画<span class=\"tag\">测试版</span>","チャットアニメーション<span class=\"tag\">ベータ</span>","Animations de chat<span class=\"tag\">Bêta</span>")
t("채팅에 그림 애니메이션을 보내요. Google 로그인 후 신청해서 승인받으면 쓸 수 있어요.",
  "Send picture animations in chat. Sign in with Google and apply; once approved, you can use it.",
  "在聊天中发送图片动画。使用 Google 登录并申请，通过审核后即可使用。",
  "チャットに絵のアニメーションを送れます。Google でログインして申請し、承認されると使えます。",
  "Envoyez des animations en images dans le chat. Connectez-vous avec Google et faites une demande ; une fois validée, vous pouvez l'utiliser.")
t("자동 업데이트","Auto update","自动更新","自動アップデート","Mise à jour automatique")
t("새 버전이 나오면 알림으로 알려 주거나, 설정에서 완전 자동으로 바꿀 수 있어요.",
  "Get notified when a new version is out, or switch to fully automatic updates in settings.",
  "有新版本时会通知你，也可以在设置中改为完全自动更新。",
  "新しいバージョンが出たら通知するか、設定で完全自動に切り替えられます。",
  "Soyez averti à la sortie d'une nouvelle version, ou passez en mise à jour entièrement automatique dans les réglages.")
t("설치 방법","How to install","安装方法","インストール方法","Installation")
t("설치 파일 실행받은 Whip-Setup.exe를 실행하세요. \"Windows의 PC 보호\" 경고가 뜨면 추가 정보 → 실행을 누르세요(서명이 없는 프로그램이라 뜨는 경고예요).",
  "<b>Run the installer</b><small>Run the downloaded <code>Whip-Setup.exe</code>. If a \"Windows protected your PC\" warning appears, click <b>More info → Run anyway</b> (it appears because the app is unsigned).</small>",
  "<b>运行安装程序</b><small>运行下载的 <code>Whip-Setup.exe</code>。如果出现“Windows 已保护你的电脑”提示，请点击<b>更多信息 → 仍要运行</b>（因为程序没有签名才会出现该提示）。</small>",
  "<b>インストーラーを実行</b><small>ダウンロードした <code>Whip-Setup.exe</code> を実行します。「Windows によって PC が保護されました」と表示されたら、<b>詳細情報 → 実行</b>をクリックしてください（署名のないプログラムのため表示されます）。</small>",
  "<b>Lancer l'installateur</b><small>Exécutez le fichier <code>Whip-Setup.exe</code> téléchargé. Si l'avertissement « Windows a protégé votre ordinateur » s'affiche, cliquez sur <b>Informations complémentaires → Exécuter quand même</b> (il apparaît car le programme n'est pas signé).</small>")
t("설치설치할 위치를 고르고 다음을 눌러요. \"바탕화면에 바로가기 만들기\"를 체크하면 W 아이콘이 생겨요.",
  "<b>Install</b><small>Choose where to install and click <b>Next</b>. If you check \"Create a desktop shortcut\", a <code>W</code> icon appears.</small>",
  "<b>安装</b><small>选择安装位置并点击<b>下一步</b>。勾选“创建桌面快捷方式”后会出现 <code>W</code> 图标。</small>",
  "<b>インストール</b><small>インストール先を選んで<b>次へ</b>をクリックします。「デスクトップにショートカットを作成する」にチェックすると <code>W</code> アイコンができます。</small>",
  "<b>Installer</b><small>Choisissez l'emplacement puis cliquez sur <b>Suivant</b>. Si vous cochez « Créer un raccourci sur le bureau », une icône <code>W</code> apparaît.</small>")
t("실행바탕화면의 Whip 아이콘을 누르면 브라우저에 화면이 열려요. 처음 실행할 때 필요한 구성 요소가 없으면 설치할지 물어봐요.",
  "<b>Run</b><small>Click the <code>Whip</code> icon on your desktop and the screen opens in your browser. On first launch it asks whether to install any missing components.</small>",
  "<b>运行</b><small>点击桌面上的 <code>Whip</code> 图标，浏览器中会打开界面。首次运行时如果缺少必要组件，会询问是否安装。</small>",
  "<b>起動</b><small>デスクトップの <code>Whip</code> アイコンをクリックすると、ブラウザーに画面が開きます。初回起動時に必要なコンポーネントがなければ、インストールするか確認されます。</small>",
  "<b>Lancer</b><small>Cliquez sur l'icône <code>Whip</code> du bureau : l'interface s'ouvre dans le navigateur. Au premier lancement, il vous demande s'il faut installer les composants manquants.</small>")
t("(선택) 자동 실행 설치설치 폴더의 app\\install.bat을 실행하면 로그인할 때 관리자 권한으로 자동 시작돼요. 오버레이 키가 안 먹을 때 필요해요.",
  "<b>(Optional) Install auto-start</b><small>Run <code>app\\install.bat</code> in the install folder to start Whip automatically with administrator rights at login. Needed if the overlay hotkey doesn't work.</small>",
  "<b>（可选）安装自动启动</b><small>运行安装文件夹中的 <code>app\\install.bat</code>，即可在登录时以管理员权限自动启动。悬浮层快捷键无效时需要此步骤。</small>",
  "<b>（任意）自動起動の設定</b><small>インストールフォルダーの <code>app\\install.bat</code> を実行すると、ログイン時に管理者権限で自動的に起動します。オーバーレイのキーが効かないときに必要です。</small>",
  "<b>(Facultatif) Démarrage automatique</b><small>Exécutez <code>app\\install.bat</code> dans le dossier d'installation pour lancer Whip automatiquement avec les droits administrateur à l'ouverture de session. Utile si le raccourci de l'overlay ne répond pas.</small>")
t("오버레이는 게임 화면 모드가 '테두리 없는 창' 또는 '창 모드'일 때만 보여요.",
  "The overlay only shows when the game's display mode is 'Borderless' or 'Windowed'.",
  "悬浮层仅在游戏显示模式为“无边框窗口”或“窗口模式”时显示。",
  "オーバーレイは、ゲームの表示モードが「ボーダーレス ウィンドウ」または「ウィンドウ」のときだけ表示されます。",
  "L'overlay ne s'affiche que si le mode d'affichage du jeu est « Fenêtré sans bordure » ou « Fenêtré ».")
t("쓰기 전에 꼭 읽어 주세요","Please read before using","使用前请务必阅读","ご使用前に必ずお読みください","À lire avant d'utiliser")
t("Whip은 Riot Games와 관계없는 비공식 프로그램이에요. 인스타락, 자동 밴·픽, 자동 수락, 상대 정보 표시, 채팅 애니메이션은 Riot 약관상 제재(계정 정지 포함) 대상이 될 수 있어요. 사용에 따른 책임은 사용자에게 있어요. 자동화 기능은 기본으로 모두 꺼져 있어요.",
  "Whip is an <b>unofficial program</b> not affiliated with Riot Games. Instalock, auto ban/pick, auto accept, enemy info display and chat animations <b>may violate Riot's terms and could lead to penalties (including account suspension).</b> You use them at your own risk. All automation features are off by default.",
  "Whip 是与 Riot Games 无关的<b>非官方程序</b>。秒锁、自动禁选、自动接受、对手信息显示和聊天动画<b>可能违反 Riot 的条款而受到处罚（包括封号）。</b>使用风险由用户自行承担。所有自动化功能默认均为关闭。",
  "Whip は Riot Games とは無関係の<b>非公式プログラム</b>です。インスタロック、自動バン・ピック、自動承諾、相手情報の表示、チャットアニメーションは、<b>Riot の規約により処分（アカウント停止を含む）の対象になる可能性があります。</b>利用による責任は利用者にあります。自動化機能はすべて初期状態でオフです。",
  "Whip est un <b>programme non officiel</b> sans lien avec Riot Games. L'instalock, le ban/pick automatique, l'acceptation automatique, l'affichage des infos adverses et les animations de chat <b>peuvent enfreindre les conditions de Riot et entraîner des sanctions (y compris la suspension du compte).</b> Vous les utilisez à vos risques. Toutes les fonctions d'automatisation sont désactivées par défaut.")
t("내 정보는 어디로 가나요","Where does my data go?","我的信息会去哪里","自分の情報はどこへ行く？","Où vont mes données ?")
t("내 PC에 저장","Stored on your PC","保存在你的电脑","PC に保存","Stocké sur votre PC")
t("설정과 기록은 %LOCALAPPDATA%\\Whip에 저장돼요. 앱이 만든 사람에게 게임 정보를 보내는 기능은 없어요. 채팅 모션을 신청하면 Google 계정의 이메일·이름과 남긴 말을 저장하고, 계정 페이지에서 삭제할 수 있어요.",
  "Settings and records are saved in <code>%LOCALAPPDATA%\\Whip</code>. The app has no feature that sends your game data to its creator. If you apply for chat animations, your Google account email, name and message are stored, and you can delete them on the <a href=\"account.html\" style=\"color:var(--accent)\">account page</a>.",
  "设置和记录保存在 <code>%LOCALAPPDATA%\\Whip</code>。应用没有将游戏信息发送给开发者的功能。申请聊天动画时，会保存你的 Google 账户邮箱、名称和留言，可在<a href=\"account.html\" style=\"color:var(--accent)\">账户页面</a>删除。",
  "設定と記録は <code>%LOCALAPPDATA%\\Whip</code> に保存されます。アプリが作者にゲーム情報を送る機能はありません。チャットアニメーションを申請すると、Google アカウントのメールアドレス・名前と入力したメッセージを保存し、<a href=\"account.html\" style=\"color:var(--accent)\">アカウントページ</a>から削除できます。",
  "Les réglages et l'historique sont enregistrés dans <code>%LOCALAPPDATA%\\Whip</code>. L'application n'envoie aucune donnée de jeu à son créateur. Si vous demandez les animations de chat, l'e-mail et le nom de votre compte Google ainsi que votre message sont conservés, et vous pouvez les supprimer sur la <a href=\"account.html\" style=\"color:var(--accent)\">page du compte</a>.")
t("외부 연결","External connections","外部连接","外部への接続","Connexions externes")
t("게임 정보를 위해 Riot, valorant-api.com, Community Dragon, Data Dragon, OP.GG에 연결해요. 번역을 켜면 채팅 내용이 Google 번역으로, 채팅 애니메이션을 연결하면 whipgg.com과 Let's Encrypt에 연결해요.",
  "To get game data it connects to Riot, valorant-api.com, Community Dragon, Data Dragon and OP.GG. If you turn on translation, chat text goes to Google Translate; if you connect chat animations, it connects to whipgg.com and Let's Encrypt.",
  "为获取游戏信息，会连接 Riot、valorant-api.com、Community Dragon、Data Dragon 和 OP.GG。开启翻译后聊天内容会发送到 Google 翻译；连接聊天动画则会连接 whipgg.com 和 Let's Encrypt。",
  "ゲーム情報の取得のため、Riot、valorant-api.com、Community Dragon、Data Dragon、OP.GG に接続します。翻訳をオンにするとチャット内容が Google 翻訳に送られ、チャットアニメーションを連携すると whipgg.com と Let's Encrypt に接続します。",
  "Pour obtenir les données de jeu, il se connecte à Riot, valorant-api.com, Community Dragon, Data Dragon et OP.GG. Si vous activez la traduction, le texte du chat est envoyé à Google Traduction ; si vous connectez les animations de chat, il se connecte à whipgg.com et Let's Encrypt.")
t("지금 바로 시작하세요","Get started now","立即开始","今すぐ始めましょう","Commencez dès maintenant")
t("Windows 10 · 11 · 무료 · 내 PC에서 실행돼요.","Windows 10 · 11 · Free · Runs on your own PC.","Windows 10 · 11 · 免费 · 在你的电脑上运行。","Windows 10 · 11 · 無料 · お使いの PC で動作します。","Windows 10 · 11 · Gratuit · Fonctionne sur votre propre PC.")
t("계정 · 로그인","Account · Sign in","账户 · 登录","アカウント · ログイン","Compte · Connexion")
t("개인정보처리방침","Privacy Policy","隐私政策","プライバシーポリシー","Politique de confidentialité")
# privacy.html
t("시행일: 2026년 12월 23일","Effective: December 23, 2026","生效日期：2026 年 12 月 23 日","施行日：2026 年 12 月 23 日","En vigueur : 23 décembre 2026")
t("무엇을 저장하나요","What is stored","保存哪些信息","何を保存しますか","Ce qui est enregistré")
t("채팅 모션을 신청하려고 Google로 로그인하면: Google 계정 식별자, 이메일, 이름, 신청할 때 남긴 말, 신청·승인 상태",
  "If you sign in with Google to apply for chat animations: your Google account ID, email, name, the message you left, and your application/approval status",
  "为申请聊天动画而使用 Google 登录时：Google 账户标识符、邮箱、名称、申请时留下的留言、申请与审核状态",
  "チャットアニメーションを申請するために Google でログインした場合：Google アカウント識別子、メールアドレス、名前、申請時のメッセージ、申請・承認の状態",
  "Si vous vous connectez avec Google pour demander les animations de chat : identifiant du compte Google, e-mail, nom, message laissé lors de la demande, état de la demande/validation")
t("로그인 유지와 PC 연결에 쓰는 임의의 토큰(해시로만 저장), 인증서 발급 요청 시각",
  "Random tokens used to keep you signed in and to link your PC (stored only as hashes), and the time of certificate requests",
  "用于保持登录和连接电脑的随机令牌（仅以哈希形式保存），以及证书申请时间",
  "ログイン維持と PC 連携に使うランダムなトークン（ハッシュとしてのみ保存）、証明書発行リクエストの時刻",
  "Jetons aléatoires servant à maintenir la connexion et à lier votre PC (stockés uniquement sous forme de hachage), et l'heure des demandes de certificat")
t("게임 정보, 채팅 내용, Google 비밀번호는 받지 않아요. Whip 앱의 설정과 기록은 사용자의 PC에만 저장돼요.",
  "We do not receive game data, chat content or your Google password. The Whip app's settings and records are stored only on your PC.",
  "我们不会接收游戏信息、聊天内容或 Google 密码。Whip 应用的设置和记录仅保存在你的电脑上。",
  "ゲーム情報、チャット内容、Google のパスワードは受け取りません。Whip アプリの設定と記録は、お使いの PC にのみ保存されます。",
  "Nous ne recevons ni les données de jeu, ni le contenu du chat, ni votre mot de passe Google. Les réglages et l'historique de l'application Whip restent uniquement sur votre PC.")
t("어디에 쓰나요","How it is used","用途","利用目的","Utilisation")
t("신청을 확인해 승인하고, 승인된 사람의 PC에 인증서를 발급하는 데만 써요. 판매하거나 광고에 쓰지 않아요.",
  "Used only to review and approve applications and to issue certificates to approved users' PCs. It is never sold or used for advertising.",
  "仅用于审核并批准申请，以及为获批用户的电脑签发证书。不会出售，也不会用于广告。",
  "申請の確認と承認、および承認された方の PC への証明書発行にのみ使用します。販売や広告には使用しません。",
  "Utilisé uniquement pour examiner et valider les demandes et pour délivrer des certificats aux PC des utilisateurs approuvés. Jamais vendu ni utilisé pour la publicité.")
t("어디에 보관되고 누가 보나요","Where it is kept and who can see it","保存在哪里、谁可以查看","保管場所と閲覧できる人","Où c'est conservé et qui y a accès")
t("Cloudflare의 데이터베이스에 보관되고 Whip 개발자가 신청 목록을 볼 수 있어요. 로그인에는 Google, 인증서 발급에는 Let's Encrypt를 거쳐요. 발급된 인증서의 주소(임의의 문자열.u.whipgg.com)는 공개 인증서 기록에 남아요.",
  "It is kept in a Cloudflare database and the Whip developer can see the list of applications. Sign-in goes through Google and certificate issuance through Let's Encrypt. The address on an issued certificate (random-string.u.whipgg.com) is recorded in public certificate logs.",
  "信息保存在 Cloudflare 的数据库中，Whip 开发者可以查看申请列表。登录经由 Google，证书签发经由 Let's Encrypt。已签发证书的地址（随机字符串.u.whipgg.com）会记录在公开的证书日志中。",
  "情報は Cloudflare のデータベースに保管され、Whip の開発者が申請一覧を閲覧できます。ログインは Google、証明書の発行は Let's Encrypt を経由します。発行された証明書のアドレス（ランダムな文字列.u.whipgg.com）は、公開の証明書ログに残ります。",
  "Les données sont conservées dans une base Cloudflare et le développeur de Whip peut consulter la liste des demandes. La connexion passe par Google et la délivrance des certificats par Let's Encrypt. L'adresse d'un certificat délivré (chaîne-aléatoire.u.whipgg.com) figure dans les journaux publics de certificats.")
t("삭제","Deletion","删除","削除","Suppression")
t("계정 페이지의 \"계정 삭제\"를 누르면 저장된 계정 정보와 신청 기록, 토큰이 바로 삭제돼요. 로그인 쿠키는 로그아웃하거나 30일이 지나면 만료돼요.",
  "Click \"Delete account\" on the <a href=\"account.html\">account page</a> and your stored account info, application records and tokens are deleted immediately. The sign-in cookie expires when you log out or after 30 days.",
  "在<a href=\"account.html\">账户页面</a>点击“删除账户”，已保存的账户信息、申请记录和令牌会立即删除。登录 Cookie 会在退出登录或 30 天后过期。",
  "<a href=\"account.html\">アカウントページ</a>で「アカウント削除」を押すと、保存されたアカウント情報、申請記録、トークンがただちに削除されます。ログイン用 Cookie はログアウトするか 30 日後に失効します。",
  "Cliquez sur « Supprimer le compte » sur la <a href=\"account.html\">page du compte</a> : les informations du compte, les demandes et les jetons enregistrés sont supprimés immédiatement. Le cookie de connexion expire à la déconnexion ou après 30 jours.")

t("Discord 서버","Discord server","Discord 服务器","Discordサーバー","Serveur Discord")
t("커뮤니티 참여하기","Join the community","加入社区","コミュニティに参加","Rejoindre la communauté")
t("문의하기","Contact us","联系我们","お問い合わせ","Nous contacter")
t("질문, 문제 신고, 의견을 남겨 주세요. 답장이 필요하면 이메일이나 연락 방법을 적어 주세요.","Leave a question, bug report or feedback. If you want a reply, add your email or another way to reach you.","请留下问题、故障反馈或意见。需要回复的话，请填写邮箱或其他联系方式。","質問、不具合の報告、ご意見をお寄せください。返信が必要な場合は、メールアドレスや連絡方法を書いてください。","Laissez une question, un signalement de problème ou un avis. Pour recevoir une réponse, indiquez votre e-mail ou un autre moyen de vous joindre.")
t("이름 (선택)","Name (optional)","姓名（可选）","お名前（任意）","Nom (facultatif)")
t("이메일 (선택)","Email (optional)","邮箱（可选）","メールアドレス（任意）","E-mail (facultatif)")
t("다른 연락 방법 (선택)","Other contact (optional)","其他联系方式（可选）","その他の連絡方法（任意）","Autre contact (facultatif)")
t("메시지","Message","消息","メッセージ","Message")
t("보내기","Send","发送","送信","Envoyer")
t("닫기","Close","关闭","閉じる","Fermer")
t('사이트 오른쪽 아래 문의 창에 적은 이름, 이메일, 연락 방법, 메시지는 답변을 위해서만 저장해요. 요청하면 삭제해요. 문의나 PC 연결을 반복해서 보내는 것을 막으려고, 접속 주소를 서버의 비밀 값과 섞어 되돌릴 수 없게 변환한 값만 남기고 하루가 지나면 지워요. 문의 알림을 켜 두어서, 적어 주신 이름, 이메일, 연락 방법, 메시지는 개발자의 Discord 채널로도 전달돼요.',
  "The name, email, contact details and message you enter in the contact window at the bottom right of the site are stored only to reply to you, and deleted on request. To stop repeated contact messages or PC link requests, only a one-way scrambled form of the connecting address, mixed with a secret held by the server, is kept, and it is erased after a day. Contact notifications are turned on, so the name, email, contact details and message you enter are also sent to the developer's Discord channel.",
  '你在网站右下角联系窗口中填写的姓名、邮箱、联系方式和消息，仅用于回复你，应你的要求会删除。为防止反复发送联系消息或电脑连接请求，只保留连接地址与服务器密钥混合后经不可逆转换的值，并在一天后删除。由于开启了联系通知，你填写的姓名、邮箱、联系方式和消息也会发送到开发者的 Discord 频道。',
  'サイト右下のお問い合わせ画面に入力したお名前、メールアドレス、連絡方法、メッセージは、返信のためにのみ保存し、ご希望があれば削除します。お問い合わせや PC 連携の繰り返し送信を防ぐため、接続元アドレスをサーバーの秘密の値と混ぜて元に戻せない形に変換した値だけを保持し、1日経つと削除します。お問い合わせ通知を有効にしているため、入力したお名前、メールアドレス、連絡方法、メッセージは開発者の Discord チャンネルにも送られます。',
  "Le nom, l'e-mail, les coordonnées et le message saisis dans la fenêtre de contact en bas à droite du site sont conservés uniquement pour vous répondre, et supprimés sur demande. Pour éviter l'envoi répété de messages ou de demandes de liaison d'un PC, seule une version irréversiblement brouillée de l'adresse de connexion, mélangée à un secret du serveur, est conservée, puis effacée au bout d'un jour. Les notifications de contact étant activées, le nom, l'e-mail, les coordonnées et le message saisis sont aussi envoyés au salon Discord du développeur.")
# attributes / title / meta
A = {}
def a(k, en, zh, ja, fr): A[k] = (en, zh, ja, fr)
a("경기 결과 카드 예시","Match result card example","对局结果卡片示例","試合結果カードの例","Exemple de carte de résultat")
a("게임 선택","Choose game","选择游戏","ゲーム選択","Choisir le jeu")
a("Whip 한눈에 보기","Whip at a glance","Whip 一览","Whip を一目で","Whip en un coup d'œil")
a("whipgg — VALORANT · LoL 로컬 도우미 | Whip","whipgg — VALORANT · LoL Local Companion | Whip","whipgg — VALORANT · LoL 本地助手 | Whip","whipgg — VALORANT · LoL ローカルアシスタント | Whip","whipgg — Assistant local VALORANT · LoL | Whip")
a("VALORANT와 리그 오브 레전드를 위한 로컬 도우미. 전적, 상점, 인게임 오버레이.","A local companion for VALORANT and League of Legends. Stats, shop and in-game overlay.","面向 VALORANT 和英雄联盟的本地助手。战绩、商店、游戏内悬浮层。","VALORANT とリーグ・オブ・レジェンドのためのローカルアシスタント。戦績、ショップ、ゲーム内オーバーレイ。","Un assistant local pour VALORANT et League of Legends. Stats, boutique et overlay en jeu.")
a("Whip 개인정보처리방침","Whip Privacy Policy","Whip 隐私政策","Whip プライバシーポリシー","Politique de confidentialité de Whip")

a("문의하기","Contact us","联系我们","お問い合わせ","Nous contacter")
a("닫기","Close","关闭","閉じる","Fermer")
a("예: Discord 아이디","e.g. Discord ID","例如：Discord ID","例：Discord ID","ex. : identifiant Discord")

t("2026년 12월 23일 전에 설치했다면 새 설치 파일로 다시 설치해 주세요. 자동 실행을 쓰셨다면 app\\install.bat도 다시 실행해 주세요. 보안이 강화됐어요.",
  "If you installed Whip before December 23, 2026, please install it again with the new setup file. If you use automatic start, run <code>app\\install.bat</code> again too. Security has been strengthened.",
  "如果你在 2026 年 12 月 23 日之前安装过，请用新的安装文件重新安装。如果使用了开机自动启动，请同时重新运行 <code>app\\install.bat</code>。安全性已加强。",
  "2026年12月23日より前にインストールした場合は、新しいインストーラーで再インストールしてください。自動起動を使っている場合は <code>app\\install.bat</code> も再実行してください。セキュリティを強化しました。",
  "Si vous avez installé Whip avant le 23 décembre 2026, réinstallez-le avec le nouveau fichier d'installation. Si vous utilisez le démarrage automatique, relancez aussi <code>app\\install.bat</code>. La sécurité a été renforcée.")
t("페이지를 찾을 수 없어요","Page not found","找不到页面","ページが見つかりません","Page introuvable")

t("2026년 12월 23일 전에 설치했다면 새 설치 파일로 다시 설치해 주세요. 보안이 강화됐어요.",
  "If you installed Whip before December 23, 2026, please install it again with the new setup file. Security has been strengthened.",
  "如果你在 2026 年 12 月 23 日之前安装过，请用新的安装文件重新安装。安全性已加强。",
  "2026年12月23日より前にインストールした場合は、新しいインストーラーで再インストールしてください。セキュリティを強化しました。",
  "Si vous avez installé Whip avant le 23 décembre 2026, réinstallez-le avec le nouveau fichier d'installation. La sécurité a été renforcée.")
t("(선택) 자동 실행","(Optional) Automatic start","（可选）开机自动启动","（任意）自動起動","(Facultatif) Démarrage automatique")
t('설치할 때 "자동 실행"을 체크해 두면(기본으로 체크돼요) 로그인할 때 관리자 권한으로 자동 시작돼요. Python이 없으면 함께 설치해요.',
  "If \"automatic start\" stays checked during setup (it is by default), Whip starts with admin rights when you sign in. Python is installed too if it is missing.",
  "安装时保持勾选“自动启动”（默认勾选），登录时 Whip 会以管理员权限自动启动。如果没有 Python，会一并安装。",
  "インストール時に「自動起動」にチェックを入れたままにすると（初期設定でオン）、ログイン時に管理者権限で自動起動します。Python がない場合は一緒にインストールします。",
  "Si « démarrage automatique » reste coché pendant l'installation (c'est le cas par défaut), Whip démarre avec les droits d'administrateur à l'ouverture de session. Python est installé aussi s'il manque.")
