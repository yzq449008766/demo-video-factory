---
name: demo-video-factory
description: 全自动软件演示与 PoC 宣传片工厂（V2）：支持 B/S 网页（Playwright）与 C/S 桌面端（Win32/COM/pywinauto/gdigrab）混合实机录屏 → edge-tts / 本地 TTS 音色试听与 Mixkit 免版权 BGM 选曲 → Remotion 商业级包装（工程底板/窗口壳/章节标牌/动态字幕/人声闪避 BGM/去任务栏）→ -16 LUFS 响度归一与 2×2 抽帧验收 → 2 分钟单幕局部热修 → 中/日/英多语种 100% 录屏复用。触发：给 Demo/PoC 录宣传演示视频、给软件做中/日文实录宣传片、把分镜和录屏包装成交付级 MP4。
---

# demo-video-factory (V2) — 全自动软件演示与 PoC 宣传片工厂

> **核心理念**：把任何 **B/S 网页、C/S 桌面客户端或混合架构 Demo/PoC** 的实机操作，通过标准化 5 步流水线做成 **2–3 分钟商业级宣传片**，并支持 **2 分钟局部单幕热修** 与 **零重录多语种复用**。

---

## 两种出片模式

| 模式 | 适用场景 | 核心引擎 |
|---|---|---|
| **`studio`（V2 默认推荐）** | 正式对外宣传片、客户演示、PoC 交付、领导汇报 | 自动化录屏（B/S + C/S）+ `edge-tts` + Mixkit BGM + **Remotion 商业包装** + `-16 LUFS` 响度归一 |
| **`fast`（V1 轻量兼容）** | 1 分钟极速草稿、离线联调、纯静态图文短视频 | `tts_gen.py`（OpenAI 兼容 TTS / `--dry-run-silence`）+ `srt_align.py` + `compose_video.py`（纯 ffmpeg） |

---

## V2 标准 5 步流水线（Studio 模式）

### Step 1：前置试听拍板（绝不盲渲全片）
在正式录制和渲染前，先用项目真实专有名词（如产品名/CAD 引擎名/型号）生成 10 秒样音 + 拉取免费商用 BGM，让需求方一耳朵定案：
```bash
# 1) 生成多音色试听样音（中文 Yunxi/Yunjian/Xiaoxiao；日语 Nanami/Keita）
python scripts/audition.py voices --out-dir <temp>/voice_audition \
  --text-zh "<含项目专有名词的2句试听词>" \
  --text-ja "<含项目专有名词的2句日语试听词>"

# 2) 拉取 Mixkit 免版权商用 BGM 候选（科技感 + 商务发布会）
python scripts/audition.py bgm --out-dir <temp>/bgm_audition --tech 3 --corp 3
```
> 若项目涉密需纯离线内网 TTS，改用 V1 的 `scripts/tts_gen.py`（通过 `.env` 配置 `TTS_BASE_URL`）。

### Step 2：生成全片配音、时间轴与封面/收官卡
先出配音时长，再反推录屏每幕停留节奏，彻底消灭“画面结束了配音还在念”的静态定格：
```bash
# 1) 生成全片配音 (48kHz WAV) + timeline.json + clauses.json + subtitles.srt + bgm.wav
python scripts/tts_edge.py storyboard.json --work-dir <temp>/work_zh --bgm-src <选定BGM.mp3>

# 2) 生成 1080p 深蓝工程风封面与收官卡（--lang 支持 zh / ja / en）
python scripts/render_cards.py cards_zh.json --out-dir <temp>/assets_zh --lang zh
```

### Step 3：统一采集层（B/S + C/S + 混合架构）
按软件形态选用对应采集驱动，统一输出 `1920×1080 @ 30fps` 干净 `.mp4`：

- **B/S 网页 / Electron 应用** → `scripts/capture/bs_playwright.py`（`BSRecorder`）：
  - Playwright 1920×1080 无头录屏（天然免疫桌面弹窗与任务栏），自动注入平滑 SVG 光标 + 点击涟漪；
  - 导航强制用 `wait_until="domcontentloaded"`（免疫 SSE / WebSocket 长连接超时）；
  - 增量落盘 `markers.json`，录完用 `cut_segment_to_dur()` 按 `timeline.json` 精准对齐时长。
  - **慢接口/外部代理加速规范**：若业务链含极慢外部接口或冷启动，在 `_temp` 起轻量演示回放后端挂载原版前端，**严禁修改业务主仓代码**，保证同一批次号、合理表显耗时、真实成果物一镜到底。
- **C/S Windows 桌面应用** → `scripts/capture/cs_desktop.py`：
  - `find_main_window(process_name, min_w=800, min_h=500)`：按进程名 + 最小尺寸识窗，绝不误抓 Splash 窗或 IDE；
  - `force_foreground(hwnd)`：`AttachThreadInput` + `Alt` 解前景锁 + `TOPMOST` + **立刻 `ESC` 退出 Office Ribbon KeyTips**（防 COM 报 `RPC_E_CALL_REJECTED`）；
  - 操控优先级：**COM / 脚本接口（Excel/Word/CAD/SolidWorks；遇中日文路径不兼容用 `ascii_staging_copy()`） → `UIADriver`（基于 `pywinauto` UIA，通吃 WinForms / WPF / Qt 客户端） → 坐标兜底**；
  - `DesktopRecorder(..., crop_bottom=48)` 录制并裁掉底部 Windows 任务栏；录完用 `kill_process()` 防止保存确认弹窗卡死。

### Step 4：Remotion 商业级包装渲染与交付门禁
1. 复制 `templates/remotion-studio/` 到 `<temp>/remotion_work/`，首次执行 `npm install`（仓库本身不存 `node_modules`）。
2. 将 `clips/*.mp4`、`audio/*.wav`（含 `bgm.wav`）、`images/{cover,outro}.png` 放入 `public/`，将 `timeline.json`、`clauses.json`、`project.json` 放入 `src/data/`。
3. **默认视觉红线**：保持 `scale: 1.0` 稳重画幅，**不加全局放大晃动与容易错位的框选特效**；桌面端场景在 `project.json` 配 `cropBottom: 48` 去任务栏。
4. **启动渲染（必须重定向日志，严禁管道 `| tail`）**：
   ```bash
   node node_modules/@remotion/cli/remotion-cli.js render src/index.ts DemoPromo out/raw.mp4 --crf=18 --concurrency=4 > out/render.log 2>&1
   ```
5. **后处理、响度归一与 2×2 抽帧验收**：
   ```bash
   python scripts/finalize.py --raw-mp4 <temp>/remotion_work/out/raw.mp4 \
     --timeline <temp>/work_zh/timeline.json --srt <temp>/work_zh/subtitles.srt \
     --out-mp4 <交付目录>/<成片名>.mp4 --qa-grid <temp>/qa_grid_2x2.png
   ```
   > 验收务必只读 **1 张 2×2 拼图**（同时查 4 幕且只占 1 张视觉图配额，防上下文多图触发视觉队列 400 错误）。

### Step 5：2 分钟单幕局部热修 & 多语种 100% 录屏复用
- **单幕局部热修**（改某一幕无需重渲全片 15 分钟）：
  替换该幕 `public/clips/<scene_id>.mp4` 后，执行：
  ```bash
  python scripts/patch_scene.py --remotion-dir <temp>/remotion_work \
    --timeline <temp>/work_zh/timeline.json --scene-id <scene_id> \
    --orig-mp4 <temp>/remotion_work/out/raw.mp4 --out-mp4 <交付目录>/<成片名>.mp4
  ```
  仅局部渲染该幕前后约 400 帧（~2 分钟），沿用原完整连续音轨零接缝拼接并响度归一。
- **多语种 100% 录屏复用**（中文定稿后零重录直出日语/英语版）：
  1. 备份母版录屏至 `<temp>/clips_master/`；
  2. 跑 Step 2 生成日语/英语 `work_ja/` 配音与 `assets_ja/` 封面/收官卡；
  3. 装配并复用全部录屏与 BGM：
     ```bash
     python scripts/localize.py --master-clips <temp>/clips_master \
       --work-dir <temp>/work_ja --remotion-dir <temp>/remotion_work \
       --project-json <temp>/project_ja.json --cards-dir <temp>/assets_ja
     ```
  4. 直接渲染 + `finalize.py` 交付（零简体中文残留）。

---

## V1 轻量模式（Fast / Offline）保留命令
```bash
python scripts/tts_gen.py storyboard.json --work-dir ./work [--dry-run-silence]
python scripts/srt_align.py ./work/timeline.json --out ./work/subtitles.srt
python scripts/compose_video.py storyboard.json --timeline ./work/timeline.json --srt ./work/subtitles.srt --out ./out/demo.mp4
```

## 依赖说明
- 必选：Python 3.10+、`ffmpeg` / `ffprobe`
- Studio 模式按需安装（建议建独立 `.venv`）：`edge-tts`、`playwright`（B/S 录屏与封面）、`pywinauto`（C/S UIA 控件自动化）、Node.js 18+（Remotion 渲染，自动探测本机 Chrome）
