"""Run with engine/.venv Python; packages interpreter, adapters and static FFmpeg."""
import os
import importlib.metadata
import shutil
import subprocess
import sys
from pathlib import Path
import imageio_ffmpeg

root = Path(__file__).resolve().parents[1]
engine = root / 'engine'
ff = imageio_ffmpeg.get_ffmpeg_exe()
# Give the bundled executable a predictable name, independent of wheel naming.
staging = engine / 'build' / 'ffmpeg'
staging.mkdir(parents=True, exist_ok=True)
binary = staging / ('ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
shutil.copy2(ff, binary)
subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
    '--name', 'video-engine', '--distpath', str(engine / 'dist'), '--workpath', str(engine / 'build' / 'pyinstaller'),
    '--specpath', str(engine), '--collect-all', 'playwright', '--collect-all', 'yt_dlp',
    '--add-binary', str(binary) + os.pathsep + 'bin', str(engine / 'worker.py')], check=True, cwd=engine)
licenses = engine / 'dist' / 'video-engine' / 'third-party-licenses'
licenses.mkdir(exist_ok=True)
for name in ('yt-dlp', 'playwright', 'greenlet', 'imageio-ffmpeg', 'pyinstaller'):
    dist = importlib.metadata.distribution(name)
    for entry in dist.files or []:
        if '.dist-info/' in str(entry) and any(word in entry.name.lower() for word in ('license', 'copying', 'notice')):
            source = Path(dist.locate_file(entry))
            if source.is_file():
                target = licenses / name / str(entry).split('.dist-info/', 1)[1]
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
license_report = subprocess.run([ff, '-L'], capture_output=True, check=True)
(licenses / 'ffmpeg-build-and-license.txt').write_bytes(license_report.stdout + license_report.stderr)
python_license = Path(sys.base_prefix) / 'lib' / 'python3.12' / 'LICENSE.txt'
for candidate in (python_license, Path(sys.base_prefix) / 'LICENSE.txt'):
    if candidate.is_file():
        shutil.copy2(candidate, licenses / 'Python-LICENSE.txt')
        break
# Do not include any browser profiles. Browser runtime is supplied by installed Edge/Chrome.
print('Ready:', engine / 'dist' / 'video-engine')
