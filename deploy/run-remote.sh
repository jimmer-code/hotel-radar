#!/usr/bin/env bash
# InstaBox 每日 cron：拉回滚动状态 → 跑流水线 → 将 data/feed/llms 发回 tencent。
set -euo pipefail

APP=/data/home/hotel-radar
OUT="$APP/web/data"
WEB_HOST="ubuntu@43.131.233.151"
REMOTE_WEB=/var/www/hotel-radar

mkdir -p "$OUT/editions" "$APP/log"
log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

log "拉取 tencent 滚动签约台账、索引与历史版次"
for f in signings.json index.json; do
  if ! rsync -az "$WEB_HOST:$REMOTE_WEB/data/$f" "$OUT/$f"; then
    log "提示：远端 data/$f 暂不存在或不可读，本轮从空状态开始"
  fi
done
if ! rsync -az --delete "$WEB_HOST:$REMOTE_WEB/data/editions/" "$OUT/editions/"; then
  log "提示：远端历史版次目录暂不存在或不可读"
fi

log "运行 hotel-radar 每日流水线"
cd "$APP/pipeline"
.venv/bin/python -m hradar run --out "$OUT"

log "回传每日产物到 tencent"
ssh "$WEB_HOST" "mkdir -p '$REMOTE_WEB/data/editions'"
for f in latest.json catalog.json signings.json index.json; do
  if [[ -f "$OUT/$f" ]]; then
    rsync -az "$OUT/$f" "$WEB_HOST:$REMOTE_WEB/data/$f"
  else
    log "警告：本地产物 $f 缺失，跳过上传"
  fi
done
rsync -az --delete "$OUT/editions/" "$WEB_HOST:$REMOTE_WEB/data/editions/"
for f in feed.xml llms.txt; do
  if [[ -f "$APP/web/$f" ]]; then
    rsync -az "$APP/web/$f" "$WEB_HOST:$REMOTE_WEB/$f"
  fi
done
log "完成"
