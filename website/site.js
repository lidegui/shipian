(() => {
  'use strict';
  const config = window.SHIPIAN_SITE_CONFIG;
  if (!config) return;
  const all = (selector) => [...document.querySelectorAll(selector)];
  const one = (selector) => document.querySelector(selector);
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
  let timer, running = false, progress = 0;
  const replay = one('#demo-replay');
  function stop() {
    clearTimeout(timer);
    running = false;
    replay.setAttribute('aria-label', '重播演示');
    replay.querySelector('use').setAttribute('href', '#i-replay');
  }
  function setStep(step) {
    demo.dataset.step = String(step);
    demo.dataset.complete = 'false';
    all('[data-demo-step]').forEach(el => el.setAttribute('aria-pressed', String(Number(el.dataset.demoStep) === step)));
    one('#demo-progress-fill').style.width = '0%';
    one('#demo-percent').textContent = '0%';
    one('#demo-progress-text').textContent = '正在保存到本地';
  }
  function finish() {
    demo.dataset.complete = 'true';
    one('#demo-progress-fill').style.width = '100%';
    one('#demo-percent').textContent = '100%';
    one('#demo-progress-text').textContent = '已保存，可以在文件夹中查看';
    stop();
  }
  function showProgress() {
    progress += 4;
    one('#demo-progress-fill').style.width = `${progress}%`;
    one('#demo-percent').textContent = `${progress}%`;
    if (progress >= 100) finish();
    else timer = setTimeout(showProgress, 90);
  }
  function play() {
    stop();
    if (reducedMotion.matches) { setStep(2); finish(); return; }
    running = true;
    replay.setAttribute('aria-label', '暂停演示');
    replay.querySelector('use').setAttribute('href', '#i-pause');
    setStep(0);
    timer = setTimeout(() => {
      setStep(1);
      timer = setTimeout(() => { setStep(2); progress = 0; showProgress(); }, 1600);
    }, 1200);
  }
  function watch() {
    one('#product-demo').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'center' });
    play();
  }
  one('#watch-demo').addEventListener('click', watch);
  one('#watch-again').addEventListener('click', watch);
  replay.addEventListener('click', () => running ? stop() : play());
  all('[data-demo-step]').forEach(el => el.addEventListener('click', () => {
    stop(); setStep(Number(el.dataset.demoStep));
    if (el.dataset.demoStep === '2') finish();
  }));
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });

  let opener;
  function openDialog(dialog, button) { opener = button; dialog.showModal(); }
  all('[data-feedback]').forEach(el => el.addEventListener('click', () => openDialog(one('#feedback-dialog'), el)));
  one('#privacy-button').addEventListener('click', e => openDialog(one('#privacy-dialog'), e.currentTarget));
  all('[data-close-dialog]').forEach(el => el.addEventListener('click', () => el.closest('dialog').close()));
  all('dialog').forEach(dialog => {
    dialog.addEventListener('close', () => opener?.focus());
    dialog.addEventListener('click', e => {
      const rect = dialog.getBoundingClientRect();
      if (e.target === dialog && (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom)) dialog.close();
    });
  });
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
    window.open(url.href, '_blank', 'noopener,noreferrer');
    one('#feedback-status').textContent = '已请求打开 GitHub 草稿页，请在新页面确认提交。若浏览器阻止弹窗，可复制反馈内容后打开页脚的 GitHub。';
  });
  one('#copy-feedback').addEventListener('click', async () => {
    if (!validate()) return;
    const data = feedback();
    try {
      await navigator.clipboard.writeText(`${data.title}\n\n${data.body}`);
      one('#feedback-status').textContent = '反馈内容已复制。';
    } catch {
      manualFeedback(data, '浏览器未允许复制。已选中下方完整内容，请手动复制。');
    }
  });
})();
