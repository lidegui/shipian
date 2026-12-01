"""Create a locally ad-hoc signed test zip; does not notarize or publish."""
import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--app', type=Path, default=Path('src-tauri/target/release/bundle/macos/拾片.app'))
args = parser.parse_args()
if platform.system() != 'Darwin':
    parser.error('This packaging step runs on macOS only')
app = args.app.resolve()
if not (app / 'Contents' / 'MacOS' / 'shipian').is_file():
    parser.error('Build the macOS app first')
# Sign the complete local test bundle, without a Developer ID or notarization.
subprocess.run(['codesign', '--force', '--deep', '--sign', '-', str(app)], check=True)
subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
out = Path(__file__).resolve().parents[1] / 'releases'
out.mkdir(exist_ok=True)
version = json.loads((Path(__file__).resolve().parents[1] / 'package.json').read_text())['version']
archive = out / f'Shipian-{version}-macOS-{platform.machine()}.zip'
subprocess.run(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(app), str(archive)], check=True)
with archive.open('rb') as f:
    digest = hashlib.file_digest(f, 'sha256').hexdigest()
archive.with_suffix('.zip.sha256').write_text(f'{digest}  {archive.name}\n', encoding='utf-8')
print(archive)
print(f'{archive.stat().st_size / 1024**2:.1f} MiB, SHA-256 {digest}')
