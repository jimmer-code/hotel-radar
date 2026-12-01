#!/usr/bin/env bash
# InstaBox 每日 cron：拉回滚动状态 → 跑流水线 → 校验 → 预压缩 → 发回 tencent。
# 建议 cron（UTC）：20 23 * * *  → 北京时间每日 07:20（错开 jimmy-world 整点档）。
set -euo pipefail

APP=/data/home/hotel-radar
OUT="$APP/web/data"
WEB_HOST="${HOTEL_WEB_HOST:-ubuntu@100.95.230.77}"
REMOTE_WEB=/var/www/hotel-radar

exec 9>/tmp/hotel-radar.lock
flock -n 9 || { echo "=== skipped: previous run still active ==="; exit 0; }

mkdir -p "$OUT/editions" "$APP/log"
log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }

if [[ -f "$APP/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  . "$APP/.env"
  set +a
fi

log "拉取 tencent 滚动签约台账、索引与历史版次"
for f in signings.json index.json; do
  if ! rsync -az "$WEB_HOST:$REMOTE_WEB/data/$f" "$OUT/$f"; then
    log "提示：远端 data/$f 暂不存在或不可读，本轮从空状态开始"
  fi
done
if ! rsync -az "$WEB_HOST:$REMOTE_WEB/data/editions/" "$OUT/editions/"; then
  log "提示：远端历史版次目录暂不存在或不可读"
fi

log "运行 hotel-radar 每日流水线"
cd "$APP/pipeline"
.venv/bin/python -m hradar run --out "$OUT"

log "执行契约与事实校验闸门"
.venv/bin/python -m hradar check --data "$OUT"

precompress() {
  local f="$1"
  [[ -f "$f" ]] || return 0
  rm -f "${f}.gz" "${f}.zst" "${f}.br"
  gzip -9 -c "$f" > "${f}.gz.tmp" && mv "${f}.gz.tmp" "${f}.gz"
  if command -v zstd >/dev/null 2>&1; then
    zstd -19 -q -c "$f" > "${f}.zst.tmp" && mv "${f}.zst.tmp" "${f}.zst"
  fi
  if command -v brotli >/dev/null 2>&1; then
    brotli -q 11 -c "$f" > "${f}.br.tmp" && mv "${f}.br.tmp" "${f}.br"
  fi
}

log "预压缩静态数据文件"
for f in latest.json catalog.json signings.json index.json; do
  precompress "$OUT/$f"
done
for ef in "$OUT"/editions/*.json; do
  [[ -f "$ef" ]] || continue
  # 历史版次只在 .gz 缺失或比 json 旧时重压（回填过的历史期会从 tencent 拉回更新的 json）
  [[ -f "${ef}.gz" && ! "$ef" -nt "${ef}.gz" ]] || precompress "$ef"
done
for f in feed.xml llms.txt; do
  precompress "$APP/web/$f"
done

log "回传每日产物到 tencent（editions → latest/catalog/signings/index → feeds）"
ssh "$WEB_HOST" "mkdir -p '$REMOTE_WEB/data/editions'"
rsync -az --chmod=D755,F644 "$OUT/editions/" "$WEB_HOST:$REMOTE_WEB/data/editions/"
rsync -az --chmod=D755,F644 \
  --include='latest.json' --include='latest.json.*' \
  --include='catalog.json' --include='catalog.json.*' \
  --include='signings.json' --include='signings.json.*' \
  --include='index.json' --include='index.json.*' \
  --exclude='*' \
  "$OUT/" "$WEB_HOST:$REMOTE_WEB/data/"
rsync -az --chmod=D755,F644 \
  --include='feed.xml' --include='feed.xml.*' \
  --include='llms.txt' --include='llms.txt.*' \
  --exclude='*' \
  "$APP/web/" "$WEB_HOST:$REMOTE_WEB/"
log "完成"
