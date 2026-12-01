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
# 失败与抽检超阈值都推 ntfy（NTFY_TOPIC 在 .env，与 jimmy-world 同一通道）
notify() {
  [[ -n "${NTFY_TOPIC:-}" ]] || return 0
  curl -fsS --max-time 8 -H "Title: $1" -H "Priority: high" -d "$2" "https://ntfy.sh/$NTFY_TOPIC" >/dev/null || true
}
trap 'notify "hotel-radar 失败" "每日流水线失败 exit=$? 行 $LINENO @ $(date -u +%FT%TZ)，线上数据未更新"' ERR

if [[ -f "$APP/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  . "$APP/.env"
  set +a
fi

# HR_REPUBLISH=1：不拉取、不重跑，只把本机已有产物按更正表重建、校验后推送（改完 corrections.json 后用）
if [[ "${HR_REPUBLISH:-0}" != 1 ]]; then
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
else
log "HR_REPUBLISH=1：跳过拉取与流水线，只重建并推送本机已有产物"
cd "$APP/pipeline"
fi

log "按更正表重建派生文件（版次 / latest / index / 台账 / feed），并跑一致性闸门"
.venv/bin/python -m hradar rebuild --data "$OUT"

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

log "回传每日产物到 tencent（--delay-updates：整批传完再一起替换，避免页面读到半新半旧）"
ssh "$WEB_HOST" "mkdir -p '$REMOTE_WEB/data/editions'"
rsync -az --delay-updates --chmod=D755,F644 \
  --include='editions/' --include='editions/*.json' --include='editions/*.json.*' \
  --include='latest.json' --include='latest.json.*' \
  --include='catalog.json' --include='catalog.json.*' \
  --include='signings.json' --include='signings.json.*' \
  --include='index.json' --include='index.json.*' \
  --exclude='*' \
  "$OUT/" "$WEB_HOST:$REMOTE_WEB/data/"
rsync -az --delay-updates --chmod=D755,F644 \
  --include='feed.xml' --include='feed.xml.*' \
  --include='llms.txt' --include='llms.txt.*' \
  --exclude='*' \
  "$APP/web/" "$WEB_HOST:$REMOTE_WEB/"

log "核对线上文件：原文件哈希一致，且 .gz 解压后与原文件相同"
cd "$OUT"
files=(latest.json catalog.json signings.json index.json editions/*.json)
# 每个文件输出：路径 哈希 gz状态（gz-ok / gz-STALE / no-gz）；本地与线上各跑一遍再比对
sums='for f in "$@"; do h=$(sha256sum < "$f" | cut -c1-64); g=no-gz; if [ -f "$f.gz" ]; then g=gz-STALE; [ "$(gzip -dc "$f.gz" | sha256sum | cut -c1-64)" = "$h" ] && g=gz-ok; fi; echo "$f $h $g"; done'
local_sums=$(bash -c "$sums" _ "${files[@]}")
remote_sums=$(ssh "$WEB_HOST" "cd '$REMOTE_WEB/data' && bash -c '$sums' _ ${files[*]}")
if [[ "$local_sums" != "$remote_sums" ]] || grep -q gz-STALE <<<"$remote_sums"; then
  log "✗ 线上文件与本地不一致或 .gz 过期："
  diff <(echo "$local_sums") <(echo "$remote_sums") | head -20
  grep gz-STALE <<<"$remote_sums" | head -5
  notify "hotel-radar 线上数据不一致" "推送后哈希核对失败：$(diff <(echo "$local_sums") <(echo "$remote_sums") | grep -c '^>') 个文件与本地不同"
  exit 1
fi
log "线上 ${#files[@]} 个数据文件哈希一致"

log "抽样审计：独立模型对照原文快照核对当天已发布内容（不改数据，超阈值告警）"
cd "$APP/pipeline"
audit_rc=0
audit_out=$(.venv/bin/python -m hradar audit --data "$OUT" 2>&1) || audit_rc=$?
echo "$audit_out"
if [[ $audit_rc -eq 3 ]]; then
  notify "hotel-radar 抽检超阈值" "$(grep -E '抽检|^  - ' <<<"$audit_out" | head -8)"
elif [[ $audit_rc -ne 0 ]]; then
  notify "hotel-radar 抽检没跑完" "audit exit=$audit_rc，发布不受影响；看 log/run.log"
fi
log "完成"
