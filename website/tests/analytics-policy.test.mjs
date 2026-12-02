import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
const context = {window:{},URL};
vm.runInNewContext(readFileSync(new URL('../analytics-policy.js',import.meta.url),'utf8'),context);
const p=context.window.ShipianAnalyticsPolicy;
const origin='http://1.15.67.220';
test('only marketing allowlist survives page URL; share tokens and fragments are removed',()=>{
 const url=p.cleanUrl('/shipian/?utm_source=wechat&utm_campaign=launch_01&xsec_token=secret&email=private%40test.com#private',origin,true);
 assert.equal(url,origin+'/shipian/?utm_source=wechat&utm_campaign=launch_01');
 assert.equal(p.cleanUrl('https://example.com/private?token=secret',origin,false),'https://example.com/');
 assert.equal(p.cleanUrl('javascript:alert(1)',origin,true),'');
 assert.equal(p.cleanUrl('/shipian/?utm_source=private%40test.com',origin,true),origin+'/shipian/');
});
test('feedback, arbitrary text, identities, and unknown events cannot enter analytics payload',()=>{
 const data=p.sanitize('event',{website:'id',url:'/shipian/',referrer:'https://example.com/private?auth=secret',name:'feedback_copy',data:{kind:'bug',result:'copied',description:'PRIVATE_MESSAGE',email:'PRIVATE_EMAIL'},id:'PERSON_ID'},origin);
 assert.equal(data.data.kind,'bug');
 assert.equal(data.referrer,'https://example.com/');
 assert.ok(!JSON.stringify(data).includes('PRIVATE_'));
 assert.ok(!JSON.stringify(data).includes('PERSON_ID'));
 assert.equal(p.sanitize('identify',{id:'PERSON_ID'},origin),false);
 assert.equal(p.cleanData('arbitrary_event',{body:'secret'}),null);
 assert.equal(Object.keys(p.cleanData('download_click',null)).length,0);
});
test('event metadata is bounded and non-finite numbers or injected text are discarded',()=>{
 assert.equal(Object.keys(p.cleanData('scroll_depth',{depth:Infinity,extra:'secret'})).length,0);
 assert.equal(Object.keys(p.cleanData('download_click',{platform:'<script>',version:'a'.repeat(81)})).length,0);
 assert.equal(p.cleanData('download_click',{platform:'windows',version:'0.1.1'}).platform,'windows');
});
