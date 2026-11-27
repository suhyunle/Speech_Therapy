#!/bin/sh
# 내 PC 에서 앱 전체(웹 + API + DB + 분석 워커 + 음소 엔진)를 한 번에 띄운다.
#   sh scripts/dev-up.sh
# 처음이면 .env 를 만들어 비밀값을 무작위로 채운다 (.env 는 git 에 올라가지 않는다).
set -e
cd "$(dirname "$0")/.."

command -v docker >/dev/null 2>&1 || { echo "Docker 가 필요해요. Docker Desktop 을 설치하고 실행한 뒤 다시 해 주세요: https://www.docker.com/products/docker-desktop/"; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker Desktop 이 꺼져 있어요. 실행한 뒤 다시 해 주세요."; exit 1; }

if [ ! -f .env ]; then
  ADMIN_PW=$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)
  sed -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 16)|" \
      -e "s|^JWT_SECRET=.*|JWT_SECRET=$(openssl rand -hex 32)|" \
      -e "s|^RECORDING_KEY=.*|RECORDING_KEY=$(openssl rand -base64 32)|" \
      -e "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$ADMIN_PW|" .env.example > .env
  chmod 600 .env
  echo "✔ .env 를 만들었어요 (비밀값은 무작위). 관리자 계정은 .env 의 ADMIN_LOGIN_ID / ADMIN_PASSWORD 예요."
fi

echo "빌드하고 띄우는 중… 처음엔 10분 넘게 걸릴 수 있어요 (모델 내려받기 포함)."
docker compose --env-file .env up --build -d
echo
echo "  웹:        http://localhost:3000"
echo "  로그인 없이: 로그인 화면 맨 아래 ‘로그인 없이 진단만 먼저 해보기’"
echo "  아이디 로그인: ‘아이디 만들기’로 새로 만들거나, 관리자 → $(grep '^ADMIN_LOGIN_ID=' .env | cut -d= -f2) / (.env 의 ADMIN_PASSWORD)"
echo "  카카오·구글: .env 에 키를 넣어야 켜져요 (비어 있으면 ‘준비 중’)"
echo "  상태 보기:  docker compose ps      기록: docker compose logs -f api worker"
echo "  끄기:      docker compose down"
