/* 发布新版本时修改此文件；无需修改页面。所有地址都是公开地址，不放令牌。 */
window.SHIPIAN_SITE_CONFIG = {
  version: '0.1.1',
  analytics: {
    enabled: true,
    revision: '20261202-growth-v1',
    websiteId: '535c40a2-678f-4f42-9542-212d8587a29a',
    testWebsiteId: '80dbc60f-c117-4003-af69-4fc01d7780b7',
    scriptUrl: '/telemetry/script.js',
    hostPath: '/telemetry',
    domains: ['1.15.67.220'],
  },
  releaseUrl: 'https://github.com/lidegui/shipian/releases/tag/v0.1.1',
  sourceUrl: 'https://github.com/lidegui/shipian',
  feedbackUrl: 'https://github.com/lidegui/shipian/issues/new',
  windows: {
    url: 'https://github.com/lidegui/shipian/releases/download/v0.1.1/Shipian_0.1.1_x64-setup.exe',
    checksum: 'https://github.com/lidegui/shipian/releases/download/v0.1.1/Shipian_0.1.1_x64-setup.exe.sha256',
    size: '69 MB', arch: 'x64',
  },
  mac: {
    url: 'https://github.com/lidegui/shipian/releases/download/v0.1.1/Shipian-0.1.1-macOS-arm64.zip',
    checksum: 'https://github.com/lidegui/shipian/releases/download/v0.1.1/Shipian-0.1.1-macOS-arm64.zip.sha256',
    size: '116 MB', arch: 'Apple Silicon',
  },
};
