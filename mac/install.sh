#!/bin/bash
# 在 Mac mini 上安裝每天 17:10 的自動補抓。可以重複執行。
# 移除：launchctl bootout gui/$(id -u)/com.kenny.taiwangauge.feed; rm ~/Library/LaunchAgents/com.kenny.taiwangauge.feed.plist
L=com.kenny.taiwangauge.feed; D="$HOME/taiwan-gauge-feed"; P="$HOME/Library/LaunchAgents/$L.plist"
stop() { echo "✗ $1"; exit 1; }
[ "$(uname)" = Darwin ] || stop "這不是 Mac"
[ "$(cd "$(dirname "$0")/.." && pwd -P)" = "$(cd "$D" 2>/dev/null && pwd -P)" ] || stop "請把程式庫放在 $D 再執行"
cd "$D" || exit 1
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || stop "需要 Python 3.9 以上"
echo "✓ 1/4 Python 正常"
GIT_TERMINAL_PROMPT=0 git push -q --dry-run origin HEAD:refs/heads/main || stop "這台 Mac 沒有推送權限，錯誤在上一行"
echo "✓ 2/4 有推送權限"
python3 - <<'PY' || stop "抓不到資料，錯誤在上面"
import sys
import fetch, fetch2
bad = 0
for k, f in (("台電", fetch.s_power), ("健保署", fetch2.s_nhiunit)):
    try: r = list(f()); print(f"  {k}：{len(r)} 個數字，最新 {max(p for _, p, _ in r)}")
    except Exception as e: bad = 1; print(f"  {k}：失敗 {type(e).__name__}: {e}")
sys.exit(bad)
PY
echo "✓ 3/4 兩個來源都抓得到"
touch .git/mac-feed; mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
sed -e "s#__DIR__#$D#g" -e "s#__HOME__#$HOME#g" mac/$L.plist > "$P"
launchctl bootout "gui/$(id -u)/$L" 2>/dev/null; sleep 1
launchctl bootstrap "gui/$(id -u)" "$P" || stop "排程裝不上，錯誤在上一行"
launchctl kickstart "gui/$(id -u)/$L" || stop "排程啟動不了，錯誤在上一行"
echo "✓ 4/4 排程已安裝，每天 17:10 執行。現在正在跑第一次"
