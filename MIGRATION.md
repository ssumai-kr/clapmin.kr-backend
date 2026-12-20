# EC2 → Lightsail 이전 런북 (clapmin.kr-backend)

목적: 현재 AWS EC2(서울) + Elastic IP + EBS 구성을 **Lightsail 단일 번들**로 옮겨
월 비용을 줄인다. **코드 변경은 없다.** nginx + systemd + uvicorn + SQLite 구성을 그대로 옮긴다.

| | 현재 (EC2) | 이전 후 (Lightsail) |
|---|---|---|
| 컴퓨트 | t2/t3.micro 온디맨드 ~$9.5/월 (추정) | Micro 1GB 번들 $7/월 (추정) |
| 퍼블릭 IPv4 | Elastic IP ~$3.65/월 | **번들 포함** |
| 디스크 | EBS 별도 과금 ~$0.7~2.8/월 (추정) | 40GB SSD 번들 포함 |
| 전송량 | 월 100GB 무료 | 2TB 번들 포함 |
| **합계(추정)** | **~$14~17/월** | **~$7/월** |

> 모든 금액은 **추정치**다. 번들 가격과 리전별 차이는 Lightsail 콘솔에서 최종 확인할 것.

---

## ✅ 이전 완료 (2026-12-20)

이 런북대로 이전을 마쳤다. 아래가 **실제 수행 결과**이며, 본문의 `<NEW_IP>`는 이 값으로 읽으면 된다.

| | 실제 값 |
|---|---|
| Lightsail 인스턴스 | `clapmin-backend` · 서울 Zone A · General purpose Micro 1GB ($7/월) |
| 고정 IP | **`43.202.203.232`** (`clapmin-backend-ip`) |
| OS / Python | **Ubuntu 24.04.5 LTS / Python 3.12.3** — 기존 서버는 26.04 / 3.14.4였다. `requirements.txt`의 핀된 버전 전부 3.12에서 정상 설치·동작 |
| SSH 키 | `~/Documents/pem/clapmin-lightsail.pem` (기존 서버용 `clapmin-backend-key.pem`와 별개) |
| 방화벽 | Lightsail 콘솔에서 22/80/443 개방. **ufw는 비활성으로 뒀다** — 기존 서버도 inactive였고, 콘솔 방화벽과 중복이라 잠금 위험만 늘기 때문. **4-1의 ufw 3줄은 건너뛴다** |
| DNS 전환 | hosting.co.kr에서 `api` A 레코드를 `3.39.191.48` → `43.202.203.232`. TTL이 이미 180초여서 **2절(TTL 낮추기)은 불필요했다** |
| 다운타임 | **없음.** 5절 인증서 선복사 덕에 전환 즉시 HTTPS가 떴다 |
| 데이터 | 4 posts / 69 views / 2 likes — 전환 전후 일치 |
| 백업 자동화 | `/home/ubuntu/backup-db.sh` + 크론 **매일 04:00 KST** (서버 시간대를 `Asia/Seoul`로 변경). 최근 14개 보관 |

실 도메인 기준 검증: HTTPS 200 · TLS 검증 통과 · `/api/posts` 4건 · HTTP→HTTPS 301 ·
CORS `https://clapmin.kr` 허용 · 인증서 2027-03-19까지 · certbot 갱신 타이머 enabled.

> **남은 일: 9절(기존 EC2 정리).** 기존 인스턴스(`3.39.191.48`)는 롤백용으로 아직 가동 중이며,
> 정리하기 전까지 두 서버 요금이 함께 나간다. 월 $7로 실제로 내려가는 시점은 9절을 마친 뒤다.

> **백업 주의:** 서버 안의 `~/backups/`는 인스턴스와 함께 사라진다. 로컬 사본은
> `~/Desktop/PersonalProject/clapmin/backups/`에 있다(`clapmin.db.2026-12-17-183404`,
> `clapmin.db.2026-12-20-202124`). 주기적으로 내려받아야 진짜 백업이다.

---

## 0. 사전 확인 — 현재 운영 서버의 실제 상태

조사 시점(2026-12-17) 기준으로 **`DEPLOY.md`의 설명과 실제 서버가 다른 부분이 있다.**
아래가 실제 값이고, 이 런북은 실제 값을 기준으로 쓰였다.

| 항목 | `DEPLOY.md`의 가정 | **실제 서버** |
|---|---|---|
| 배포 경로 | `/home/ubuntu/clapmin-backend` | **`/home/ubuntu/clapmin.kr-backend`** |
| OS | Ubuntu 24.04 LTS | **Ubuntu 26.04 LTS** |
| Python | (명시 없음) | **3.14.4** |
| systemd 유닛 | `EnvironmentFile=`, `--workers 2`, `Group=ubuntu` 포함 | **셋 다 없음.** 워커 1개로 동작 중 |
| 런타임 | — | **Python만. Node.js는 설치돼 있지 않다** |
| 아키텍처 | — | x86_64 |
| 메모리 | — | 908MB 중 약 413MB 사용 |

추가 관찰:
- 서버의 `.env` 첫 줄에 `cat > .env << 'EOF'` 라는 **히어독 찌꺼기 한 줄이 섞여 있다.**
  `python-dotenv`가 `=` 없는 줄을 무시해서 지금은 동작에 문제가 없지만, 옮길 때 이 줄은 지울 것.
- `crontab`이 비어 있고 `~/backups/`에는 2026-08-10자 백업 하나뿐 → **자동 백업이 없다.** (8절 참고)
- `projects` 테이블은 **0행**이다. 사이트의 프로젝트 목록은 프론트엔드
  `src/data/projects.ts` 하드코딩 폴백에서 나오고 있다. 이전 범위와는 무관하지만 알고 있을 것.

> **⚠️ Lightsail 번들 선택 근거 정정**
> "$5 Nano는 Node 빌드 시 OOM 위험"이라는 사유로 Micro 1GB를 골랐는데, **이 서버에는 Node가 없다.**
> 프론트엔드 빌드는 Vercel에서 돌고, 이 서버는 uvicorn 한 개만 띄운다.
> 다만 현재 908MB 중 413MB를 쓰고 있어 512MB Nano는 실제로 빠듯하므로,
> **Micro 1GB 선택 자체는 그대로 타당하다.** 근거만 "현재 사용량 413MB + 여유"로 바꿔 읽으면 된다.

---

## 1. DB 백업 — 가장 먼저 (이미 완료)

이전 작업과 무관하게 **운영 DB 백업이 최우선**이다. 2026-12-17에 확보해 뒀다:

```
/Users/clapmin/Desktop/PersonalProject/clapmin/backups/clapmin.db.2026-12-17-183404
```

- 1,425,408 bytes, `PRAGMA integrity_check` → `ok`
- posts 4행 / projects 0행 / users 2행, 누적 조회수 68 · 좋아요 2
- 운영 중 쓰기와 겹쳐 깨지지 않도록 `sqlite3` backup API로 일관된 스냅샷을 떠서 받았다

> 이 파일은 레포 **바깥**에 있다(`.gitignore`가 `*.db`를 막고 있기도 하다). 레포 안으로 옮기지 말 것.

조회수/좋아요는 계속 쌓이므로, **실제 컷오버 직전에 6절에서 한 번 더 받는다.**

---

## 2. DNS TTL 낮추기 — 컷오버 **최소 하루 전**

전환 당일에 TTL이 길면 되돌리기도 느려진다. 가비아 등 DNS 관리 화면에서
`api.clapmin.kr` A 레코드의 **TTL을 300초(또는 60초)로 먼저 낮추고**, 기존 TTL만큼 기다린다.

```bash
# 현재 TTL 확인 (숫자가 TTL 초)
dig +noall +answer api.clapmin.kr
```

이 단계를 건너뛰면 7절 롤백이 몇 시간 걸릴 수 있다.

---

## 3. Lightsail 인스턴스 생성 — **콘솔에서 직접**

Lightsail 콘솔 → **Create instance**

| 항목 | 고를 값 |
|---|---|
| Region / AZ | **Seoul, ap-northeast-2** (현재와 동일, .kr 레이턴시) |
| Platform | Linux/Unix |
| Blueprint | **OS Only → Ubuntu** (가장 최신 LTS. `LAMP`/`Node.js` 같은 앱 블루프린트 고르지 말 것) |
| Bundle | **$7 / 월, 1GB RAM, 2 vCPU, 40GB SSD, 2TB 전송 (public IPv4 포함)** |
| SSH key pair | 기존 `clapmin-backend-key` 업로드 또는 신규 생성 |
| Instance name | `clapmin-backend-lightsail` |

> 블루프린트 Ubuntu 버전이 26.04가 아니어도 된다(24.04도 무방). 의존성이 전부
> 순수 파이썬이거나 휠이 제공되는 패키지라 재설치로 해결된다.

### 3-1. 고정 IP 연결

Lightsail → **Networking → Create static IP** → 위 인스턴스에 attach.
**인스턴스에 연결된 고정 IP는 추가 요금이 없다**(연결 해제된 채 두면 과금되니 주의).

이 IP를 아래에서 `<NEW_IP>`로 쓴다.

### 3-2. 방화벽 (콘솔)

인스턴스 → **Networking → IPv4 Firewall**:

| Application | Protocol | Port | Restrict to |
|---|---|---|---|
| SSH | TCP | 22 | **내 IP로 제한 권장** |
| HTTP | TCP | 80 | Any |
| HTTPS | TCP | 443 | Any |

> Lightsail은 **콘솔 방화벽 + 인스턴스 내부 ufw** 두 겹이다. 둘 다 열어야 통한다.

---

## 4. 새 인스턴스 셋업

```bash
chmod 400 ~/Documents/pem/clapmin-backend-key.pem
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@<NEW_IP>
```

### 4-1. 패키지 설치

레포의 `deploy/setup.sh`를 그대로 쓸 수 있다. **Node.js는 설치하지 않는다 — 이 서버는 Python만 쓴다.**

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-pip git nginx certbot python3-certbot-nginx
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable
```

### 4-2. 코드 배포 — **경로를 현재 서버와 동일하게 맞춘다**

```bash
cd ~
git clone https://github.com/ssumai-kr/clapmin.kr-backend.git clapmin.kr-backend
cd ~/clapmin.kr-backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4-3. `.env` 작성

**기존 서버의 `.env`를 그대로 복사하는 게 가장 안전하다**(`SECRET_KEY`가 바뀌면
발급해 둔 JWT가 전부 무효가 되어 어드민이 재로그인해야 한다).

로컬 맥에서:

```bash
# 기존 서버 → 로컬 (0절에서 말한 'cat > .env << EOF' 찌꺼기 줄은 받은 뒤 지울 것)
scp -i ~/Documents/pem/clapmin-backend-key.pem \
    ubuntu@api.clapmin.kr:~/clapmin.kr-backend/.env /tmp/clapmin.env
# 로컬 → 새 서버
scp -i ~/Documents/pem/clapmin-backend-key.pem \
    /tmp/clapmin.env ubuntu@<NEW_IP>:~/clapmin.kr-backend/.env
rm /tmp/clapmin.env
```

새 서버에서 확인 (값은 화면에 띄우지 말 것):

```bash
cd ~/clapmin.kr-backend
sed -n '1p' .env            # 'cat > .env' 찌꺼기 줄이 남아 있으면 삭제
grep -c '^CORS_ORIGINS=' .env   # 1 이어야 함
chmod 600 .env
```

`CORS_ORIGINS`에 `https://clapmin.kr`(+ `https://www.clapmin.kr`)가 들어 있어야 한다.

### 4-4. DB 올리기 (1차)

```bash
scp -i ~/Documents/pem/clapmin-backend-key.pem \
    ~/Desktop/PersonalProject/clapmin/backups/clapmin.db.2026-12-17-183404 \
    ubuntu@<NEW_IP>:~/clapmin.kr-backend/clapmin.db
```

> 6절에서 **최신본으로 한 번 더 덮어쓴다.** 지금은 동작 확인용이다.

### 4-5. systemd 유닛 — **현재 운영 서버의 실제 설정과 동일하게**

레포의 `deploy/clapmin-backend.service`는 경로가 `clapmin-backend`로 돼 있고
실제로는 쓰지 않는 `EnvironmentFile`/`--workers 2`가 들어 있다. 아래를 쓸 것:

```bash
sudo tee /etc/systemd/system/clapmin-backend.service > /dev/null << 'EOF'
[Unit]
Description=Clapmin FastAPI backend
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/clapmin.kr-backend
ExecStart=/home/ubuntu/clapmin.kr-backend/venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now clapmin-backend
sudo systemctl status clapmin-backend --no-pager
curl -s http://127.0.0.1:8000/health    # {"status":"ok"}
```

> `WorkingDirectory`는 반드시 레포 루트여야 한다. `app/core/config.py`의 `load_dotenv()`가
> **현재 작업 디렉터리에서** `.env`를 찾고, `DATABASE_URL`의 `sqlite:///./clapmin.db`도 상대경로다.

### 4-6. nginx (아직 HTTP만)

```bash
sudo cp ~/clapmin.kr-backend/deploy/nginx.conf /etc/nginx/sites-available/clapmin-backend
sudo ln -sf /etc/nginx/sites-available/clapmin-backend /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
curl -s http://127.0.0.1/health
```

레포의 `deploy/nginx.conf`는 `server_name api.clapmin.kr;`로 이미 맞게 돼 있다.

---

## 5. HTTPS 준비 — **DNS 전환 전에** 인증서를 미리 옮긴다

다운타임을 가장 줄이는 방법은 **기존 서버의 Let's Encrypt 인증서를 새 서버로 복사**해 두는 것이다.
그러면 DNS가 넘어가는 순간부터 HTTPS가 바로 뜬다.
(DNS를 먼저 넘기고 새 서버에서 `certbot`을 돌리면, 발급받는 동안 HTTPS가 끊긴다.)

```bash
# 기존 서버에서 인증서 묶기
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr \
  'sudo tar czf /tmp/le.tar.gz -C / etc/letsencrypt && sudo chown ubuntu /tmp/le.tar.gz'

# 로컬 경유로 새 서버에 풀기
scp -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr:/tmp/le.tar.gz /tmp/
scp -i ~/Documents/pem/clapmin-backend-key.pem /tmp/le.tar.gz ubuntu@<NEW_IP>:/tmp/
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@<NEW_IP> \
  'sudo tar xzf /tmp/le.tar.gz -C / && sudo rm /tmp/le.tar.gz'

# 양쪽 임시 파일 정리 (개인키가 들어 있다)
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr 'sudo rm -f /tmp/le.tar.gz'
rm -f /tmp/le.tar.gz
```

새 서버에서 certbot이 nginx 설정에 443 블록을 쓰게 한다 (인증서가 이미 있으므로 신규 발급 없이 설치만):

```bash
sudo certbot install --cert-name api.clapmin.kr --nginx
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl list-timers --all | grep certbot    # 자동 갱신 타이머 확인
```

> `tar`에 **TLS 개인키**가 들어 있다. 위 명령은 끝나고 양쪽 `/tmp`와 로컬 복사본을 지운다.

---

## 6. 컷오버

### 6-1. DNS 전환 **전** 검증 — IP로 직접 찌르기

DNS를 건드리기 전에, `--resolve`로 `api.clapmin.kr`을 새 IP로 강제 해석해 확인한다.
(`Host` 헤더가 맞아야 nginx `server_name`과 인증서가 모두 검증된다.)

```bash
curl -sv --resolve api.clapmin.kr:443:<NEW_IP> https://api.clapmin.kr/health
curl -s  --resolve api.clapmin.kr:443:<NEW_IP> https://api.clapmin.kr/api/posts | head -c 400
curl -s  --resolve api.clapmin.kr:443:<NEW_IP> https://api.clapmin.kr/api/projects
curl -s  --resolve api.clapmin.kr:80:<NEW_IP>  -o /dev/null -w '%{http_code}\n' http://api.clapmin.kr/health   # 301
```

기대값: `/health` → `{"status":"ok"}`, `/api/posts` → **4개 포스트**, 인증서 검증 통과(`SSL certificate verify ok`).
**여기서 다 통과하기 전에는 DNS를 건드리지 말 것.**

### 6-2. 최종 DB 동기화 (짧은 정지 창)

조회수/좋아요가 계속 쌓이므로, 전환 직전에 쓰기를 멈추고 최신 DB를 옮긴다.
**여기서부터 6-3까지가 실제 다운타임(수 분)이다.** 프론트엔드는 API가 죽으면
`src/lib/content.ts`의 하드코딩 폴백으로 버티므로 사이트가 완전히 죽지는 않는다.

```bash
# 1) 기존 서버: 쓰기 중지
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr \
  'sudo systemctl stop clapmin-backend'

# 2) 일관된 스냅샷 → 로컬
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr \
  "python3 -I -c \"
import sqlite3
s=sqlite3.connect('/home/ubuntu/clapmin.kr-backend/clapmin.db')
d=sqlite3.connect('/tmp/final.db'); s.backup(d); d.close(); s.close()
\""
scp -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr:/tmp/final.db \
    ~/Desktop/PersonalProject/clapmin/backups/clapmin.db.cutover-$(date +%Y-%m-%d-%H%M%S)
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@api.clapmin.kr 'rm -f /tmp/final.db'

# 3) 무결성 확인 후 새 서버로
ls -l ~/Desktop/PersonalProject/clapmin/backups/
sqlite3 ~/Desktop/PersonalProject/clapmin/backups/clapmin.db.cutover-* "PRAGMA integrity_check; select count(*) from posts;"

ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@<NEW_IP> 'sudo systemctl stop clapmin-backend'
scp -i ~/Documents/pem/clapmin-backend-key.pem \
    ~/Desktop/PersonalProject/clapmin/backups/clapmin.db.cutover-* \
    ubuntu@<NEW_IP>:~/clapmin.kr-backend/clapmin.db
ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@<NEW_IP> \
  'sudo systemctl start clapmin-backend && sleep 2 && curl -s http://127.0.0.1:8000/health'
```

> 기존 서버의 `clapmin-backend`는 **중지 상태로 둔다**(삭제하지 않는다). 롤백 때 다시 켜면 된다.

### 6-3. DNS A 레코드 전환

DNS 관리 화면에서 `api.clapmin.kr`의 A 레코드를 `<NEW_IP>`로 변경한다.

```bash
# 전파 확인 (새 IP가 뜰 때까지 반복)
dig +short api.clapmin.kr
dig +short api.clapmin.kr @1.1.1.1
```

---

## 7. 검증 체크리스트

전파된 뒤 **`--resolve` 없이** 확인:

```bash
curl -s https://api.clapmin.kr/health                      # {"status":"ok"}
curl -s https://api.clapmin.kr/api/posts | head -c 400      # 포스트 4개
curl -s https://api.clapmin.kr/api/projects                 # [] (정상 — 0행)
curl -sI https://api.clapmin.kr/health | head -1            # 200
curl -s -o /dev/null -w '%{http_code}\n' http://api.clapmin.kr/health   # 301
```

- [ ] `dig +short api.clapmin.kr` → `<NEW_IP>`
- [ ] HTTPS 인증서 유효 (브라우저 자물쇠, `curl -sv`에 `verify ok`)
- [ ] HTTP → HTTPS 301 리다이렉트
- [ ] `/api/posts`가 **4개** 반환, 조회수가 컷오버 시점 값과 일치
- [ ] https://clapmin.kr 에서 포스트 목록이 뜨고, 브라우저 콘솔에 **CORS 에러 없음**
- [ ] 포스트 상세 진입 후 새로고침 → **조회수 +1** (쓰기 경로 확인)
- [ ] 어드민 로그인 → 글 수정/저장 성공 (JWT + 쓰기 확인)
- [ ] `sudo systemctl status clapmin-backend` → active (running)
- [ ] `sudo systemctl list-timers | grep certbot` → 타이머 등록됨
- [ ] 재부팅 내성: `sudo reboot` 후 1~2분 뒤 `/health` 다시 200

---

## 8. 롤백

**조건: DNS A 레코드를 되돌리고, 기존 EC2를 아직 정리하지 않았을 것.**
그래서 9절 정리는 **며칠 뒤에** 한다.

1. DNS A 레코드를 **기존 Elastic IP**로 되돌린다 (2절에서 TTL을 낮춰놨으므로 수 분 내 복구).
2. 기존 서버에서 서비스를 다시 켠다:
   ```bash
   ssh -i ~/Documents/pem/clapmin-backend-key.pem ubuntu@<OLD_ELASTIC_IP> \
     'sudo systemctl start clapmin-backend && curl -s http://127.0.0.1:8000/health'
   ```
3. 확인: `dig +short api.clapmin.kr` → 기존 IP, `curl -s https://api.clapmin.kr/health`.

> **⚠️ 롤백 시 데이터 주의:** 컷오버 이후 새 서버에 쌓인 조회수/좋아요는 기존 서버에 없다.
> 되돌리면 그만큼 되돌아간다. 몇 시간 안에 롤백한다면 조회수 몇 건 수준이라 무시해도 되지만,
> 며칠 지난 뒤라면 되돌리기 전에 **새 서버의 DB를 먼저 백업**해 둘 것.

### 백업 자동화 (이전과 별개로, 지금 해두면 좋은 것)

현재 서버에는 cron 백업이 없다. 새 서버에 한 줄만 넣어두면 된다:

```bash
# 매일 04:00, 최근 14개만 보관
( crontab -l 2>/dev/null; echo '0 4 * * * cd /home/ubuntu/clapmin.kr-backend && /usr/bin/python3 -I -c "import sqlite3,datetime;s=sqlite3.connect(\"clapmin.db\");d=sqlite3.connect(\"/home/ubuntu/backups/clapmin.db.\"+datetime.datetime.now().strftime(\"%Y-%m-%d\"));s.backup(d);d.close();s.close()" && ls -1t /home/ubuntu/backups/clapmin.db.* | tail -n +15 | xargs -r rm' ) | crontab -
mkdir -p /home/ubuntu/backups
```

로컬로도 주기적으로 내려받아야 진짜 백업이다(서버 안에만 있으면 인스턴스와 함께 사라진다).

---

## 9. 기존 EC2 정리 — **검증 후 최소 3~7일 뒤**

여기부터는 되돌릴 수 없다. 7절 체크리스트를 모두 통과하고, 며칠간 문제가 없었을 때만.

**순서가 중요하다.**

1. **최종 백업 한 번 더** (이미 6-2에서 받았지만, 로컬에 있는지 다시 확인)
   ```bash
   ls -l ~/Desktop/PersonalProject/clapmin/backups/
   sqlite3 ~/Desktop/PersonalProject/clapmin/backups/clapmin.db.cutover-* "PRAGMA integrity_check;"
   ```
2. **EBS 스냅샷 생성** (콘솔) — 되돌릴 여지를 남기는 마지막 안전장치. 스냅샷 보관료는
   월 몇 센트 수준(추정)이니 한 달쯤 뒀다 지워도 된다.
3. **EC2 인스턴스 종료(Terminate)** (콘솔)
   - ⚠️ 루트 EBS 볼륨은 기본값 `DeleteOnTermination=true`라 **함께 삭제된다.** 1·2단계가 끝난 뒤에만.
4. **EBS 볼륨 확인** (콘솔 → Volumes) — 3번에서 자동 삭제되지 않고 `available`로 남은 볼륨이
   있으면 과금이 계속되므로 삭제.
5. **Elastic IP 해제(Release)** (콘솔 → Elastic IPs)
   - ⚠️ **Disassociate만 하면 안 된다.** 연결 해제된 IP도 과금된다. 반드시 **Release**.
6. 며칠 뒤 **Cost Explorer**에서 EC2 / EC2-Other / VPC 항목이 $0로 떨어졌는지 확인.
7. 2절에서 낮춘 **DNS TTL을 원래 값(3600 등)으로 복구.**

정리 후 남는 AWS 리소스: 없음 (Lightsail은 별도 과금 항목).

---

## 부록: 이 런북이 손대지 않는 것

- 애플리케이션 코드: 변경 없음. `app/`, `requirements.txt` 그대로.
- 프론트엔드: `VITE_API_URL`이 `https://api.clapmin.kr`로 **도메인**을 가리키므로
  DNS만 바뀌면 되고 **재배포가 필요 없다.**
- Vercel / Upstash / Anthropic API: 이번 이전과 무관.
