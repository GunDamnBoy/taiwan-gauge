#!/bin/bash
# 台電與健保署不回應 GitHub，由 Mac mini 每天抓，有新數字才推送。只推 db/power.csv 與 db/nhiunit.csv。
# 安裝：bash mac/install.sh。紀錄：~/Library/Logs/taiwan-gauge-feed.log
# 每次都會還原成 GitHub 的版本，所以只能在專用資料夾執行（有 .git/mac-feed 標記的才算）。
main() {
  export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" GIT_TERMINAL_PROMPT=0 PYTHONUTF8=1
  unset GITHUB_ACTIONS
  cd "$(dirname "$0")/.." || return 1
  [ -f .git/mac-feed ] || { echo "停止：這裡不是專用資料夾，請先執行 mac/install.sh"; return 1; }
  echo "=== $(date '+%F %T')"
  local i ok= src=power out bad=0
  for i in 1 2 3 4 5; do git fetch -q origin main && { ok=1; break; }; sleep "${FEED_WAIT:-60}"; done
  [ -n "$ok" ] || { echo "失敗：連不上 GitHub"; return 1; }
  git checkout -q -f -B main origin/main && git reset -q --hard origin/main || { echo "失敗：無法還原成 GitHub 的版本"; return 1; }

  # 健保署每月公布一次，已有上個月的資料就不抓
  python3 -c 'import datetime as d, sys; p = (d.date.today().replace(day=1) - d.timedelta(1)).strftime("%Y-%m"); sys.exit(not any(l.startswith("新成立｜總計," + p) for l in open("db/nhiunit.csv", encoding="utf-8")))' || src="power nhiunit"
  out=$(python3 fetch.py $src 2>&1) || bad=1
  echo "$out" | grep -E '^(OK|ERR)|Error'
  echo "$out" | grep -q '^ERR' && bad=1

  git checkout -q -- db/_status.json     # 狀態檔由 GitHub 寫，避免兩邊衝突
  git add db/power.csv db/nhiunit.csv
  if git diff --cached --quiet; then echo "沒有新數字"; return $bad; fi
  git -c user.name="taiwan-gauge-mac" -c user.email="taiwan-gauge-mac@users.noreply.github.com" commit -q -m "mac: 補抓 $src" || return 1
  for i in 1 2 3; do
    git push -q origin HEAD:main && { echo "已推送"; return $bad; }
    sleep 10; git -c user.name="taiwan-gauge-mac" -c user.email="taiwan-gauge-mac@users.noreply.github.com" pull -q --rebase origin main
  done
  echo "失敗：推送不了"; return 1
}
main "$@"; exit
