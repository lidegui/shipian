(() => {
  'use strict';
  const config = window.SHIPIAN_SITE_CONFIG;
  if (!config) return;
  const all = (selector) => [...document.querySelectorAll(selector)];
  const one = (selector) => document.querySelector(selector);
  const track = (name, data) => window.shipianTrack?.(name, data);
  const ua = navigator.userAgent;
  const mobile = /Android|iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1);
  const os = mobile ? 'mobile' : /Windows/i.test(ua) ? 'windows' : /Macintosh|Mac OS X/i.test(ua) ? 'mac' : 'other';
  all('[data-version]').forEach(el => el.textContent = config.version);
  all('[data-release-link]').forEach(el => el.href = config.releaseUrl);
  all('[data-source-link]').forEach(el => el.href = config.sourceUrl);
  for (const platform of ['windows', 'mac']) {
    one(`#download-${platform}`).href = config[platform].url;
    one(`#checksum-${platform}`).href = config[platform].checksum;
    all(`[data-size="${platform}"]`).forEach(el => el.textContent = config[platform].size);
  }
  if (os === 'windows' || os === 'mac') {
    const hero = one('#hero-download');
    hero.href = '#download';
    hero.querySelector('span').textContent = os === 'windows' ? '下载 Windows 版' : '下载 Mac 版';
    const card = one(`[data-os-card="${os}"]`);
    card.classList.add('is-recommended');
    const badge = card.querySelector('.recommended');
    badge.hidden = false;
    badge.textContent = os === 'mac' ? '当前系统 · 请确认 M 系列芯片' : '当前系统 · x64 版本';
  }
  one('#mobile-note').hidden = !mobile;
  one('#year').textContent = new Date().getFullYear();

  const demo = one('#demo');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const replay = one('#demo-replay');
  const cursor = one('.demo-cursor');
  // A single timeline owns playback. Manual step selection never restarts on scroll/focus.
  const scenes = [
    { at: 0, step: 0, phase: 'empty', text: '复制平台分享文字，直接粘贴进来。', target: '#demo-share' },
    { at: 700, step: 0, phase: 'pasted', text: '标题、口令不用删，整段粘贴就可以。', target: '#demo-share' },
    { at: 2700, step: 1, phase: 'parsing', text: '点击解析，自动识别文字中的视频链接。', target: '#demo-parse-label' },
    { at: 4400, step: 1, phase: 'parsed', text: '找到视频，标题、时长和可用画质一起显示。', target: '.demo-video' },
    { at: 6200, step: 2, phase: 'quality-open', text: '展开清晰度，看看视频提供了哪些档位。', target: '#demo-quality-select' },
    { at: 7500, step: 2, phase: 'quality-pick', text: '选择 1080p 高清，保留更多画面细节。', target: '#demo-quality-hd' },
    { at: 8800, step: 2, phase: 'quality-selected', text: '1080p 已选好，接下来保存到本地。', target: '#demo-quality-select' },
    { at: 10200, step: 3, phase: 'download-click', text: '点击下载，把选好的高清视频保存下来。', target: '#demo-download-label' },
    { at: 10900, step: 3, phase: 'downloading', text: '点击下载，视频直接保存到你的电脑。', target: '#demo-download-label' },
    { at: 14600, step: 3, phase: 'complete', text: '下载成功，在文件夹中找到刚保存的视频。', target: '.demo-folder' },
  ];
  const cycleLength = 18000;
  let demoCompleted = false;
  let frame = 0, elapsed = 0, lastTime = null, sceneIndex = -1, lastPercent = -1;
  let wantsPlayback = !reducedMotion.matches, inView = false, running = false;
  function moveCursor(target) {
    const anchor = one(target).getBoundingClientRect();
    const body = one('.app-body').getBoundingClientRect();
    cursor.style.left = `${anchor.left - body.left + anchor.width * .72}px`;
    cursor.style.top = `${anchor.top - body.top + anchor.height * .64}px`;
  }
  function renderScene(index) {
    sceneIndex = index;
    const scene = scenes[index];
    if (scene.phase === 'complete' && wantsPlayback && !demoCompleted) {
      demoCompleted = true; track('demo_cycle_complete');
    }
    demo.dataset.step = String(scene.step);
    demo.dataset.phase = scene.phase;
    demo.dataset.complete = String(scene.phase === 'complete');
    all('[data-demo-step]').forEach(el => el.setAttribute('aria-pressed', String(Number(el.dataset.demoStep) === scene.step)));
    one('#demo-narration').textContent = scene.text;
    one('#demo-parse-text').textContent = scene.phase === 'parsing' ? '正在解析' : scene.step > 0 ? '重新解析' : '解析视频';
    one('#demo-quality-value').textContent = index >= 6 ? '1920 × 1080 · H.264' : '1280 × 720 · H.264';
    one('#demo-progress-text').textContent = scene.phase === 'complete' ? '已保存到本地' : '正在下载城市漫游.mp4';
    moveCursor(scene.target);
  }
  function render(time) {
    let index = scenes.length - 1;
    while (index > 0 && time < scenes[index].at) index--;
    if (index !== sceneIndex) renderScene(index);
    const percent = time < 10900 ? 0 : time >= 14600 ? 100 : Math.min(99, Math.floor((time - 10900) / 3700 * 100));
    if (percent !== lastPercent) {
      lastPercent = percent;
      one('#demo-progress-fill').style.width = `${percent}%`;
      one('#demo-percent').textContent = `${percent}%`;
    }
  }
  function updateControl() {
    const label = reducedMotion.matches ? '查看下一步演示' : wantsPlayback ? '暂停自动演示' : '自动播放演示';
    replay.setAttribute('aria-label', label);
    replay.title = label;
    replay.querySelector('use').setAttribute('href', wantsPlayback ? '#i-pause' : '#i-play');
    one('#demo-auto-status').textContent = wantsPlayback ? '自动演示' : '手动查看';
  }
  function tick(now) {
    if (!running) return;
    if (lastTime !== null) elapsed = (elapsed + now - lastTime) % cycleLength;
    lastTime = now;
    render(elapsed);
    frame = requestAnimationFrame(tick);
  }
  function syncPlayback() {
    const shouldRun = wantsPlayback && inView && !document.hidden;
    if (shouldRun === running) return;
    running = shouldRun;
    cancelAnimationFrame(frame);
    lastTime = null;
    if (running) frame = requestAnimationFrame(tick);
  }
  function play() {
    wantsPlayback = true;
    elapsed = 0;
    lastTime = null;
    sceneIndex = -1;
    render(0);
    updateControl();
    syncPlayback();
  }
  function watch() {
    track('demo_engaged', { action: 'watch' });
    one('#product-demo').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'center' });
    // Respect reduced-motion preference: explicit play shows the key states without tweening.
    if (reducedMotion.matches) { selectStep(2); return; }
    play();
  }
  function selectStep(step) {
    wantsPlayback = false;
    const index = [1, 3, 5, 9][step];
    elapsed = scenes[index].at;
    sceneIndex = -1;
    render(elapsed);
    one('#demo-announcement').textContent = `已暂停自动演示。${scenes[index].text}`;
    updateControl();
    syncPlayback();
  }
  one('#watch-demo').addEventListener('click', watch);
  one('#watch-again').addEventListener('click', watch);
  replay.addEventListener('click', () => {
    track('demo_engaged', { action: wantsPlayback ? 'pause' : 'play' });
    if (wantsPlayback) { wantsPlayback = false; updateControl(); syncPlayback(); }
    else if (reducedMotion.matches) selectStep((Number(demo.dataset.step) + 1) % 4);
    else play();
  });
  all('[data-demo-step]').forEach(el => el.addEventListener('click', () => {
    track('demo_engaged', { action: 'select-step', step: Number(el.dataset.demoStep) });
    selectStep(Number(el.dataset.demoStep));
  }));
  document.addEventListener('visibilitychange', syncPlayback);
  new IntersectionObserver(entries => {
    inView = entries[0].isIntersecting;
    syncPlayback();
  }, { threshold: .15 }).observe(demo);
  reducedMotion.addEventListener('change', () => {
    if (reducedMotion.matches) selectStep(2);
  });
  window.addEventListener('resize', () => moveCursor(scenes[sceneIndex].target));
  if (reducedMotion.matches) selectStep(2);
  else { render(0); updateControl(); }

  let opener;
  function openDialog(dialog, button) { opener = button; dialog.showModal(); }
  all('[data-feedback]').forEach(el => el.addEventListener('click', () => {
    track('feedback_open', { placement: el.dataset.placement || 'faq' });
    openDialog(one('#feedback-dialog'), el);
  }));
  all('[data-contact]').forEach(el => el.addEventListener('click', () => {
    track('contact_open', { placement: el.dataset.placement });
    openDialog(one('#contact-dialog'), el);
  }));
  one('#save-wechat-qr').addEventListener('click', () => track('wechat_qr_download'));
  one('#privacy-button').addEventListener('click', e => openDialog(one('#privacy-dialog'), e.currentTarget));
  all('[data-close-dialog]').forEach(el => el.addEventListener('click', () => el.closest('dialog').close()));
  all('dialog').forEach(dialog => {
    dialog.addEventListener('close', () => opener?.focus());
    dialog.addEventListener('click', e => {
      const rect = dialog.getBoundingClientRect();
      if (e.target === dialog && (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom)) dialog.close();
    });
  });
  one('#manual-feedback-link').addEventListener('click', () => track('feedback_draft_open', { kind: one('#feedback-kind').value }));
  const form = one('#feedback-form');
  const description = one('#feedback-description');
  function feedback() {
    const kind = one('#feedback-kind').value === 'idea' ? '功能建议' : '问题反馈';
    const content = description.value.trim();
    return {
      title: `[${kind}] ${content.split('\n')[0].slice(0, 60)}`,
      body: `## ${kind}\n${content}\n\n## 环境\n拾片版本：${config.version}\n系统：${{ windows: 'Windows', mac: 'macOS', mobile: '移动设备', other: '其他' }[os]}\n\n（如为下载问题，请补充平台、公开作品链接和具体错误；请勿提供账号 Cookie 或密钥。）`,
    };
  }
  function validate() {
    description.setCustomValidity(description.value.trim().length < 5 ? '请至少写 5 个字，方便了解你的问题。' : '');
    return form.reportValidity();
  }
  description.addEventListener('input', () => description.setCustomValidity(''));
  function manualFeedback(data, message) {
    one('#manual-feedback').hidden = false;
    one('#manual-feedback-text').value = `${data.title}\n\n${data.body}`;
    const draftUrl = new URL(config.feedbackUrl);
    draftUrl.searchParams.set('title', data.title);
    one('#manual-feedback-link').href = draftUrl.href;
    one('#manual-feedback-text').focus();
    one('#manual-feedback-text').select();
    one('#feedback-status').textContent = message;
  }
  form.addEventListener('submit', e => {
    e.preventDefault();
    if (!validate()) return;
    const data = feedback();
    const url = new URL(config.feedbackUrl);
    url.searchParams.set('title', data.title);
    url.searchParams.set('body', data.body);
    if (url.href.length > 7000) {
      manualFeedback(data, '内容较长，无法可靠放进链接。请复制下方完整内容，打开反馈草稿后粘贴。');
      return;
    }
    track('feedback_draft_open', { kind: one('#feedback-kind').value });
    window.open(url.href, '_blank', 'noopener,noreferrer');
    one('#feedback-status').textContent = '已请求打开 GitHub 草稿页，请在新页面确认提交。若浏览器阻止弹窗，可复制反馈内容后打开页脚的 GitHub。';
  });
  one('#copy-feedback').addEventListener('click', async () => {
    if (!validate()) return;
    const data = feedback();
    try {
      await navigator.clipboard.writeText(`${data.title}\n\n${data.body}`);
      track('feedback_copy', { kind: one('#feedback-kind').value, result: 'copied' });
      one('#feedback-status').textContent = '反馈内容已复制。';
    } catch {
      track('feedback_copy', { kind: one('#feedback-kind').value, result: 'manual' });
      manualFeedback(data, '浏览器未允许复制。已选中下方完整内容，请手动复制。');
    }
  });
})();
