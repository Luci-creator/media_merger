import os
import re
import subprocess
import tempfile
import uuid
import json
from pathlib import Path
from flask import Flask, request, render_template, send_file, jsonify, abort
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'audiomerge-dev-secret-change-in-prod')
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max upload

BASE_DIR = Path(__file__).parent
UPLOAD_FOLDER = BASE_DIR / 'uploads'
OUTPUT_FOLDER = BASE_DIR / 'outputs'
UPLOAD_FOLDER.mkdir(exist_ok=True)
OUTPUT_FOLDER.mkdir(exist_ok=True)

SUPPORTED_FORMATS = {
    'm4a': 'audio/mp4',
    'mp3': 'audio/mpeg',
    'wav': 'audio/wav',
    'aac': 'audio/aac',
    'ogg': 'audio/ogg',
    'flac': 'audio/flac',
    'wma': 'audio/x-ms-wma',
    'opus': 'audio/opus',
    'aiff': 'audio/aiff',
    'mp4': 'video/mp4',
    'mov': 'video/quicktime',
    'mkv': 'video/x-matroska',
    'avi': 'video/x-msvideo',
    'webm': 'video/webm',
}

OUTPUT_FORMATS = ['m4a', 'mp3', 'wav', 'aac', 'ogg', 'flac', 'opus', 'mp4', 'mkv', 'webm']

def extract_sort_key(filename):
    """Smart sort: extract all numbers for natural sort ordering."""
    parts = re.split(r'(\d+)', Path(filename).stem)
    return [int(p) if p.isdigit() else p.lower() for p in parts]

def allowed_file(filename):
    ext = Path(filename).suffix.lstrip('.').lower()
    return ext in SUPPORTED_FORMATS

def get_file_info(filepath):
    """Use ffprobe to get duration and other metadata."""
    try:
        cmd = [
            'ffprobe', '-v', 'quiet', '-print_format', 'json',
            '-show_format', '-show_streams', str(filepath)
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            duration = float(data.get('format', {}).get('duration', 0))
            size = int(data.get('format', {}).get('size', 0))
            return {'duration': duration, 'size': size}
    except Exception:
        pass
    return {'duration': 0, 'size': os.path.getsize(filepath)}

def format_duration(seconds):
    seconds = int(seconds)
    h, r = divmod(seconds, 3600)
    m, s = divmod(r, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"

@app.route('/')
def index():
    return render_template('index.html', output_formats=OUTPUT_FORMATS, supported=list(SUPPORTED_FORMATS.keys()))

@app.route('/api/merge', methods=['POST'])
def merge_files():
    if 'files' not in request.files:
        return jsonify({'error': 'No files uploaded'}), 400

    files = request.files.getlist('files')
    output_format = request.form.get('output_format', 'm4a').lower()
    output_name = request.form.get('output_name', 'merged_output').strip() or 'merged_output'
    sort_mode = request.form.get('sort_mode', 'numeric')  # numeric | alphabetical | manual
    add_silence = request.form.get('add_silence', '0')  # seconds of silence between tracks
    normalize = request.form.get('normalize', 'false') == 'true'

    if output_format not in OUTPUT_FORMATS:
        return jsonify({'error': f'Unsupported output format: {output_format}'}), 400

    valid_files = [f for f in files if f.filename and allowed_file(f.filename)]
    if len(valid_files) < 2:
        return jsonify({'error': 'Please upload at least 2 supported audio/video files'}), 400

    # Create session temp folder
    session_id = str(uuid.uuid4())
    session_dir = UPLOAD_FOLDER / session_id
    session_dir.mkdir()

    try:
        # Save files
        saved = []
        for f in valid_files:
            filename = secure_filename(f.filename)
            path = session_dir / filename
            f.save(path)
            saved.append((filename, path))

        # Sort
        if sort_mode == 'numeric':
            saved.sort(key=lambda x: extract_sort_key(x[0]))
        elif sort_mode == 'alphabetical':
            saved.sort(key=lambda x: x[0].lower())
        # 'manual' = keep upload order

        # Get info for each file
        file_infos = []
        total_duration = 0
        for name, path in saved:
            info = get_file_info(path)
            total_duration += info['duration']
            file_infos.append({'name': name, 'duration': format_duration(info['duration'])})

        # Build ffmpeg concat list
        list_file = session_dir / 'filelist.txt'
        silence_sec = max(0, min(10, float(add_silence or 0)))

        if silence_sec > 0:
            # Generate silence file
            silence_path = session_dir / 'silence.wav'
            subprocess.run([
                'ffmpeg', '-y', '-f', 'lavfi',
                '-i', f'anullsrc=r=44100:cl=stereo',
                '-t', str(silence_sec),
                str(silence_path)
            ], capture_output=True, check=True)

            with open(list_file, 'w') as lf:
                for i, (_, path) in enumerate(saved):
                    lf.write(f"file '{path}'\n")
                    if i < len(saved) - 1:
                        lf.write(f"file '{silence_path}'\n")
        else:
            with open(list_file, 'w') as lf:
                for _, path in saved:
                    lf.write(f"file '{path}'\n")

        # Sanitize output filename
        safe_name = re.sub(r'[^\w\-.]', '_', output_name)
        output_filename = f"{safe_name}.{output_format}"
        output_path = OUTPUT_FOLDER / f"{session_id}_{output_filename}"

        # Build ffmpeg command
        cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_file)]

        if normalize:
            cmd += ['-af', 'loudnorm=I=-16:TP=-1.5:LRA=11']

        # Format-specific encoding options
        if output_format == 'mp3':
            cmd += ['-c:a', 'libmp3lame', '-q:a', '2']
        elif output_format in ('m4a', 'aac'):
            cmd += ['-c:a', 'aac', '-b:a', '192k']
        elif output_format == 'wav':
            cmd += ['-c:a', 'pcm_s16le']
        elif output_format == 'flac':
            cmd += ['-c:a', 'flac']
        elif output_format == 'ogg':
            cmd += ['-c:a', 'libvorbis', '-q:a', '4']
        elif output_format == 'opus':
            cmd += ['-c:a', 'libopus', '-b:a', '128k']
        elif output_format in ('mp4', 'mov'):
            cmd += ['-c:a', 'aac', '-b:a', '192k', '-c:v', 'copy']
        elif output_format == 'mkv':
            cmd += ['-c', 'copy']
        elif output_format == 'webm':
            cmd += ['-c:a', 'libvorbis']
        else:
            cmd += ['-c', 'copy']

        cmd.append(str(output_path))

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            return jsonify({'error': f'FFmpeg error: {result.stderr[-800:]}'}), 500

        out_info = get_file_info(output_path)
        return jsonify({
            'success': True,
            'download_id': f"{session_id}_{output_filename}",
            'filename': output_filename,
            'files_merged': len(saved),
            'file_order': file_infos,
            'total_duration': format_duration(out_info['duration']),
            'output_size': out_info['size'],
        })

    except subprocess.TimeoutExpired:
        return jsonify({'error': 'Processing timed out. Try with smaller files.'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        # Clean up session uploads
        import shutil
        try:
            shutil.rmtree(session_dir, ignore_errors=True)
        except Exception:
            pass

@app.route('/api/download/<path:download_id>')
def download_file(download_id):
    # Security: only allow safe filenames
    if '..' in download_id or '/' in download_id:
        abort(400)
    file_path = OUTPUT_FOLDER / download_id
    if not file_path.exists():
        abort(404)
    filename = '_'.join(download_id.split('_')[5:])  # strip uuid prefix
    return send_file(file_path, as_attachment=True, download_name=filename)

@app.route('/api/probe', methods=['POST'])
def probe_file():
    """Quick probe a single file for metadata."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file'}), 400
    f = request.files['file']
    if not allowed_file(f.filename):
        return jsonify({'error': 'Unsupported format'}), 400

    tmp = tempfile.NamedTemporaryFile(suffix=Path(f.filename).suffix, delete=False)
    f.save(tmp.name)
    info = get_file_info(tmp.name)
    os.unlink(tmp.name)
    info['duration_fmt'] = format_duration(info['duration'])
    info['size_fmt'] = f"{info['size'] / 1024 / 1024:.1f} MB"
    return jsonify(info)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
