# ASIN Video Automation — Human-in-the-loop product video assembly pipeline

> **Streamlit pipeline connecting Amazon ASIN product records, local media assets, Gemini script/subtitle generation, Google Cloud Text-to-Speech narration, and FFmpeg video rendering.**

- **Role:** Project Management Intern (May–August 2025) — sole developer designing and building the internal application end to end
- **Stack:** Python, Streamlit, pandas, openpyxl, Selenium / Requests + BeautifulSoup, Google Gemini (`google-generativeai`), Google Cloud Text-to-Speech, FFmpeg / `ffprobe`, OpenCV, Pillow, `soundfile`
- **Entrypoint:** [`webapp.py`](webapp.py) · **Quick Start (VI):** [`QUICK_START.md`](QUICK_START.md) · **License:** [`LICENSE`](LICENSE)

---

## 1. Problem & Operational Context

Preparing short-form Amazon product marketing videos required manually moving between product listings, Excel tracking sheets, raw video/image folders, ad-copy drafting, voice-over synthesis, subtitle formatting, and branded video editing. Keeping product metadata, narration timing, and local media paths aligned across multiple SKUs (identified by 10-character Amazon Standard Identification Numbers, or **ASINs**) was error-prone and repetitive.

I built an internal Streamlit pipeline (`webapp.py`) that uses a session-scoped Excel workbook (`all_<session_id>.xlsx`) as a single stateful ledger linking each ASIN to its media clips, scraped product data, prompts, subtitle text, voice-over audio, validation statuses, and final rendered MP4.

---

## 2. Pipeline Architecture

```mermaid
flowchart TD
    A["1. Config & Assets<br/>Gemini Key, TTS JSON, Logo, Audio1, Outro"] --> B["2. Media Scan & ASIN Mapping<br/>get_add.py · natural_sort_key()"]
    B --> G1{{"Human Gate 1<br/>Drag-and-Drop Media Order"}}
    G1 --> C["3. Duration Calculation<br/>get_add.py · OpenCV FPS/frames"]
    C --> D["4.1 Amazon Crawl<br/>prompt.py · requests -> Selenium fallback"]
    D --> G2{{"Human Gate 2<br/>Review / Manual Fallback Entry"}}
    G2 --> E["4.2 Prompt Assembly<br/>prompt.py · Top 5 bullets + WPM target"]
    E --> G3{{"Human Gate 3<br/>Edit Prompts in Data Editor"}}
    G3 --> F["5. Subtitle Extraction<br/>sub.py · Gemini product name"]
    F --> G4{{"Human Gate 4<br/>Edit Subtitles in Data Editor"}}
    G4 --> G["6. Ad Script Generation<br/>script_gemini.py · ±20% word-count loop"]
    G --> H["7. Voice-Over Synthesis<br/>tts.py · Google Cloud TTS + 115% check"]
    H --> G5{{"Human Gate 5<br/>Voice Review, WPM Adjust & Retry"}}
    G5 --> I["8. Video Rendering<br/>video.py · FFmpeg filter_complex"]
    I --> G6{{"Human Gate 6<br/>Logo/Sub Preview, MP4 Preview & Full Table"}}
    G6 --> J["9. Cleanup<br/>clean.py · Remove session Excel temp"]
```

### Code-Verified Technical Specifications

The original user documentation listed several specs that differ from the actual implementation; verified behavior in [`video.py`](video.py) and [`script_gemini.py`](script_gemini.py) is:

- **Render Resolution & Engine:** `video.py` renders **1920×1080 (16:9 landscape, 29.97 fps, `yuv420p`, BT.709 color space, H.264 `libx264` or GPU NVENC, AAC 197 kbps / 48 kHz)** using direct **`ffmpeg` `filter_complex` subprocess calls** (the `moviepy` import in `video.py` is unused at runtime).
- **Duration Rules (`video.py`):**
  - `calculate_body_duration()` sets clip 0 to `5.0s` when `cut_media2=True` (via a 9-second center trim sped up by `9/5` in FFmpeg when duration ≥ 9s), caps clip 1 at `38.9s` (and speeds up clip 1 to `31.9s` in `filter_complex` if duration > `31.9s`), and sums remaining clips.
  - `Audio2` (voice-over) is trimmed to `min(max(body_dur - 0.1, 0.0), 44.8)` seconds before mixing.
  - `outro_path` (when provided) is capped at 3 seconds (`-t 3`) and concatenated after the main body.
- **Word-Count Target Naming:** The Excel column is named `WordsPerSecond`, but `prompt.py` and `script_gemini.py` treat its default (`155`–`160`) as **words per minute** (`round(duration / 60 * wps)`).
- **Concurrency Behavior:** `prompt.py` uses `ThreadPoolExecutor(max_workers=5)` (requests) or `2` (Selenium); `script_gemini.py` uses `min(50, max(5, cpu_count * 10))` threads; `tts.py` uses `min(4, len(tasks))` threads; `video.py` creates a `ProcessPoolExecutor(max_workers=2)` but calls `.result()` inside the row loop, so rendering runs sequentially per ASIN.

---

## 3. Human Review Gates

Rather than running as an unmonitored black box, [`webapp.py`](webapp.py) enforces human-in-the-loop checkpoints between automated stages:

1. **Media Order Gate (`streamlit-sortables`):** Operators inspect and reorder `Media2..MediaN` clips per ASIN via drag-and-drop before duration calculation.
2. **Crawl & Manual Fallback Gate (`get_failed_asins_info` / `update_manual_product_data`):** ASINs blocked by Amazon anti-bot checks or missing titles are surfaced with direct product URLs so operators can manually enter `ProductTitle` and `Bullets`.
3. **Prompt Review Gate:** Generated `BasePrompt` and `Prompt` columns are editable in an interactive `st.data_editor` before calling Gemini.
4. **Subtitle Review Gate:** Shortened product names extracted by `sub.py` can be edited inline before burning text onto video via FFmpeg `drawtext`.
5. **Voice Duration & WPM Gate (`check_voice_duration_issues` / `adjust_wpm_for_problem_asins`):** `tts.py` flags any ASIN whose synthesized audio exceeds `115%` of video duration (`VoiceDurationCheck = "Failed: too long"`). The UI recommends a scaled WPM targeting `110%`, clears downstream fields, and supports retrying only unsatisfied rows.
6. **Pre-Render & Post-Render Preview Gate:** Operators preview logo placement and subtitle styling on a Pillow-rendered `1920×1080` canvas before rendering, then inspect rendered MP4s and the full session table afterward.

---

## 4. Results & Verification of the `60 → 15 min` Claim

- **Operational observation:** In the author's day-to-day internship workflow, using the integrated tool reduced processing time from roughly **60 minutes to 15 minutes** (an approximate 75% reduction).
- **Evidence audit & unit flag:** **The exact unit for `60 → 15 min` (single video vs. multi-ASIN batch) cannot be verified from the codebase or work archive.**
  - No benchmark script, timing log, or breakdown of hands-on prep time vs. API/FFmpeg compute time was recorded.
  - `QUICK_START.md` documents an estimated render time of `~2 minutes` for 1 video, while internal work archive folders contain batches of 9–18 rendered videos (`[17 garden] final`, `black_final`).
  - Accordingly, `60 → 15 min` is reported strictly as an unbenchmarked operational estimate rather than a controlled performance measurement.

---

## 5. UI Screenshots

Captured from the Streamlit application (`webapp.py`) using sanitized sample ASIN records and `sample_logo.png`:

### Config, Folder Setup & Activity Logs
![Config, Folder Setup and Activity Logs](docs/screenshots/01_config_sidebar.png)

### Drag-and-Drop Media Ordering & Duration Calculation
![Drag-and-Drop Media Ordering and Duration Calculation](docs/screenshots/02_media_order_duration.png)

### Product Information, Prompt Generation & Subtitle Editor
![Product Information, Prompt Generation and Subtitle Editor](docs/screenshots/03_review_editor.png)

### 1920×1080 Logo & Subtitle Preview + Audio Mixing
![1920x1080 Logo and Subtitle Preview with Audio Mixing](docs/screenshots/04_preview_and_presets.png)

---

## 6. Sample Input & Output

Derived from a real session workbook schema (`all_<session_id>.xlsx`, sanitized paths and truncated prose):

### Input Directory & Sheet Seed
```text
input/
└── B0DRVK9B6D/
    ├── B0DRVK9B6D.MOV
    ├── B0DRVK9B6D_2.MOV
    └── B0DRVK9B6D_3.MOV
```

### Populated Session Row (Sanitized Example)

| Column | Sample Value |
|---|---|
| `ASIN` | `B0DRVK9B6D` |
| `Media1` | `./sample_logo.png` |
| `Media2` – `Media4` | `./input/B0DRVK9B6D/B0DRVK9B6D.MOV`, `..._2.MOV`, `..._3.MOV` |
| `Audio1` | `./assets/audio1.mp3` |
| `Duration` | `59.13` (seconds) |
| `ProductTitle` | `GY20661 Air Filter Oil Filter Tune Up Kit - Compatible with John D L11...` |
| `WordCount` / `WordsPerSecond` | `158` target words (`155` WPM setting) |
| `Subtitle` | `GY20661 Air Filter Oil Filter Tune Up Kit` |
| `Script` | `"Is your lawn mower struggling to perform its best? Don't let a clogged air filter..."` |
| `Check` | `✅ OK: 148 words (1 attempts)` |
| `Audio2` | `./voice/B0DRVK9B6D_voice.mp3` |
| `VoiceDurationCheck` | `OK` |
| `Final` | `./output/B0DRVK9B6D.mp4` |

---

## 7. Prompt Versioning Note

Prompts are currently **hardcoded inline** rather than stored in versioned template files:
- **Ad script prompt (`prompt.py`):** 5-part structure (*Hook → Solution → Benefits → Urgency → Call-to-action*) enforcing an exact `word_count` target (`round(duration / 60 * wpm)`), combined with `ProductTitle` and up to the top 5 `Bullets` (>10 chars).
- **Subtitle extraction prompt (`sub.py`):** Single-shot example prompt stripping compatibility lists and filler from Amazon titles into `<part number> <product name>`.

For future iterations, externalizing these prompts into versioned YAML/JSON files and logging the prompt version per Excel row would allow A/B evaluation across script quality and TTS pacing.

---

## 8. Derivable API Usage & Cost per Video

Actual USD cost per video was not logged and depends on retry frequency, free-tier quotas, and current Google pricing. Code constants determine the per-video API footprint:

| Service | Model / Voice (`code ref`) | Calls per Video | Payload Footprint |
|---|---|---|---|
| **Google Gemini** | `gemini-2.5-flash-lite-preview-06-17` (`sub.py`, `script_gemini.py`) | **2 calls** happy path (1 subtitle + 1 script); up to **11 calls** if script hits `max_retry=10` | Subtitle: product title + ~110-word instruction; Script: title + ≤5 bullets + ~125-word prompt → ~115–155-word output |
| **Google Cloud TTS** | `en-US-Chirp-HD-D`, `speaking_rate=1.05`, MP3 (`tts.py`) | **1 synthesis call** (up to 3 retries on `ResourceExhausted` 429) | For a ~45–60s video at 155 WPM: ~115–155 words (approx. 700–1,000 characters) |

---

## 9. Error Handling & Retry Architecture

| Stage / Module | Failure Mode Handled | Retry / Fallback Behavior |
|---|---|---|
| **Amazon Crawl** ([`prompt.py`](prompt.py)) | HTTP 404/503, timeouts, CAPTCHA / Robot Check, ≤3 images (`INVALID_ASIN`) | Connectivity check tries `requests` first, then falls back to headless Edge Selenium (`max_retries=2`, progressive `3s`/`6s` backoff). Invalid ASINs are pruned; failed ASINs route to manual entry in UI. |
| **Subtitle Extraction** ([`sub.py`](sub.py)) | Gemini API exception or malformed response | Logs full traceback and **falls back to raw `ProductTitle`** so rendering is not blocked. |
| **Script Generation** ([`script_gemini.py`](script_gemini.py)) | API exception, empty candidate, or word count outside `±20%` (`tol=0.2`) | Retries up to **`max_retry=10`** (`1s` sleep between attempts), tracks closest-diff script (`best_script`), appends `"Thank you for choosing us!"` if still below `allowed_min`, and records status in `Check`. |
| **Text-to-Speech** ([`tts.py`](tts.py)) | Empty script, `ResourceExhausted` (HTTP 429), audio > `115%` of video duration | Retries 429 up to **`max_retry=3`** with exponential backoff (`2**attempt` seconds). Flags long audio as `Failed: too long` for WPM adjustment and `retry_mode=True` rerun. |
| **Video Rendering** ([`video.py`](video.py)) | Missing font, FFmpeg `CalledProcessError`, temp file cleanup failure | Cross-platform font detection (`get_system_font`, `get_ffmpeg_font_path`) with fallback; captures `FFMPEG STDERR` into returned log string per ASIN; `try/except` around temp `*_a2.wav` removal. |

---

## 10. Quick Setup & Tests

1. **Install FFmpeg** (required on system `PATH`) and Python 3.8+.
2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *(Or use [`requirements.bat`](requirements.bat) on Windows / [`install.sh`](install.sh) on macOS & Linux.)*
3. **Configure credentials locally (never commit):** see [`.env.example`](.env.example). Upload your Google Cloud TTS JSON key and enter your Gemini API key inside the Streamlit UI.
4. **Run the app:**
   ```bash
   streamlit run webapp.py
   ```
   *(Or double-click [`run.bat`](run.bat) on Windows / [`run.command`](run.command) on macOS & Linux.)*
5. **Run unit tests (duration & subtitle logic):**
   ```bash
   python -m unittest discover -s tests -v
   ```

---
---

# 🎬 ASIN Video Automation (Hướng dẫn sử dụng — Tiếng Việt)

> **Công cụ tự động tạo video marketing sản phẩm từ ASIN Amazon**

Ứng dụng Streamlit đa nền tảng giúp tạo video quảng cáo sản phẩm một cách tự động từ danh sách ASIN Amazon, bao gồm crawl thông tin, tạo script, voice-over, và render video hoàn chỉnh.

## 🚀 **Cách chạy ứng dụng (QUAN TRỌNG!)**

### **🪟 Windows**
**Bước 1: Cài đặt lần đầu** 
👆 **Chạy file:** `requirements.bat` với quyền Administrator

**Bước 2: Chạy ứng dụng**
👆 **Bấm đúp vào file:** `run.bat` 

### **🍎 macOS / 🐧 Linux**
**Bước 1: Cài đặt lần đầu**
```bash
chmod +x install.sh
./install.sh
```

**Bước 2: Cấp quyền chạy ứng dụng lần đầu**
```bash
chmod +x run.command
```
**Bước 3: Chạy ứng dụng**
👆 **Bấm đúp vào file:** `run.command` 

### **Bước 3: Sử dụng**
- Trình duyệt sẽ tự động mở tại: `http://localhost:8501`
- Nếu không tự mở, nhập link trên vào trình duyệt

---

## ✨ Tính năng chính

### 📊 **Quản lý dữ liệu**
- Import/đồng bộ danh sách ASIN từ Excel
- Tự động crawl thông tin sản phẩm từ Amazon
- Tính toán thời lượng video tự động
- Quản lý media files (hình ảnh, video, audio)

### 🤖 **AI-Powered Content Generation**
- **Gemini AI Integration**: Tạo script và subtitle thông minh
- **Google Cloud TTS**: Chuyển đổi text thành voice chất lượng cao
- **Prompt Engineering**: Tạo prompts tối ưu cho từng sản phẩm

### 🎥 **Video Production**
- **FFmpeg Engine**: Render video chất lượng cao với cross-platform font support
- **Custom Branding**: Logo, outro tùy chỉnh
- **Flexible Layout**: Điều chỉnh subtitle, logo positioning
- **Batch Processing**: Xử lý hàng loạt video theo danh sách ASIN

### 🚀 **Workflow Automation**
- **Pipeline Presets**: Các quy trình được cài đặt sẵn
- **Step-by-step Execution**: Chạy từng bước hoặc tự động
- **Progress Tracking**: Theo dõi tiến trình real-time
- **Error Handling**: Xử lý lỗi và retry

## 🛠️ Yêu cầu hệ thống

### **🪟 Windows**
- Windows 10/11 
- Python 3.8+ 
- 4GB RAM (8GB khuyến nghị)
- 2GB dung lượng trống

### **🍎 macOS**
- macOS 10.14+ (Mojave)
- Python 3.8+
- Homebrew (để cài FFmpeg)
- 4GB RAM (8GB khuyến nghị)

### **🐧 Linux**
- Ubuntu 18.04+ / Debian 10+ / CentOS 8+
- Python 3.8+
- FFmpeg support
- 4GB RAM (8GB khuyến nghị)

## 🎯 Hướng dẫn sử dụng nhanh

### **🎮 Sử dụng Presets (Khuyến nghị)**

Sau khi ứng dụng mở, cuộn xuống **"🚀 9. Run Complete Pipeline"**:

1. **📊 Chuẩn bị data**: Crawl info + tính duration
2. **🎵 Sub + Voice**: Tạo subtitle + voice-over  
3. **🎬 Render**: Render video cuối cùng
4. **🚀 Full**: Chạy toàn bộ pipeline

### **⚙️ Cấu hình cơ bản**

#### **Bước 1: Upload files**
```
1. Upload file Excel chứa danh sách ASIN (hoặc để app tự quét từ thư mục input)
2. Chọn thư mục input chứa media theo mã ASIN
3. Upload logo (PNG/JPG)
4. Upload outro video (MP4) nếu dùng preset Right-Logo + Outro
```

#### **Bước 2: API Settings**
```
1. Nhập Gemini API Key (để tạo script và subtitle)
2. Upload Google Cloud TTS credentials JSON (để tạo voice)
3. Chọn output folder cho video
```

#### **Bước 3: Chạy Pipeline**
```
1. Chọn một preset phù hợp
2. Bấm "🏃‍♂️ Chạy các bước đã chọn"
3. Theo dõi progress trong Activity Logs
```

## 📊 Chuẩn bị dữ liệu

### **Excel File Format**
```csv
ASIN
B08XXXXXXXXX
B09XXXXXXXXX  
B10XXXXXXXXX
```

## 🎨 Tùy chỉnh Video

### **Layout & Brand Presets**
- **Left-Logo**: Logo góc trái, audio nền mặc định 8%
- **Right-Logo + Outro**: Logo góc phải, audio nền mặc định 10% (13% trong preset Full), hỗ trợ outro 3s

### **Video Settings**
- **Độ phân giải**: 1920x1080 (16:9 - Full HD, 29.97 fps)
- **Vị trí logo**: Tùy chỉnh X/Y coordinates và tỉ lệ %
- **Subtitle styling**: Font tự động theo hệ điều hành
- **Audio mixing**: Cân bằng âm lượng background/voice

### **Cross-Platform Font Support**
- **Windows**: Arial Bold, Arial, Calibri Bold
- **macOS**: Arial, Helvetica
- **Linux**: DejaVu Sans Bold, Liberation Sans Bold

## 🔧 Xử lý sự cố

### **❌ Lỗi thường gặp**

**Windows: "FFmpeg not found"**
```
→ Chạy lại requirements.bat với quyền Administrator
→ Hoặc cài thủ công: choco install ffmpeg-full
```

**macOS: "FFmpeg not found"**
```
→ Cài Homebrew: /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
→ Chạy: brew install ffmpeg
```

**Linux: "FFmpeg not found"**
```
→ Ubuntu/Debian: sudo apt install ffmpeg
→ CentOS/RHEL: sudo yum install ffmpeg
→ Arch: sudo pacman -S ffmpeg
```

**"Streamlit command not found"**
```
→ Chạy: python3 -m pip install streamlit (macOS/Linux)
→ Chạy: python -m pip install streamlit (Windows)
→ Hoặc sử dụng: python3 -m streamlit run webapp.py
```

**"API Key Invalid"**
```
→ Kiểm tra Gemini API key trong settings
→ Verify Google Cloud TTS credentials file
```

**"Font not found" (chỉ xảy ra trên Linux cũ)**
```
→ Cài font: sudo apt install fonts-dejavu fonts-liberation
→ Hoặc: sudo yum install dejavu-sans-fonts liberation-fonts
```

### **🚀 Tối ưu hiệu suất**
- Sử dụng SSD cho temp files
- 8GB+ RAM cho batch processing  
- Đóng browser tabs không cần thiết
- Cleanup temp files định kỳ

## 🌐 Kiểm tra tương thích

### **Platform Compatibility Matrix**

| Feature | Windows | macOS | Linux | Notes |
|---------|---------|-------|-------|-------|
| **Video Rendering** | ✅ | ✅ | ✅ | FFmpeg required |
| **Font Rendering** | ✅ | ✅ | ✅ | Auto font detection |
| **Web Scraping** | ✅ | ✅ | ✅ | Edge/Requests |
| **Audio Processing** | ✅ | ✅ | ✅ | Cross-platform |
| **File Paths** | ✅ | ✅ | ✅ | Pathlib/os.path used |
| **Installation** | Auto | Auto | Auto | Package scripts |

## 📞 Hỗ trợ

**🆘 Nếu gặp vấn đề:**
1. Kiểm tra Activity Logs trong ứng dụng
2. Chạy lại installation script phù hợp với OS
3. Restart máy tính và thử lại
4. Kiểm tra system fonts có tồn tại

**📧 Liên hệ:** nguyen.ducviet.766@gmail.com

---

<div align="center">

### **🪟 WINDOWS:** Chạy `requirements.bat` → `run.bat` ⚙️
### **🍎 macOS:** `./install.sh` → `./run.command` 🚀  
### **🐧 LINUX:** `./install.sh` → `./run.command` 🐧
### **🌐 MANUAL:** `pip install -r requirements.txt` → `streamlit run webapp.py` 🎮

**🌟 Cross-Platform Support - Chạy được trên Windows, macOS và Linux**

**🌟 Được phát triển bởi Nguyen Duc Viet**

</div>
