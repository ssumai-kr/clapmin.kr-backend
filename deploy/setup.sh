#!/usr/bin/env bash
# EC2(Ubuntu) 최초 1회 서버 셋업 스크립트
#
# 사용법:
#   scp -i <키페어>.pem deploy/setup.sh ubuntu@<EC2 IP>:~
#   ssh -i <키페어>.pem ubuntu@<EC2 IP>
#   chmod +x setup.sh && ./setup.sh

set -euo pipefail

echo "[1/4] 패키지 업데이트"
sudo apt update && sudo apt upgrade -y

echo "[2/4] Python, git, nginx, certbot 설치"
sudo apt install -y python3-venv python3-pip git nginx certbot python3-certbot-nginx

echo "[3/4] 방화벽(ufw) 설정 - SSH, HTTP, HTTPS만 허용"
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw --force enable

echo "[4/4] 완료. 다음 단계: 코드 배포 (DEPLOY.md Phase 3 참고)"
