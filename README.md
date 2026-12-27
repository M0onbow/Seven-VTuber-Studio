<div align="center">

<img src="overlay_assets/seven_app_icon.png" alt="Seven VTuber Studio App Icon" width="136" height="136" />

# Seven VTuber Studio · 蒼月の第七聖典

**轻量级本地 Live2D 分层皮套驱动 · B站实时弹幕中枢 · 双语 AI 语音看板娘 · 可视化 1920×1080 直播场景编辑器**

*Lightweight Local Layered-PNG Live2D Avatar Engine · Bilibili Live Danmaku Hub · Bilingual AI Voice Companion · Visual 1920×1080 OBS Overlay Studio*

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-2956e0?style=flat-square&logo=python&logoColor=white)](#快速开始--quick-start)
[![OBS Browser Source](https://img.shields.io/badge/OBS-Transparent%20Source-1e42b8?style=flat-square)](#obs-接入指南--obs-setup)
[![GSV.CPP / Edge-TTS](https://img.shields.io/badge/TTS-GSV.CPP%20Vulkan%20%7C%20Edge--TTS-2bc960?style=flat-square)](#语音引擎配置--tts-configuration)
[![License: MIT (Code)](https://img.shields.io/badge/Code%20License-MIT-f3c969?style=flat-square)](#许可证与素材声明--license--assets-notice)

[简体中文](#-核心特性) · [English](#-english-overview) · [宣传视频](https://github.com/M0onbow/Seven-VTuber-Studio/releases/tag/v1.0.0) · [快速开始](#-快速开始--quick-start) · [OBS 接入](#-obs-接入指南--obs-setup) · [版权与合规声明](#-许可证与素材声明--license--assets-notice)

</div>

---

## 实景预览 / Screenshots

> **1080p 官方宣传片 / Official Promo Video (32s · 1920×1080 · 30fps)**
> 前往 [**v1.0.0 Release**](https://github.com/M0onbow/Seven-VTuber-Studio/releases/tag/v1.0.0) 查看完整发布说明，或直接下载观看 [**seven-promo.mp4**](https://github.com/M0onbow/Seven-VTuber-Studio/releases/download/v1.0.0/seven-promo.mp4)（含完整音频与三层模式 / OBS 透明同步实录）。

| 日系游戏风主控台（Main Console） | 可视化 1920×1080 场景编辑器（Scene Editor） |
| :---: | :---: |
| ![Main Console](docs/screenshots/01_console.png) | ![Scene Editor](docs/screenshots/02_editor.png) |

| 「苍蓝圣典」实时播流与小组件（Live Overlay） | OBS 100% 纯透明皮套与 AVG 对白气泡（Transparent OBS Source） |
| :---: | :---: |
| ![Live Overlay](docs/screenshots/03_overlay_live.png) | ![OBS Transparent](docs/screenshots/04_obs_transparent.png) |

---

## 核心特性

### 1. 原子分层 2K 实时皮套渲染引擎（无需商业 Live2D SDK）
* **全原子分层眼睛联动**：支持 6 套精细自定义表情（开心 / 认真 / 坏笑 / 委屈 / 尴尬 / 生气 / 无语 + 胡萝卜道具），每套表情独立拆分 `sclera / iris / eyelashes / eyebrows / blush / sweatdrop / mouth_open`，基于 Canvas `source-atop` 裁剪实现眼珠在眼眶内大角度追视**零越界、零黑圈**、左右眼独立平滑眨眼与独立挑眉。
* **多模态驱动**：支持**全局系统鼠标追视**（切到画画软件/游戏后台依然流畅追视）、**本地轻量 ONNX 摄像头面捕**（YuNet + 关键点模型，无需云端）与**音频口型平滑融合**。
* **OBS 透明输出红线**：`/?obs=1` 强制纯透明无底色输出，仅渲染皮套画布与专属 AVG 对白框，零控制台元素泄露。

### 2. 三层直播工作模式与双语语音中枢
* **① 半自动模式（Semi）**：全局鼠标追视 + 仅中文口述主播本人白名单弹幕（支持 `#` / `//` 跳过前缀与指定触发前缀）。
* **② 全自动模式（Auto）**：全局鼠标追视 + 本地 FAQ 零 Token 秒回 + OpenAI / Gemini / Ollama 兼容 AI 单次双语协议（`[情绪] 日文口语 || 中文翻译`）自动切表情与弹幕互动；支持**双向违禁词与防 Prompt 注入过滤**；**全自动下主播弹幕代口默认关闭**，可在主控台一键开启（强锁中文模型）。
* **③ 纯面捕模式（Mocap）**：本地摄像头面捕 + 麦克风实时对口型，停止一切 AI 与代口发声。
* **手机弹幕远程切模式**：主播在直播间发送 `/半自动`、`/全自动`、`/面捕` 即可远程切换模式。
* **只读弹幕安全锁**：代码内置硬锁 `ALLOW_BILI_SEND_DANMAKU = False`，绝不自动向 B 站直播间发送任何文本弹幕。

### 3. 本地无窗口 GSV.CPP (Vulkan 防黑屏守护) + Edge-TTS 自动兜底
* 静默托管本地 `GSV.CPP` 推理后端与文本侧车，绑定 Windows Job Object 退出必释放显存；自动匹配中/日双预设，超时或未就绪时无缝降级至免费 **Edge-TTS**，并内置首尾静音填充彻底根治浏览器 AudioContext 首句吞字。
* **多算力热切与防 TDR 黑屏守护**：默认开启独显安全模式（注入 `GGML_VK_DISABLE_COOPMAT2=1` 规避 RTX 50 系驱动与 DX12 游戏并发抢占导致的 TDR 黑屏），支持主控台一键切换 **Intel 核显 (`vulkan:1`) / 独显保守模式 / CPU 8 线程**；内置严格串行锁、504 死锁即时熔断释放 GPU 队列、后台 Watchdog 崩溃自动拉起、独显多次异常自动热切核显保命与启动静默预热。

### 4. 所见即所得 1920×1080 直播间场景编辑器（`/overlay?edit=1`）
* 支持多场景自由新建/复制/重命名/撤销（`Ctrl+Z`）、智能对齐吸附线、四角整体等比缩放与四边独立调框、本地图片直接拖入画布。
* 内置完整直播小组件套件：**实时 B 站弹幕框**（支持粉丝牌/大航海/房管/礼物/SC/新人进房欢迎流光卡）、**AVG 双语翻译气泡**、**Now Playing 音乐播放条**（4 套唱片样式 + 实时 FFT 频谱）、**独立音频波谱**、**罗马钟盘直播时钟 HUD**、**滚动公告条**、**网页插件槽**与 **16 枚快捷贴纸**。
* 针对 OBS 33.x libcef 提供播流态 `backdrop-filter` / `mask-image` 自动降级保护，长时间直播零崩溃。

---

## 系统架构 / Architecture

```mermaid
flowchart LR
  Bili["B站直播间 WebSocket\n(只读监听 · 扫码登录)"] --> Proxy["StudioAIProxy\n三层模式 / 安全过滤 / FAQ / LLM"]
  Cam["全局鼠标 / 本地 ONNX 面捕"] --> Server["server.py (HTTP + SSE)\n127.0.0.1:8765"]
  Proxy --> TTS["GSV.CPP (Vulkan)\n+ Edge-TTS 自动兜底"]
  TTS --> Server
  Media["Windows SMTC 音乐\n+ 音频 FFT 频谱"] --> Server
  Server --> Dock["主控台 /\n表情 · 语音 · 驱动 · 知识库"]
  Server --> OBS1["OBS 透明皮套源 /?obs=1\n纯透明画布 + AVG 气泡"]
  Server --> OBS2["OBS 直播场景源 /overlay\n编辑器 /overlay?edit=1"]
```

---

## 快速开始 / Quick Start

### 环境要求 / Prerequisites
* **OS**: Windows 10 / 11（推荐，完整支持 Windows SMTC 音乐联动、系统音频频谱与 GSV.CPP Job Object 管理；核心 Web 渲染与 Edge-TTS 亦可跨平台运行）
* **Python**: 3.9 ~ 3.12

### 1. 安装依赖 / Install Dependencies

```bash
git clone https://github.com/M0onbow/Seven-VTuber-Studio.git
cd Seven-VTuber-Studio
pip install -r requirements.txt
```

### 2. 启动工作台 / Launch Studio

* **Windows 双击启动**：直接双击 `start_studio.bat`
* **创建桌面图标**：双击 `create_desktop_shortcut.bat`，即可在 Windows 桌面生成带小七原画 App 图标的 `Seven VTuber Studio` 启动快捷方式
* **命令行启动**：

```bash
python server.py --port 8765
# 如暂未部署本地 GSV.CPP，可直接用 Edge-TTS 轻量启动：
python server.py --port 8765 --no-gsv
```

首次启动会自动从 `scenes.example.json` 与 `ai_knowledge.example.json` 初始化本地配置文件（已列入 `.gitignore`，不会污染仓库）。

### 3. 访问地址 / Local URLs

| 页面 | 地址 | 用途 |
| :--- | :--- | :--- |
| **主控台** | `http://127.0.0.1:8765/` | 模式切换、表情制御、语音/AI/B站登录与状态监测 |
| **OBS 纯透明皮套源** | `http://127.0.0.1:8765/?obs=1` | OBS 浏览器源（纯透明背景，叠加在游戏/画板上方） |
| **OBS 直播间场景源** | `http://127.0.0.1:8765/overlay` | OBS 1920×1080 直播框架、弹幕、音乐、时钟、翻译气泡 |
| **可视化场景编辑器** | `http://127.0.0.1:8765/overlay?edit=1` | 拖拽编排场景并一键同步 OBS |

---

## OBS 接入指南 / OBS Setup

1. 在 OBS 中新增 **浏览器源（Browser Source）**：
   * **场景层**：URL 填 `http://127.0.0.1:8765/overlay`，分辨率 `1920 × 1080`，勾选「不使用时关闭源」可不勾以保持 SSE 常连。
   * **皮套层**：URL 填 `http://127.0.0.1:8765/?obs=1`，分辨率建议 `1280 × 720` 或 `1080 × 1080`，放置在场景层之上（透明背景自动穿透）。
2. **防回音设计**：系统内置单端音频路由，当 OBS 加载 `/?obs=1` 时默认仅由 OBS 浏览器源出声，主控台自动静音（如需在主控台同步监听，可勾选「主控台监听」）。
3. 更多超清推流参数与细节请查看 [docs/OBS_GUIDE.md](docs/OBS_GUIDE.md)。

---

## 语音引擎配置 / TTS Configuration

* **零配置即用（Edge-TTS）**：若未安装本地 `GSV.CPP`，系统会自动平滑降级至免费 Edge-TTS（中文 `zh-CN-XiaoyiNeural` / 日文 `ja-JP-NanamiNeural`），开箱即用。
* **本地 GSV.CPP Vulkan 加速（可选）**：
  1. 下载并配置好 `GSV.CPP`（含 `GAG_config.json` 与中/日预设，例如 `sevenchinese` / `sevenjapenese`）。
  2. 设置环境变量 `GSV_CPP_ROOT=<你的 GSV.CPP 目录>`，或在主控台「语音」面板填写路径并重启 GSV。
* **隐私凭据隔离**：B 站扫码登录凭据保存在本地 `.bili_auth.json`，AI/TTS API Key 保存在 `.ai_proxy_auth.json`，**绝不写入 `scenes.json` 且均已加入 `.gitignore`**。

---

## English Overview

**Seven VTuber Studio** is a self-hosted, zero-Live2D-SDK VTuber studio and OBS broadcast overlay suite built with Python + HTML5 Canvas + SSE:

* **Atomic Layered 2K Avatar Engine**: 63 layered PNG parts with `source-atop` iris clipping, independent eye blinking, brow motion, global mouse gaze tracking, local ONNX webcam face tracking, and audio lip-sync fusion.
* **3-Layer Studio Modes**:
  1. **Semi-Auto (`semi`)**: Mouse gaze + whitelisted host danmaku voice proxy (Chinese preset).
  2. **Full-Auto (`auto`)**: Local 0-token FAQ + bilingual LLM (`[emotion] Japanese || Chinese`) with bidirectional safety & prompt-injection filters. Host proxy speech in auto mode is **OFF by default** and can be toggled on in the console (locked to Chinese preset).
  3. **Mocap (`mocap`)**: Local webcam face tracking + live microphone lip-sync.
* **WYSIWYG 1920×1080 Scene Editor (`/overlay?edit=1`)**: Drag-and-drop scene composer with snap guides, undo history, real-time Bilibili danmaku/gift/SC/welcome cards, AVG speech bubbles, Now Playing vinyl music bar with live FFT spectrum, Roman-dial clock HUD, marquee ticker, and OBS CEF stability guards.
* **Strictly Read-Only Danmaku**: `ALLOW_BILI_SEND_DANMAKU = False` is hardcoded; credentials stay isolated in `.bili_auth.json` and `.ai_proxy_auth.json` (git-ignored).

---

## 许可证与素材声明 / License & Assets Notice

* **源代码 / Source Code**：本项目全部源代码采用 [MIT License](LICENSE) 开源，欢迎自由学习、修改与二次开发。
* **演示视觉与角色素材 / Demonstration Visual & Character Assets**：
  * `assets/avatar_parts/` 与 `overlay_assets/` 中随附的角色拆件、贴纸与月姬风格参考图**不在 MIT 开源协议范围内**，相关原作版权归各自权利人（包括 TYPE-MOON 及原作者）所有。
  * 上述素材**仅供个人学习、技术研究与本地非商业演示**，**严禁任何形式的商业使用、付费分发或商用直播变现**。如需公开商用或长期直播，请先替换为您的原创美术素材。
