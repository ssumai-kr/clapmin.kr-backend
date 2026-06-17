# AWS 프리티어 배포 가이드 (clapmin.kr-backend)

EC2(Ubuntu) + nginx + systemd + Let's Encrypt 구성으로 배포합니다.
Docker는 사용하지 않습니다 (1GB RAM 환경에 가볍고, 구성 요소를 직접 다루며 배우기 좋음).

구성도:
```
사용자 → (443/80) nginx → (127.0.0.1:8000) uvicorn(FastAPI) → SQLite(EBS)
```

---

## Phase 0. AWS 계정 & 기본 설정

1. https://aws.amazon.com 에서 계정 생성 (신용카드 필요, 프리티어 12개월)
2. 루트 계정으로 평소 작업하지 말고, IAM에서 관리자 권한 사용자를 만들어 그 계정으로 로그인
   - IAM → 사용자 → 사용자 생성 → 관리자 액세스 정책 연결
   - 가능하면 MFA(2단계 인증)도 설정
3. 콘솔 우측 상단 리전을 **아시아 태평양 (서울) ap-northeast-2** 로 변경 (.kr 도메인이라 레이턴시상 유리)
4. (권장) Billing → Budgets에서 예산 알람을 설정해 두면 프리티어 초과 시 이메일로 알려줍니다.

---

## Phase 1. EC2 인스턴스 생성

EC2 콘솔 → **인스턴스 시작**

- 이름: `clapmin-backend`
- AMI: **Ubuntu Server 24.04 LTS** (Free tier eligible 표시 확인)
- 인스턴스 유형: **t2.micro** 또는 **t3.micro** (Free tier eligible 표시 확인)
- 키 페어: 새로 생성 → `.pem` 파일 다운로드 후 안전한 곳에 보관
- 네트워크 설정 → 보안 그룹 생성, 인바운드 규칙:
  | 유형 | 포트 | 소스 |
  |---|---|---|
  | SSH | 22 | 내 IP (권장) |
  | HTTP | 80 | Anywhere (0.0.0.0/0) |
  | HTTPS | 443 | Anywhere (0.0.0.0/0) |
- 스토리지: 기본값(8GB)도 충분하지만, 프리티어는 30GB까지 무료이므로 여유있게 설정 가능
- 인스턴스 시작

### Elastic IP 연결 (고정 IP)

EC2 → 네트워크 및 보안 → **Elastic IP** → 새 주소 할당 → 작업 → **Elastic IP 주소 연결** → 위에서 만든 인스턴스에 연결

> Elastic IP는 인스턴스에 연결되어 있는 동안은 무료입니다. 인스턴스를 중지한 채 방치하면 과금되니, 사용하지 않을 때는 Elastic IP를 해제하거나 인스턴스를 종료하세요.

### SSH 접속 확인

```bash
chmod 400 clapmin-key.pem
ssh -i clapmin-key.pem ubuntu@<Elastic IP>
```

---

## Phase 2. 서버 초기 설정

로컬에서 `deploy/setup.sh`를 서버로 복사 후 실행합니다.

```bash
scp -i clapmin-key.pem deploy/setup.sh ubuntu@<Elastic IP>:~
ssh -i clapmin-key.pem ubuntu@<Elastic IP>
chmod +x setup.sh && ./setup.sh
```

이 스크립트는 다음을 수행합니다:
- 패키지 업데이트
- Python venv, git, nginx, certbot 설치
- ufw 방화벽 활성화 (SSH/HTTP/HTTPS만 허용)

---

## Phase 3. 코드 배포

### 코드 가져오기

- **권장**: 이 저장소를 GitHub(프라이빗 가능)에 push 해두고 서버에서 `git clone`
  ```bash
  git clone <repo-url> clapmin-backend
  cd clapmin-backend/clapmin.kr-backend
  ```
- 또는 scp로 직접 복사 (단, `venv/`, `clapmin.db`, `.env`, `node_modules` 등은 제외)

이후 명령어는 백엔드 디렉토리(`clapmin.kr-backend`) 기준입니다.

### venv 및 의존성 설치

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### .env 작성

```bash
cp .env.example .env
nano .env
```

- `SECRET_KEY`: `.env.example`의 더미 값을 그대로 쓰지 말고 새로 생성
  ```bash
  python3 -c "import secrets; print(secrets.token_hex(32))"
  ```
- `DATABASE_URL`: 기본값 `sqlite:///./clapmin.db` 유지
- `CORS_ORIGINS`: 프론트엔드 배포 도메인으로 설정 (예: `https://clapmin.kr,https://www.clapmin.kr`)

### 관리자 계정 생성

```bash
python scripts/create_admin.py <username> <password>
```

(테이블은 서버 첫 실행 시 `Base.metadata.create_all`로 자동 생성됩니다)

---

## Phase 4. systemd 서비스 등록

```bash
sudo cp deploy/clapmin-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now clapmin-backend
```

> `deploy/clapmin-backend.service`는 배포 경로를 `/home/ubuntu/clapmin-backend`로 가정합니다.
> `git clone`을 다른 경로/이름으로 했다면 service 파일의 `WorkingDirectory`, `EnvironmentFile`, `ExecStart` 경로를 맞춰서 수정하세요.

상태 확인:
```bash
sudo systemctl status clapmin-backend
curl http://127.0.0.1:8000/health   # {"status":"ok"} 확인
journalctl -u clapmin-backend -f    # 로그 확인
```

---

## Phase 5. 도메인 연결 & HTTPS

### DNS 설정

도메인을 구매/관리하는 곳(가비아 등)의 DNS 설정에서, 사용할 (서브)도메인의 **A 레코드**를 EC2의 **Elastic IP**로 연결합니다.
예: `api.clapmin.kr` → `<Elastic IP>`

### nginx 설정

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/clapmin-backend
sudo ln -s /etc/nginx/sites-available/clapmin-backend /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

> `deploy/nginx.conf`의 `server_name api.clapmin.kr;`을 실제 도메인으로 변경하세요.

DNS 전파 후 확인:
```bash
curl http://api.clapmin.kr/health
```

### HTTPS (Let's Encrypt)

```bash
sudo certbot --nginx -d api.clapmin.kr
```

certbot이 nginx 설정에 443/SSL 블록을 자동 추가하고, 인증서 자동 갱신용 systemd 타이머도 등록합니다.

확인:
```bash
curl https://api.clapmin.kr/health
```

---

## Phase 6. (선택) 다음 단계

- **프론트엔드 연동**: 프론트엔드의 API base URL을 `https://api.clapmin.kr`로 설정, `.env`의 `CORS_ORIGINS`에 프론트엔드 도메인이 포함되어 있는지 확인
- **CI/CD**: GitHub Actions에서 main 브랜치 push 시 SSH로 접속해 `git pull` + `pip install` + `sudo systemctl restart clapmin-backend` 실행하도록 자동화
- **SQLite 백업**: cron으로 `clapmin.db`를 주기적으로 S3에 업로드
- **모니터링**: CloudWatch Agent로 CPU/메모리/디스크 모니터링
