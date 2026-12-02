/* Deliberately small collection contract: no form content, URLs with tokens, or identities. */
(() => {
  'use strict';
  const schemas = Object.freeze({
    landing_view: ['version'],
    download_entry_click: ['placement'],
    download_section_view: [],
    download_click: ['platform', 'version', 'placement'],
    release_open: ['placement'],
    source_open: [],
    contact_open: ['placement'],
    wechat_qr_download: [],
    feedback_open: ['placement'],
    feedback_draft_open: ['kind'],
    feedback_copy: ['kind', 'result'],
    demo_engaged: ['action', 'step'],
    demo_cycle_complete: [],
    section_view: ['section'],
    scroll_depth: ['depth'],
    engagement: ['seconds'],
  });
  const campaigns = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content'];
  function cleanUrl(raw, origin, allowCampaigns) {
    try {
      const u = new URL(raw, origin);
      if (!['http:', 'https:'].includes(u.protocol)) return '';
      if (u.origin !== origin) return u.origin + '/';
      const clean = new URL(u.pathname, origin);
      if (allowCampaigns) for (const key of campaigns) {
        const value = u.searchParams.get(key);
        if (value && /^[a-zA-Z0-9_.-]{1,80}$/.test(value)) clean.searchParams.set(key, value);
      }
      return clean.href;
    } catch { return ''; }
  }
  function cleanData(name, data = {}) {
    if (!Object.hasOwn(schemas, name)) return null;
    if (!data || typeof data !== 'object') data = {};
    const clean = {};
    for (const key of ['revision', ...schemas[name]]) {
      const value = data[key];
      if (typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 10000) clean[key] = value;
      else if (typeof value === 'string' && /^[a-zA-Z0-9_.-]{1,80}$/.test(value)) clean[key] = value;
    }
    return clean;
  }
  function sanitize(type, payload, origin) {
    if (type !== 'event' || !payload) return false;
    const clean = {
      website: payload.website,
      hostname: new URL(origin).hostname,
      screen: payload.screen,
      language: payload.language,
      title: '拾片官网',
      url: cleanUrl(payload.url || '/shipian/', origin, true),
      referrer: cleanUrl(payload.referrer || '', origin, false),
      tag: 'production',
    };
    if (!payload.referrer) clean.referrer = '';
    if (payload.name) {
      const data = cleanData(payload.name, payload.data);
      if (data === null) return false;
      clean.name = payload.name;
      clean.data = data;
    }
    return clean;
  }
  window.ShipianAnalyticsPolicy = Object.freeze({ cleanUrl, cleanData, sanitize });
})();
