# 🎵 AudioMerge

**AudioMerge** is a beautiful, self-hosted web app that merges multiple audio and video files into one seamless output — powered by Flask and FFmpeg.

![Python](https://img.shields.io/badge/Python-3.9%2B-blue?style=flat-square)
![Flask](https://img.shields.io/badge/Flask-3.0%2B-green?style=flat-square)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-red?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)

---

## ✨ Features

- **Drag & Drop Upload** — Drop files directly into the browser
- **Smart Sorting** — Numeric (`Recording1`, `Recording2`...), alphabetical, or manual drag-to-reorder
- **14+ Formats Supported** — M4A, MP3, WAV, FLAC, OGG, AAC, OPUS, AIFF, MP4, MKV, MOV, AVI, WEBM
- **Multiple Output Formats** — Convert to any major audio or video format on merge
- **Silence Gaps** — Optionally insert silence between tracks (0–10 seconds)
- **Loudness Normalization** — EBU R128 loudness normalization via FFmpeg
- **Lossless Copy Mode** — Uses stream copy when possible for fast, quality-preserving merges
- **Live Progress** — Visual feedback during upload and processing
- **File Metadata** — Shows duration and file size for each uploaded file
- **Clean Output Stats** — Merged file count, total duration, and output size

---

## 📦 Requirements

- **Python 3.9+**
- **FFmpeg** (must be installed and in your `PATH`)
- pip packages: `flask`, `werkzeug`

---

## 🚀 Quickstart

### 1. Install FFmpeg

**macOS**
```bash
brew install ffmpeg
```

**Ubuntu / Debian**
```bash
sudo apt update && sudo apt install ffmpeg
```

**Windows**
Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to `PATH`.

### 2. Clone & Install

```bash
git clone https://github.com/your-username/audiomerge.git
cd audiomerge

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env and set a strong SECRET_KEY
```

### 4. Run

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

---

## 🗂 Project Structure

```
audiomerge/
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── .gitignore
├── README.md
├── templates/
│   └── index.html          # Jinja2 HTML template (all styles/JS inline)
├── uploads/                # Temporary upload storage (auto-created, gitignored)
└── outputs/                # Merged file output (auto-created, gitignored)
```

---

## 🔌 API Reference

AudioMerge exposes a simple JSON API:

### `POST /api/merge`

Merge uploaded files into one.

**Form fields:**

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| `files` | File[] | required | Audio/video files to merge |
| `output_name` | string | `merged_output` | Output filename (without extension) |
| `output_format` | string | `m4a` | Target format: `m4a`, `mp3`, `wav`, etc. |
| `sort_mode` | string | `numeric` | `numeric`, `alphabetical`, or `manual` |
| `add_silence` | float | `0` | Seconds of silence between tracks (0–10) |
| `normalize` | string | `false` | `true` to enable loudness normalization |

**Response:**

```json
{
  "success": true,
  "download_id": "uuid_merged_output.m4a",
  "filename": "merged_output.m4a",
  "files_merged": 3,
  "file_order": [
    { "name": "Recording1.m4a", "duration": "0:45" },
    { "name": "Recording2.m4a", "duration": "1:12" }
  ],
  "total_duration": "1:57",
  "output_size": 4823040
}
```

### `GET /api/download/<download_id>`

Download the merged output file by `download_id` from the merge response.

### `POST /api/probe`

Probe a single file for metadata (duration, size).

**Form field:** `file` — a single audio/video file.

---

## ⚙️ Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `SECRET_KEY` | `audiomerge-dev-secret` | Flask session secret (change in production!) |

---

## 🛡 Deployment Notes

For production, use a proper WSGI server:

```bash
pip install gunicorn
gunicorn app:app --workers 2 --timeout 300 --bind 0.0.0.0:8000
```

Or with Docker (example):

```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["gunicorn", "app:app", "--workers", "2", "--timeout", "300", "--bind", "0.0.0.0:8000"]
```

---

## 📝 License

MIT — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgements

- [FFmpeg](https://ffmpeg.org/) for powering all audio/video processing
- [Flask](https://flask.palletsprojects.com/) for the web framework
