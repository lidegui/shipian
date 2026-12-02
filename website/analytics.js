(() => {
  'use strict';
  const config = window.SHIPIAN_SITE_CONFIG?.analytics;
  const policy = window.ShipianAnalyticsPolicy;
  const testing = new URLSearchParams(location.search).get('analytics_test') === '1';
  let ready = false, queue = [];
  function optedOut() {
    try { if (localStorage.getItem('umami.disabled')) return true; } catch {}
    return navigator.globalPrivacyControl === true || ['1', 'yes'].includes(String(navigator.doNotTrack));
  }
  const enabled = config?.enabled && config.domains.includes(location.hostname) && !optedOut();
  window.shipianBeforeSend = (type, payload) => {
    if (optedOut()) return false;
    const clean = policy.sanitize(type, payload, location.origin);
    if (clean) clean.tag = testing ? 'qa' : 'production';
    return clean;
  };
  window.shipianTrack = (name, data = {}) => {
    if (!enabled || optedOut()) return;
    const clean = policy.cleanData(name, { ...data, revision: config.revision });
    if (clean === null) return;
    if (ready && window.umami) {
      // Umami uses fetch keepalive. Tracking never prevents a user's navigation.
      window.umami.track(name, clean).catch(() => {});
    } else if (queue.length < 30) queue.push([name, clean]);
  };
  function updatePreference() {
    const button = document.querySelector('#analytics-preference');
    if (button) button.textContent = optedOut() ? '匿名统计已关闭 · 点击开启' : '关闭匿名统计';
  }
  document.querySelector('#analytics-preference')?.addEventListener('click', () => {
    try {
      if (localStorage.getItem('umami.disabled')) {
        localStorage.removeItem('umami.disabled');
        if (navigator.globalPrivacyControl || ['1', 'yes'].includes(String(navigator.doNotTrack))) {
          document.querySelector('#analytics-preference').textContent = '已遵循浏览器的隐私偏好';
          return;
        }
        location.reload();
      } else {
        localStorage.setItem('umami.disabled', '1');
        queue = [];
        updatePreference();
      }
    } catch { document.querySelector('#analytics-preference').textContent = '请在浏览器中开启“不跟踪”或隐私保护'; }
  });
  updatePreference();
  if (!enabled) return;
  const script = document.createElement('script');
  script.src = config.scriptUrl;
  script.defer = true;
  script.dataset.websiteId = testing ? config.testWebsiteId : config.websiteId;
  script.dataset.hostUrl = location.origin + config.hostPath;
  script.dataset.domains = config.domains.join(',');
  script.dataset.excludeHash = 'true';
  script.dataset.doNotTrack = 'true';
  script.dataset.beforeSend = 'shipianBeforeSend';
  script.addEventListener('load', () => {
    ready = true;
    window.shipianTrack('landing_view', { version: window.SHIPIAN_SITE_CONFIG.version });
    for (const event of queue) window.shipianTrack(...event);
    queue = [];
  });
  script.addEventListener('error', () => { queue = []; });
  document.head.append(script);
  const track = window.shipianTrack;
  document.querySelectorAll('#download-windows, #download-mac').forEach(link => link.addEventListener('click', () => track('download_click', {
    platform: link.id.endsWith('windows') ? 'windows' : 'mac', version: window.SHIPIAN_SITE_CONFIG.version, placement: 'download-card',
  })));
  document.querySelectorAll('a[href="#download"]').forEach(link => link.addEventListener('click', () => track('download_entry_click', { placement: link.id === 'hero-download' ? 'hero' : 'navigation' })));
  document.querySelectorAll('[data-release-link]').forEach(link => link.addEventListener('click', () => track('release_open', { placement: link.closest('.hero') ? 'hero' : 'download' })));
  document.querySelectorAll('[data-source-link]').forEach(link => link.addEventListener('click', () => track('source_open')));
  const sections = [['#features-title', 'features'], ['#how-it-works h2', 'how'], ['#download-title', 'download'], ['#faq-title', 'faq'], ['.feedback-section h2', 'contact']];
  const sectionNames = new Map(sections.map(([selector, name]) => [document.querySelector(selector), name]));
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const section = sectionNames.get(entry.target);
    track('section_view', { section });
    if (section === 'download') track('download_section_view');
    observer.unobserve(entry.target);
  }), { threshold: .5 });
  for (const element of sectionNames.keys()) if (element) observer.observe(element);
  const depths = new Set();
  let scrollScheduled = false;
  document.addEventListener('scroll', () => {
    if (scrollScheduled) return;
    scrollScheduled = true;
    requestAnimationFrame(() => {
      scrollScheduled = false;
      const depth = (scrollY + innerHeight) / document.documentElement.scrollHeight * 100;
      for (const threshold of [25, 50, 75, 90]) if (depth >= threshold && !depths.has(threshold)) {
        depths.add(threshold); track('scroll_depth', { depth: threshold });
      }
    });
  }, { passive: true });
  let visibleSeconds = 0, previous = performance.now();
  const milestones = new Set();
  document.addEventListener('visibilitychange', () => { previous = performance.now(); });
  const engagementTimer = setInterval(() => {
    const now = performance.now();
    if (!document.hidden) visibleSeconds += Math.min((now - previous) / 1000, 5);
    previous = now;
    for (const seconds of [30, 60, 120]) if (visibleSeconds >= seconds && !milestones.has(seconds)) {
      milestones.add(seconds); track('engagement', { seconds });
    }
  }, 5000);
  window.addEventListener('pagehide', () => clearInterval(engagementTimer), { once: true });
})();
