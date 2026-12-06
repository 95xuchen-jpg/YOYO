# Codex Task — Android Y700 v1.0.9 PVP auto-match hangs

**Scope:** Android-only APK reverse engineering, NOT the Windows dual-account tools in this repository. Do not merge to `main` without real-device acceptance.

## User report
Lenovo Legion Y700 (5th gen), `飘流小游戏工具_Y700_v1.0.9.apk.1`, "自动对战清活力无法正常匹配，就是卡住不动了". **Only original APK exists**, no source repository. Original file is attached in the ChatGPT conversation, NOT in this public GitHub repository. Do not assume Codex can access that attachment; request it in the Codex workspace before modifying binaries, and **never commit an APK to this public repository without explicit user authorization**.

## Reproducible static evidence from actual uploaded APK
- `classes.dex` length 98,140 bytes; `assets/patterns` starts `PTN1`, length 2,673,908 bytes.
- `Engine.pvp()` code_item at DEX byte offset `0x59C0`, 627 Dalvik code units.
- `Engine.pvp()` uses `pvp.popup_title`, `pvp.popup_body_current`, `pvp.popup_body`, `pvp.popup_body_alt`, `pvp.popup_ok`, `pvp.lobby`, `pvp.energy_label`, `pvp.join`, `pvp.battle`.
- The embedded pattern resource *has* `pvp.queue` at offset 1,311,729 (text "取消搜寻"), but `classes.dex` has **no `pvp.queue` string reference at all**.
- Team mode separately uses `team.searching`.
- If lobby is detected but join button is not, `Engine.pvp()` returns `Step.waitFor("活力 X/10，等待对战")` without recognizing queue state. If lobby and battle aren't detected, it returns `Step.waitFor("等待玩家对战页")`. The observed design gap can cause a silent wait, but the **sole real-device root cause remains unconfirmed** (no stuck screenshot/log).

Original APK SHA256: `95a9ee804b03b7aa033d5523354cf8b31237e352807291ed1b2c506953795e0b`.

## Required coding changes
1. Recover auditable Android project from APK via jadx/apktool; map `Engine.pvp`, `GameService.analyze/cycle`, `Patterns`, `Screen`, accessibility screenshot and gesture callbacks.
2. Introduce distinct PVP states: LOBBY_READY, JOIN_REQUESTED, QUEUE_SEARCHING (recognize `pvp.queue`), BATTLE, RESULT, UNKNOWN, STOPPED. Use 2 distinct frames / stable evidence; do not assume a successful tap means matchmaking occurred.
3. Don't repeatedly tap join while searching. On missing join button, report recognizer/ROI evidence and stop infinite blind waits. Default: UNKNOWN > 15 s -> safe pause with reason. For validated QUEUE_SEARCHING timeout (suggest 90s), bounded cancel/rejoin attempts <= 3, verifying every step.
4. Handle Y700 resolution, rotation, black bars, screenshot ROI and UI coordinate mapping; prevent input when capture stale/occluded or accessibility fails.
5. Keep 0/10 twice-confirmed stop and rewards dialogs; never spend/purchase automatically. Preserve emergency stop.
6. Add offline tests (same frame replay, queue visible, no join, match found, timeout, spinner/loading, popup, energy OCR uncertainty, landscape dimensions, clicked-but-not-joined, permission loss).

## Delivery / acceptance
- Deliver recompiled, independently signed APK with hash/signature instructions, Android unit tests, and explicit test evidence. Explain signing mismatch and possible need to back up app config before uninstall/reinstall.
- Do NOT claim device-tested until 3 Y700 end-to-end cycles from join -> queue -> battle -> reward -> lobby are observed.
- Ask for three full-screen screenshots (lobby, searching UI, stuck UI) only if needed after inspecting APK. 
