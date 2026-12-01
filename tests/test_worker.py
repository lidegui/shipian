"""Offline regression tests; never access platform endpoints or browser profiles."""
import importlib.util
import sys
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('downloader_worker', Path(__file__).parents[1] / 'engine' / 'worker.py')
w = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(w)


def sample():
    return {'id': 'test-id', 'platform': 'bilibili', 'title': '测试素材', 'formats': [
        {'format_id': 'v720', 'width': 1280, 'height': 720, 'vcodec': 'avc1', 'acodec': 'none', 'tbr': 1000},
        {'format_id': 'v1080', 'width': 1920, 'height': 1080, 'vcodec': 'av01', 'acodec': 'none', 'tbr': 2000},
        {'format_id': 'a', 'vcodec': 'none', 'acodec': 'mp4a', 'ext': 'm4a', 'abr': 128},
    ], 'subtitles': {}}


class WorkerTests(unittest.TestCase):
    def setUp(self):
        w.CANCEL.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(w.CANCEL.clear)

    def test_share_text_extracts_supported_link_and_trims_punctuation(self):
        self.assertEqual(w.share_url('复制 https://v.douyin.com/abc/。'), 'https://v.douyin.com/abc/')
        self.assertEqual(w.share_url('https://example.org/no https://b23.tv/ok'), 'https://b23.tv/ok')

    def test_desktop_rednote_full_share_text_preserves_query_and_trims_quotes(self):
        url = ('https://www.rednote.com/discovery/item/6ab7cb0d0000000014002283'
               '?source=webshare&xhsshare=pc_web&xsec_token=example_token=&xsec_source=pc_share')
        text = '“ 89 【标题 - 央视体育 | 小红书】 😆 NH93faZByciT2Oz 😆 ' + url + '”'
        self.assertEqual(w.share_url(text), url)
        self.assertTrue(w.valid_share(url))

    def test_share_link_wrappers_and_punctuation(self):
        url = 'https://www.rednote.com/discovery/item/abc?xsec_token=test='
        for wrapper in ['"{}"', "'{}'", '“{}”', '「{}」', '【{}】', '({})', '[链接]({})', '{}。复制查看', '{}，复制查看']:
            with self.subTest(wrapper=wrapper):
                self.assertEqual(w.share_url(wrapper.format(url)), url)

    def test_share_link_hidden_characters_and_case(self):
        self.assertEqual(w.share_url('复制 HTTPS://WWW.REDNOTE.COM/discovery/item/abc\u200b'),
                         'HTTPS://WWW.REDNOTE.COM/discovery/item/abc')

    def test_rednote_domain_boundary_and_bad_url(self):
        for url in ['https://rednote.com.evil.test/a', 'https://evilrednote.com/a',
                    'https://rednote.com@evil.test/a', 'https://[bad']:
            with self.subTest(url=url):
                self.assertFalse(w.valid_share(url))
        self.assertEqual(w.share_url('https://[bad https://b23.tv/ok'), 'https://b23.tv/ok')

    def test_share_domains_cannot_be_spoofed(self):
        for url in ['https://bilibili.com.evil.test/a', 'https://evilbilibili.com/a',
                    'https://douyin.com@evil.test/a', 'file:///tmp/a', 'https://u:p@b23.tv/a']:
            with self.subTest(url=url):
                self.assertFalse(w.valid_share(url))
        for url in ['https://www.bilibili.com/video/x', 'https://v.douyin.com/x', 'https://xhslink.cn/o/x']:
            self.assertTrue(w.valid_share(url))
        with self.assertRaisesRegex(ValueError, '分享链接'):
            w.share_url('not a platform https://example.org')

    def test_share_redirect_rejects_unknown_domain(self):
        with self.assertRaisesRegex(ValueError, '未知网站'):
            w.Redirect().redirect_request(None, None, 302, '', {}, 'https://example.org/a')

    def test_choices_show_only_real_non_drm_video_resolutions(self):
        info = sample()
        info['formats'] += [
            {'format_id': 'drm', 'width': 3840, 'height': 2160, 'vcodec': 'avc1', 'has_drm': True},
            {'format_id': 'unknown', 'vcodec': 'avc1'},
        ]
        choices, _ = w.choices(info)
        self.assertEqual([q['id'] for q in choices], ['v1080', 'v720'])
        self.assertEqual(choices[0]['codec'], 'AV1')
        self.assertEqual(choices[1]['label'], '1280 × 720 · H.264')

    def test_highest_bitrate_deduplicated_but_codecs_remain_distinct(self):
        info = sample()
        info['formats'] += [
            {'format_id': 'better720', 'width': 1280, 'height': 720, 'vcodec': 'h264', 'tbr': 1200},
            {'format_id': 'hevc720', 'width': 1280, 'height': 720, 'vcodec': 'hvc1', 'tbr': 900},
        ]
        choices, _ = w.choices(info)
        self.assertEqual([q['id'] for q in choices], ['v1080', 'better720', 'hevc720'])
        self.assertEqual(w.public_info(info)['recommended'], 'better720')

    def test_empty_formats_are_not_success(self):
        with self.assertRaisesRegex(ValueError, '没有可下载'):
            w.public_info({**sample(), 'formats': []})

    def test_subtitles_manual_auto_ai_labels_and_exclude_danmaku(self):
        info = sample()
        info.update(subtitles={
            'zh': [{'ext': 'srt', 'data': '1\n00:00:00,000 --> 00:00:01,000\n你好'}],
            'ai-zh': [{'ext': 'vtt', 'url': 'https://cdn.invalid/sub'}],
            'danmaku': [{'ext': 'srt', 'url': 'https://cdn.invalid/comments'}],
            'xml': [{'ext': 'xml', 'data': '<i/>'}],
            'missing': [{'ext': 'srt'}],
        }, automatic_captions={'en': [{'ext': 'vtt', 'data': 'WEBVTT\n'}]})
        _, subtitles = w.choices(info)
        self.assertEqual([s['id'] for s in subtitles], ['manual:zh', 'manual:ai-zh', 'auto:en'])
        self.assertIn('平台字幕', subtitles[0]['label'])
        self.assertIn('自动字幕', subtitles[1]['label'])
        self.assertIn('自动字幕', subtitles[2]['label'])

    def test_no_platform_subtitles_is_empty_list(self):
        self.assertEqual(w.public_info(sample())['subtitles'], [])

    def test_inline_srt_preferred_and_written_utf8(self):
        info = sample()
        info['subtitles'] = {'zh': [
            {'ext': 'vtt', 'data': 'WEBVTT\n00:00:00.000 --> 00:00:01.000\nhello'},
            {'ext': 'srt', 'data': '1\n00:00:00,000 --> 00:00:01,000\n你好'},
        ]}
        result = w.save_subtitle(info, 'manual:zh', self.root)
        self.assertEqual(result.suffix, '.srt')
        self.assertIn('你好', result.read_text(encoding='utf-8'))

    def test_invalid_subtitle_data_and_unavailable_language_rejected(self):
        info = sample()
        info['subtitles'] = {'zh': [{'ext': 'srt', 'data': '<html>not subtitles</html>'}]}
        with self.assertRaisesRegex(ValueError, '字幕内容无效'):
            w.save_subtitle(info, 'manual:zh', self.root)
        with self.assertRaisesRegex(ValueError, '字幕当前不可用'):
            w.save_subtitle(info, 'manual:en', self.root)

    def test_windows_reserved_and_illegal_names(self):
        for name in ['CON', 'con.txt', 'PRN', 'AUX', 'nul', 'COM1', 'LPT9']:
            self.assertTrue(w.safe_name(name).startswith('视频_'), name)
        clean = w.safe_name(' a/b\\c:*?<>|"\x00 . ')
        self.assertFalse(any(c in clean for c in '/\\:*?<>|"\x00'))
        self.assertFalse(clean.endswith((' ', '.')))
        self.assertLessEqual(len(w.safe_name('字' * 200)), 72)
        self.assertTrue(w.safe_name(' . '))

    def test_exclusive_reservation_never_overwrites_existing_media(self):
        existing = self.root / '测试.mp4'
        existing.write_bytes(b'keep')
        second = w.reserve_target(self.root, '测试')
        third = w.reserve_target(self.root, '测试')
        self.assertEqual(second.name, '测试 (2).mp4')
        self.assertEqual(third.name, '测试 (3).mp4')
        self.assertEqual(existing.read_bytes(), b'keep')

    def request(self, **kwargs):
        return {'directory': str(self.root), 'quality': 'v720', **kwargs}

    def fake_engine(self, callback=None):
        owner = self
        class Engine:
            def __init__(self, opts):
                owner.options = opts
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def process_ie_result(self, info, download):
                Path(owner.options['outtmpl'].replace('%(ext)s', 'mp4')).write_bytes(b'fake mp4 for mocked verification')
                if callback: callback()
        return patch.dict(sys.modules, {'yt_dlp': types.SimpleNamespace(YoutubeDL=Engine)})

    def test_download_selects_exact_quality_and_aac_audio_without_fallback(self):
        with self.fake_engine(), patch.object(w, 'ydl_options', return_value={}), patch.object(w, 'emit'), patch.object(w, 'validate_media') as verify:
            result = w.download(sample(), self.request())
        self.assertEqual(self.options['format'], 'v720+a')
        self.assertNotIn('/', self.options['format'])
        self.assertEqual(result['quality'], '1280 × 720 · H.264')
        self.assertTrue(Path(result['file']).exists())
        self.assertIsNone(result['subtitleFile'])
        verify.assert_called_once()
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_unavailable_quality_does_not_start_download_or_create_files(self):
        with self.fake_engine(), self.assertRaisesRegex(ValueError, '不会自动降低清晰度'):
            w.download(sample(), self.request(quality='missing'))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unavailable_subtitle_does_not_start_download(self):
        with self.fake_engine(), self.assertRaisesRegex(ValueError, '所选字幕已不可用'):
            w.download(sample(), self.request(subtitle='manual:zh'))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_download_subtitle_saved_next_to_video(self):
        info = sample()
        info['automatic_captions'] = {'zh': [{'ext': 'vtt', 'data': 'WEBVTT\n00:00:00.000 --> 00:00:01.000\n你好'}]}
        with self.fake_engine(), patch.object(w, 'ydl_options', return_value={}), patch.object(w, 'emit'), patch.object(w, 'validate_media'):
            result = w.download(info, self.request(subtitle='auto:zh'))
        self.assertEqual(Path(result['subtitleFile']), Path(result['file']).with_suffix('.vtt'))
        self.assertIn('你好', Path(result['subtitleFile']).read_text(encoding='utf-8'))

    def test_existing_subtitle_is_preserved_and_failed_video_removed(self):
        existing = self.root / '测试素材.srt'
        existing.write_bytes(b'existing subtitle')
        info = sample()
        info['subtitles'] = {'zh': [{'ext': 'srt', 'data': '1\n00:00:00,000 --> 00:00:01,000\nnew'}]}
        with self.fake_engine(), patch.object(w, 'ydl_options', return_value={}), patch.object(w, 'emit'), patch.object(w, 'validate_media'), self.assertRaisesRegex(ValueError, '同名字幕已存在'):
            w.download(info, self.request(subtitle='manual:zh'))
        self.assertEqual(existing.read_bytes(), b'existing subtitle')
        self.assertEqual(list(self.root.iterdir()), [existing])

    def test_cancel_during_download_removes_reservation_and_work_directory(self):
        with self.fake_engine(w.CANCEL.set), patch.object(w, 'ydl_options', return_value={}), self.assertRaises(w.Cancelled):
            w.download(sample(), self.request())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_failed_media_validation_cleans_partial_files(self):
        with self.fake_engine(), patch.object(w, 'ydl_options', return_value={}), patch.object(w, 'emit'), patch.object(w, 'validate_media', side_effect=ValueError('bad media')), self.assertRaisesRegex(ValueError, 'bad media'):
            w.download(sample(), self.request())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_cancel_before_start_does_not_reserve_target(self):
        w.CANCEL.set()
        with self.fake_engine(), self.assertRaises(w.Cancelled):
            w.download(sample(), self.request())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_xhs_checks_matching_id_and_rejects_image_note(self):
        import json
        note_id = '6b0b8006000000002501db63'
        for note, message in [
            ({'noteId': 'other', 'type': 'video'}, '匹配的笔记'),
            ({'noteId': note_id, 'type': 'normal'}, '图文笔记'),
        ]:
            html = '<script>window.__INITIAL_STATE__=' + json.dumps({'noteData': {'data': {'noteData': note}}}) + '</script>'
            with self.subTest(note=note), patch.object(w, 'read_page', return_value=(f'https://www.xiaohongshu.com/discovery/item/{note_id}', html)), self.assertRaisesRegex(ValueError, message):
                w.xhs('https://xhslink.cn/o/sample')

    def test_xhs_formats_and_unsigned_public_output(self):
        import json
        note_id = '6b0b8006000000002501db63'
        note = {'noteId': note_id, 'type': 'video', 'title': '标题', 'video': {'media': {'stream': {'h264': [
            {'masterUrl': 'https://cdn.invalid/a?signature=private', 'width': 1280, 'height': 720, 'videoBitrate': 1000000},
        ]}}}}
        html = '<script>window.__INITIAL_STATE__=' + json.dumps({'noteData': {'data': {'noteData': note}}}) + '</script>'
        with patch.object(w, 'read_page', return_value=(f'https://www.xiaohongshu.com/discovery/item/{note_id}', html)):
            info = w.xhs('https://xhslink.cn/o/sample')
        info['platform'] = 'xiaohongshu'
        public = json.dumps(w.public_info(info))
        self.assertNotIn('signature', public)
        self.assertNotIn('cdn.invalid', public)
        self.assertEqual(w.public_info(info)['qualities'][0]['height'], 720)

    def test_bilibili_missing_audio_rejected_and_reservation_cleaned(self):
        info = sample()
        info['formats'] = [f for f in info['formats'] if f.get('vcodec') != 'none']
        with self.fake_engine(), self.assertRaisesRegex(ValueError, '配套音轨'):
            w.download(info, self.request())
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse(hasattr(self, 'options'), 'Downloader must not start without required audio')

    def make_local_video(self, audio=True):
        path = self.root / ('av.mp4' if audio else 'silent.mp4')
        command = [w.ffmpeg(), '-hide_banner', '-loglevel', 'error', '-y',
                   '-f', 'lavfi', '-i', 'color=c=black:s=160x90:r=10']
        if audio:
            command += ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=16000']
        command += ['-t', '0.3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p']
        if audio:
            command += ['-c:a', 'aac']
        command += [str(path)]
        subprocess.run(command, check=True, capture_output=True, timeout=15)
        return path

    def test_real_ffmpeg_accepts_matching_dimensions_and_audio(self):
        path = self.make_local_video(audio=True)
        w.validate_media(path, {'width': 160, 'height': 90}, expect_audio=True)

    def test_real_ffmpeg_rejects_wrong_selected_dimensions(self):
        path = self.make_local_video(audio=True)
        with self.assertRaisesRegex(ValueError, '分辨率与所选清晰度不一致'):
            w.validate_media(path, {'width': 320, 'height': 180}, expect_audio=True)

    def test_real_ffmpeg_rejects_missing_expected_audio(self):
        path = self.make_local_video(audio=False)
        with self.assertRaisesRegex(ValueError, '无法解码'):
            w.validate_media(path, {'width': 160, 'height': 90}, expect_audio=True)
        # A genuinely silent source remains valid when audio is not expected.
        w.validate_media(path, {'width': 160, 'height': 90}, expect_audio=False)

    def test_error_output_redacts_signed_urls_and_classifies_access_denied(self):
        result = w.error_message(ValueError('failed https://cdn.invalid/video?secret=abc retry'))
        self.assertNotIn('secret', result)
        self.assertNotIn('cdn.invalid', result)
        self.assertIn('可能需要登录/验证', w.error_message(ValueError('HTTP 403 Fresh cookies')))
        self.assertIn('响应超时', w.error_message(TimeoutError('timeout')))


if __name__ == '__main__':
    unittest.main()
