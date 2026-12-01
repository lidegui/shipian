"""One operation per process; JSONL stdin/stdout, no user-browser profile access."""
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

CANCEL = threading.Event()
LOCK = threading.Lock()
MOBILE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) '
          'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
HOSTS = {'bilibili.com', 'b23.tv', 'douyin.com', 'iesdouyin.com',
         'xiaohongshu.com', 'rednote.com', 'xhslink.cn', 'xhslink.com'}


class Cancelled(Exception):
    pass


def check():
    if CANCEL.is_set():
        raise Cancelled()


def emit(kind, **data):
    with LOCK:
        print(json.dumps({'type': kind, **data}, ensure_ascii=False), flush=True)


def host_is(host, base):
    return host == base or host.endswith('.' + base)


def valid_share(url):
    try:
        p = urllib.parse.urlsplit(url)
        return p.scheme in ('http', 'https') and not p.username and any(host_is(p.hostname or '', h) for h in HOSTS)
    except ValueError:
        return False


def share_url(text):
    text = re.sub('[\u200b\u2060\ufeff]', '', text)
    for m in re.finditer(r'''https?://[^\s<>【】"'“”‘’「」『』，。；！]+''', text, re.IGNORECASE):
        url = m[0].rstrip('.,;!，。；！)）]}》')
        if valid_share(url):
            return url
    raise ValueError('请粘贴 B站、抖音或小红书的视频分享链接。')


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not valid_share(newurl):
            raise ValueError('分享链接跳转到未知网站，请检查链接。')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_page(url, ua='Mozilla/5.0'):
    check()
    req = urllib.request.Request(url, headers={'User-Agent': ua})
    with urllib.request.build_opener(Redirect()).open(req, timeout=15) as r:
        final, body = r.geturl(), r.read(4_000_000).decode('utf-8', 'replace')
    check()
    return final, body


def ffmpeg():
    bundled = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'bin' / ('ffmpeg.exe' if os.name == 'nt' else 'ffmpeg')
    if bundled.is_file():
        return str(bundled)
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


class Log:
    def debug(self, message): pass
    def warning(self, message): pass
    def error(self, message): pass


def ydl_options():
    return {'quiet': True, 'logger': Log(), 'cachedir': False, 'noplaylist': True,
            'socket_timeout': 15, 'retries': 1, 'extractor_retries': 0,
            'ffmpeg_location': ffmpeg(), 'progress_hooks': [progress],
            'postprocessor_hooks': [post_progress], 'continuedl': False}


LAST_PROGRESS = 0.0


def progress(data):
    global LAST_PROGRESS
    check()
    now = time.monotonic()
    if now - LAST_PROGRESS < .2 and data.get('status') != 'finished':
        return
    LAST_PROGRESS = now
    total = data.get('total_bytes') or data.get('total_bytes_estimate')
    emit('progress', stage='下载中' if data.get('status') == 'downloading' else '正在处理媒体',
         downloaded=data.get('downloaded_bytes', 0), total=total,
         percent=min(99, 100 * data.get('downloaded_bytes', 0) / total) if total else None,
         speed=data.get('speed'), eta=data.get('eta'))


def post_progress(data):
    check()
    emit('progress', stage='正在合并音视频', percent=None)


def stream_id(prefix, stream):
    identity = [stream.get(k) for k in ('width', 'height', 'vcodec', 'tbr', 'format_note')]
    return prefix + hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:16]


def direct_format(prefix, url, width, height, codec='h264', bitrate=0, note=''):
    if urllib.parse.urlsplit(url).scheme not in ('http', 'https'):
        raise ValueError('平台返回了无法下载的媒体地址。')
    item = {'url': url, 'width': width, 'height': height, 'vcodec': codec,
            'acodec': 'aac', 'ext': 'mp4', 'tbr': bitrate, 'format_note': str(note)}
    item['format_id'] = stream_id(prefix, item)
    return item


def xhs(url):
    final, html = read_page(url, MOBILE)
    expected = re.search(r'/(?:explore|discovery/item)/([a-f0-9]+)', final)
    state = re.search(r'window\.__INITIAL_STATE__\s*=\s*(.*?)</script>', html, re.S)
    if not expected or not state:
        raise ValueError('当前未能读取公开笔记。链接可能失效，或平台要求登录/验证。')
    raw = re.sub(r'"(?:\\.|[^"\\])*"|\bundefined\b', lambda m: 'null' if m[0] == 'undefined' else m[0], state[1])
    data = json.loads(raw)
    note = data.get('noteData', {}).get('data', {}).get('noteData')
    if not note:
        note = data.get('note', {}).get('noteDetailMap', {}).get(expected[1], {}).get('note')
    if not note or note.get('noteId') != expected[1]:
        raise ValueError('未找到与分享链接匹配的笔记，请重新分享链接。')
    if note.get('type') != 'video':
        raise ValueError('这是图文笔记，目前只支持视频。')
    video = note.get('video', {})
    media = video.get('media', {})
    if media.get('video', {}).get('drm_type'):
        raise ValueError('该视频受保护，无法下载。')
    formats = []
    for codec in ('h264', 'h265', 'av1'):
        for s in media.get('stream', {}).get(codec, []):
            if s.get('masterUrl'):
                formats.append(direct_format('xhs-', s['masterUrl'], s.get('width'), s.get('height'),
                               codec, (s.get('videoBitrate') or 0) / 1000, s.get('qualityType', '')))
    return {'id': expected[1], 'title': note.get('title') or note.get('desc', '')[:80],
            'uploader': note.get('user', {}).get('nickName'), 'duration': media.get('video', {}).get('duration'),
            'formats': formats, 'subtitles': {}, 'http_headers': {'Referer': 'https://www.xiaohongshu.com/'}}


async def dy(url):
    from playwright.async_api import async_playwright
    final, _ = await asyncio.to_thread(read_page, url)
    item = re.search(r'(?:video/|modal_id=)(\d{15,})', final)
    if not item:
        raise ValueError('无法识别抖音作品，请重新复制视频分享链接。')
    found = []
    async with async_playwright() as p:
        browser = None
        for channel in ('msedge', 'chrome', None):
            check()
            try:
                browser = await p.chromium.launch(headless=True, **({'channel': channel} if channel else {}))
                break
            except Exception:
                continue
        if browser is None:
            raise ValueError('解析抖音需要 Microsoft Edge 或 Google Chrome。请安装其中一个后重试。')
        try:
            context = await browser.new_context(locale='zh-CN')
            tab = await context.new_page()
            async def capture(response):
                if 'aweme/v1/web/aweme/detail' not in response.url:
                    return
                try:
                    detail = (await response.json()).get('aweme_detail') or {}
                    if str(detail.get('aweme_id')) == item[1]:
                        found.append(detail)
                except Exception:
                    pass
            tab.on('response', capture)
            await tab.goto(f'https://www.douyin.com/video/{item[1]}', wait_until='domcontentloaded', timeout=30000)
            for _ in range(80):
                check()
                if found:
                    break
                await tab.wait_for_timeout(250)
            if not found:
                raise ValueError('未能取得该作品的公开信息。平台可能要求登录/验证，请稍后重试。')
            d = found[0]
            video = d.get('video') or {}
            if not video:
                raise ValueError('这条内容不是可下载的视频。')
            formats = []
            for rate in video.get('bit_rate') or []:
                addr = rate.get('play_addr') or {}
                if not addr.get('url_list'):
                    continue
                codec = 'h265' if rate.get('is_h265') else 'h264'
                formats.append(direct_format('dy-', addr['url_list'][0], addr.get('width') or video.get('width'),
                    addr.get('height') or video.get('height'), codec, (rate.get('bit_rate') or 0) / 1000,
                    rate.get('gear_name', '')))
            addr = video.get('play_addr_h264') or video.get('play_addr') or {}
            if addr.get('url_list'):
                formats.append(direct_format('dy-', addr['url_list'][0], addr.get('width') or video.get('width'),
                    addr.get('height') or video.get('height'), 'h264', 0, '默认'))
            return {'id': item[1], 'title': d.get('desc') or '抖音视频',
                    'uploader': (d.get('author') or {}).get('nickname'), 'duration': (video.get('duration') or 0) / 1000,
                    'formats': formats, 'subtitles': {}, 'http_headers': {'Referer': 'https://www.douyin.com/'}}
        finally:
            await browser.close()


def inspect(url):
    from yt_dlp import YoutubeDL
    host = urllib.parse.urlsplit(url).hostname or ''
    if host_is(host, 'bilibili.com') or host_is(host, 'b23.tv'):
        with YoutubeDL({**ydl_options(), 'writesubtitles': True, 'writeautomaticsub': True}) as engine:
            info = engine.extract_info(url, download=False)
        platform = 'bilibili'
    elif host_is(host, 'douyin.com') or host_is(host, 'iesdouyin.com'):
        info, platform = asyncio.run(dy(url)), 'douyin'
    else:
        info, platform = xhs(url), 'xiaohongshu'
    check()
    if info.get('_type') in ('playlist', 'multi_video'):
        raise ValueError('请提供单个视频的链接。B站分P请打开对应分P再分享。')
    info['platform'] = platform
    return info


def codec_name(value):
    value = (value or '').lower()
    if value.startswith(('avc', 'h264')):
        return 'H.264'
    if value.startswith(('hev', 'hvc', 'h265')):
        return 'H.265'
    if value.startswith(('av01', 'av1')):
        return 'AV1'
    return value.upper() or '视频'


def choices(info):
    # Prefer H.264 at each actual resolution; no invented quality tiers.
    formats = [f for f in info.get('formats', []) if f.get('vcodec') not in (None, 'none') and f.get('height') and not f.get('has_drm')]
    groups = {}
    for f in formats:
        key = (f.get('width'), f.get('height'), codec_name(f.get('vcodec')))
        old = groups.get(key)
        if old is None or (f.get('tbr') or 0) > (old.get('tbr') or 0):
            groups[key] = f
    ordered = sorted(groups.values(), key=lambda f: (-(f.get('height') or 0), codec_name(f.get('vcodec')) != 'H.264', -(f.get('tbr') or 0)))
    quality = [{'id': f['format_id'], 'width': f.get('width'), 'height': f.get('height'),
                'codec': codec_name(f.get('vcodec')), 'size': f.get('filesize') or f.get('filesize_approx'),
                'label': f"{f.get('width') or '?'} × {f['height']} · {codec_name(f.get('vcodec'))}"} for f in ordered]
    subtitles = []
    for source, store in [('manual', info.get('subtitles') or {}), ('auto', info.get('automatic_captions') or {})]:
        for lang, tracks in store.items():
            if lang == 'danmaku':
                continue
            if not any(t.get('ext') in ('srt', 'vtt') and (t.get('url') or t.get('data')) for t in tracks):
                continue
            auto = source == 'auto' or lang.startswith('ai-')
            subtitles.append({'id': f'{source}:{lang}', 'label': f'{lang} · {"自动字幕" if auto else "平台字幕"}'})
    return quality, subtitles


def public_info(info):
    quality, subtitles = choices(info)
    if not quality:
        raise ValueError('当前没有可下载的公开视频流，平台可能限制了访问。')
    recommended = next((q['id'] for q in quality if q['codec'] == 'H.264'), quality[0]['id'])
    return {'platform': info['platform'], 'id': info['id'], 'title': info.get('title') or info['id'],
            'author': info.get('uploader') or '', 'duration': info.get('duration'),
            'qualities': quality, 'recommended': recommended, 'subtitles': subtitles}


def safe_name(title):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title).strip(' .')[:72].rstrip(' .')
    if not text or text.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}:
        text = '视频_' + text
    return text


def reserve_target(directory, base):
    # Exclusive reservation prevents concurrent tools overwriting one another.
    for index in range(10000):
        path = directory / f'{base}{f" ({index + 1})" if index else ""}.mp4'
        try:
            with path.open('xb'):
                pass
            return path
        except FileExistsError:
            continue
    raise ValueError('同名文件过多，请更换保存目录。')


def save_subtitle(info, selection, work):
    source, lang = selection.split(':', 1)
    tracks = (info.get('subtitles') if source == 'manual' else info.get('automatic_captions')) or {}
    available = [t for t in tracks.get(lang, []) if t.get('ext') in ('srt', 'vtt')]
    if not available:
        raise ValueError('所选字幕当前不可用，请重新解析后选择。')
    track = next((t for t in available if t.get('ext') == 'srt'), available[0])
    check()
    if track.get('data') is not None:
        body = str(track['data']).encode('utf-8')
    else:
        req = urllib.request.Request(track['url'], headers=info.get('http_headers') or {})
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read(8_000_000)
    check()
    text = body.decode('utf-8-sig')
    if '-->' not in text:
        raise ValueError('平台返回的字幕内容无效。')
    path = work / ('subtitle.' + track['ext'])
    path.write_text(text, encoding='utf-8')
    return path


def validate_media(path, expected=None, expect_audio=False):
    check()
    # ffmpeg is bundled; no separate ffprobe installation is needed.
    flags = {'creationflags': 0x08000000} if os.name == 'nt' else {}
    command = [ffmpeg(), '-hide_banner', '-v', 'info', '-xerror', '-i', str(path),
               '-map', '0:v:0', '-map', '0:a:0?' if not expect_audio else '0:a:0',
               '-t', '1', '-f', 'null', '-']
    child = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **flags)
    try:
        start = time.monotonic()
        while True:
            check()
            if time.monotonic() - start > 30:
                raise ValueError('媒体校验超时，请重试。')
            try:
                _, output = child.communicate(timeout=.2)
                break
            except subprocess.TimeoutExpired:
                continue
        if child.returncode:
            raise ValueError('媒体文件无法解码，下载未完成，请重试。')
        report = output.decode('utf-8', 'replace')
        # Input stream dimensions precede mapping/output logs. Verify the actual
        # file rather than trusting the platform's quality label.
        video_line = next((line for line in report.splitlines() if 'Stream #' in line and 'Video:' in line), '')
        dimensions = re.search(r'(?<!\w)(\d{2,5})x(\d{2,5})(?!\d)', video_line)
        if expected and dimensions:
            actual = (int(dimensions[1]), int(dimensions[2]))
            wanted = (expected.get('width'), expected.get('height'))
            if all(wanted) and actual != wanted:
                raise ValueError('下载文件的分辨率与所选清晰度不一致，未保存。请重新解析。')
        elif expected and not dimensions:
            raise ValueError('无法确认下载文件的实际分辨率，未保存，请重试。')
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()
        if child.stderr:
            child.stderr.close()


def download(info, request):
    from yt_dlp import YoutubeDL
    quality, subtitles = choices(info)
    selected = request.get('quality')
    if not any(q['id'] == selected for q in quality):
        raise ValueError('所选清晰度已不可用，请重新解析选择；不会自动降低清晰度。')
    sub = request.get('subtitle')
    if sub and not any(s['id'] == sub for s in subtitles):
        raise ValueError('所选字幕已不可用，请重新解析选择。')
    directory = Path(request.get('directory') or '').expanduser()
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError('请选择一个存在的保存文件夹。')
    check()
    target = reserve_target(directory, safe_name(info.get('title') or info['id']))
    committed = False
    try:
        with tempfile.TemporaryDirectory(prefix='.shipian-', dir=directory) as tmp:
            work = Path(tmp)
            track = save_subtitle(info, sub, work) if sub else None
            fmt = next(f for f in info['formats'] if f['format_id'] == selected)
            selector = selected
            if fmt.get('acodec') == 'none':
                audio = [f for f in info['formats'] if f.get('vcodec') == 'none' and f.get('acodec') not in (None, 'none')]
                if audio:
                    best = max(audio, key=lambda f: (f.get('ext') in ('m4a', 'mp4'), f.get('abr') or f.get('tbr') or 0))
                    selector += '+' + best['format_id']
                elif info.get('platform') == 'bilibili':
                    raise ValueError('未取得该视频的配套音轨，无法保存完整音视频，请重新解析。')
            opts = {**ydl_options(), 'format': selector, 'merge_output_format': 'mp4',
                    'outtmpl': str(work / 'video.%(ext)s'),
                    'postprocessors': [{'key': 'FFmpegVideoRemuxer', 'preferedformat': 'mp4'}]}
            with YoutubeDL(opts) as engine:
                engine.process_ie_result(info, download=True)
            check()
            file = work / 'video.mp4'
            if not file.is_file() or file.stat().st_size == 0:
                raise ValueError('没有生成完整的视频文件，请重试。')
            emit('progress', stage='校验媒体', percent=None)
            validate_media(file, fmt, expect_audio=fmt.get('acodec') not in ('none', None) or '+' in selector)
            check()
            subtitle_path = None
            # Reserve the matching subtitle before committing video.
            if track:
                subtitle_path = target.with_suffix(track.suffix)
                try:
                    with subtitle_path.open('xb') as dest:
                        dest.write(track.read_bytes())
                except FileExistsError:
                    raise ValueError('同名字幕已存在，请更换保存目录或移动同名字幕后重试。')
            try:
                file.replace(target)
                committed = True
            except Exception:
                if subtitle_path:
                    subtitle_path.unlink(missing_ok=True)
                raise
            return {'file': str(target), 'subtitleFile': str(subtitle_path) if subtitle_path else None,
                    'size': target.stat().st_size, 'title': info.get('title'), 'quality': next(q['label'] for q in quality if q['id'] == selected)}
    finally:
        if not committed:
            target.unlink(missing_ok=True)


def cancellation_reader():
    for line in sys.stdin:
        try:
            if json.loads(line).get('cancel'):
                CANCEL.set()
                return
        except ValueError:
            pass
    CANCEL.set()  # Parent exited; stop work, including temporary browser contexts.


def error_message(error):
    message = re.sub(r'https?://[^\s]+', '[地址已隐藏]', str(error))
    if 'Requested format is not available' in message:
        return '所选清晰度已不可用，请重新解析选择。'
    if '403' in message or '412' in message or 'Fresh cookies' in message:
        return '平台暂时拒绝访问，可能需要登录/验证或解析适配更新，请稍后重试。'
    if 'timed out' in message or 'Timeout' in type(error).__name__:
        return '网络或页面响应超时，请检查网络后重试。'
    if 'Permission denied' in message:
        return '没有权限写入该文件夹，请选择其他保存位置。'
    return message[:300] or '操作失败，请重试。'


def main():
    # Windows pipes may otherwise use the system code page for Chinese JSON.
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        request = json.loads(sys.stdin.readline())
        threading.Thread(target=cancellation_reader, daemon=True).start()
        if request.get('op') not in ('inspect', 'download'):
            raise ValueError('未知操作。')
        url = share_url(request.get('url') or '')
        emit('progress', stage='读取视频信息' if request['op'] == 'inspect' else '刷新下载地址', percent=None)
        info = inspect(url)
        result = public_info(info) if request['op'] == 'inspect' else download(info, request)
        emit('result', operation=request['op'], data=result)
    except Exception as error:
        if CANCEL.is_set() or isinstance(error, Cancelled):
            emit('cancelled')
        else:
            emit('error', message=error_message(error))


def self_test():
    """Offline packaged-runtime check, including the actual bundled FFmpeg."""
    sys.stdout.reconfigure(encoding='utf-8')
    flags = {'creationflags': 0x08000000} if os.name == 'nt' else {}
    with tempfile.TemporaryDirectory(prefix='shipian-self-test-') as tmp:
        target = Path(tmp) / 'media.mp4'
        subprocess.run([ffmpeg(), '-v', 'error', '-f', 'lavfi', '-i',
                        'color=c=black:s=128x72:r=10', '-f', 'lavfi', '-i',
                        'anullsrc=r=44100:cl=mono', '-t', '0.3', '-c:v',
                        'libx264', '-c:a', 'aac', '-y', str(target)],
                       check=True, timeout=30, **flags)
        validate_media(target, {'width': 128, 'height': 72}, expect_audio=True)
    emit('self-test', ok=True, frozen=bool(getattr(sys, 'frozen', False)))


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        self_test()
    else:
        main()
