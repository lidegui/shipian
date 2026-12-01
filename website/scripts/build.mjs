import { cp, mkdir, rm, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import vm from 'node:vm';
const root = fileURLToPath(new URL('../', import.meta.url));
const context = { window: {} };
vm.runInNewContext(await readFile(path.join(root, 'config.js'), 'utf8'), context);
const c = context.window.SHIPIAN_SITE_CONFIG;
for (const value of [c.releaseUrl, c.sourceUrl, c.feedbackUrl, c.windows.url, c.windows.checksum, c.mac.url, c.mac.checksum]) {
  const url = new URL(value);
  if (url.protocol !== 'https:' || url.username || url.password) throw new Error('下载与反馈地址必须为无凭据的 HTTPS 地址');
}
const dist = path.join(root, 'dist');
await rm(dist, { recursive: true, force: true });
await mkdir(dist, { recursive: true });
for (const name of ['index.html', 'style.css', 'site.js', 'config.js', 'assets']) await cp(path.join(root, name), path.join(dist, name), { recursive: true });
console.log(`静态官网已生成：${dist}`);
