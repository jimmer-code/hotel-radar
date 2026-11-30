#!/usr/bin/env bash
# 从 Mac 发布：静态网页 → 腾讯云首尔 /var/www/hotel-radar（不动线上 data/）；流水线与行业配置 → InstaBox /data/home/hotel-radar。
set -euo pipefail
cd "$(dirname "$0")/.."
WEB_HOST="ubuntu@43.131.233.151"
BOX=instabox-agent-browser-x1dg

what=${1:-all}
if [[ $what != all && $what != web && $what != seed-data && $what != pipeline && $what != caddy ]]; then
  echo "用法：bash deploy/publish.sh [all|web|seed-data|pipeline|caddy]" >&2
  exit 2
fi

if [[ $what == web || $what == all ]]; then
  # web 是零构建静态站；data/ 由流水线发布，网页同步时绝不删除线上数据，也不上传本地原型目录。
  ssh "$WEB_HOST" 'mkdir -p /var/www/hotel-radar/data'
  rsync -az --delete \
    --exclude 'data/' \
    --exclude 'prototypes/' \
    --exclude 'prototypes-*/' \
    --exclude 'feed.xml' \
    --exclude 'feed.xml.*' \
    --exclude 'llms.txt' \
    --exclude 'llms.txt.*' \
    web/ "$WEB_HOST:/var/www/hotel-radar/"
  # countries.json 是前端本地地理底图慢变量，不属于每日流水线产物。
  rsync -az web/data/countries.json "$WEB_HOST:/var/www/hotel-radar/data/countries.json"
  echo "web 已发布到 tencent:/var/www/hotel-radar/（未覆盖线上每日 data）"
fi

if [[ $what == seed-data ]]; then
  # 仅首次上线或回填数据时使用：推送本地已校验的 data/ 与 feed.xml / llms.txt。
  ssh "$WEB_HOST" 'mkdir -p /var/www/hotel-radar/data/editions /var/www/hotel-radar/data/monthly'
  rsync -az web/data/editions/ "$WEB_HOST:/var/www/hotel-radar/data/editions/"
  if [[ -d web/data/monthly ]]; then
    rsync -az web/data/monthly/ "$WEB_HOST:/var/www/hotel-radar/data/monthly/"
  fi
  rsync -az web/data/latest.json web/data/catalog.json web/data/signings.json web/data/index.json web/data/countries.json "$WEB_HOST:/var/www/hotel-radar/data/"
  for extra in web/data/watchlist.json web/data/transactions.json; do
    [[ -f "$extra" ]] && rsync -az "$extra" "$WEB_HOST:/var/www/hotel-radar/data/"
  done
  rsync -az web/feed.xml web/llms.txt "$WEB_HOST:/var/www/hotel-radar/"
  echo "seed-data 已同步到 tencent:/var/www/hotel-radar/"
fi

if [[ $what == caddy ]]; then
  rsync -az deploy/hotel.caddy "$WEB_HOST:/tmp/hotel.caddy"
  ssh "$WEB_HOST" 'sudo install -m 644 /tmp/hotel.caddy /etc/caddy/hotel.caddy && rm -f /tmp/hotel.caddy && sudo caddy validate --config /etc/caddy/Caddyfile && sudo systemctl reload caddy'
  echo "caddy 已更新并重载"
fi

if [[ $what == pipeline || $what == all ]]; then
  ssh "$BOX" 'mkdir -p /data/home/hotel-radar/web/data/editions /data/home/hotel-radar/log'
  rsync -az --delete \
    --exclude .venv/ --exclude .cache/ --exclude .state/ --exclude .pytest_cache/ --exclude __pycache__/ --exclude hradar.egg-info/ \
    pipeline/ "$BOX:/data/home/hotel-radar/pipeline/"
  rsync -az --delete --exclude __pycache__/ industry/ "$BOX:/data/home/hotel-radar/industry/"
  rsync -az deploy/run-remote.sh "$BOX:/data/home/hotel-radar/run-remote.sh"
  ssh "$BOX" 'cd /data/home/hotel-radar/pipeline && (test -d .venv || uv venv -q) && uv pip install -q -e . && chmod +x /data/home/hotel-radar/run-remote.sh'
  echo "pipeline + industry 已发布到 InstaBox:/data/home/hotel-radar/"
fi
