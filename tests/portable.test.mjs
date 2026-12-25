import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {Script} from 'node:vm';
import {buildPortable} from '../tools/build-portable.mjs';
test('portable editor is deterministic and contains a single fixed hash-allowed script',async()=>{
 const html=await buildPortable();assert.equal(await buildPortable(),html);
 const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/gu)];
 assert.equal(scripts.length,1);const code=scripts[0][1],sha=createHash('sha256').update(code,'utf8').digest('base64');
 assert.ok(html.includes("script-src 'sha256-"+sha+"'"));assert.ok(html.includes("connect-src 'none'"));assert.ok(html.includes("form-action 'none'"));
 assert.ok(!html.includes("'unsafe-eval'"));assert.ok(!html.includes("script-src 'unsafe-inline'"));assert.doesNotThrow(()=>new Script(code));
});
test('portable editor embeds only its own SVG/CSS/module runtime and no relative links',async()=>{
 const html=await buildPortable();
 assert.ok(html.includes('<symbol id="ff-icon-brand"'));assert.ok(html.includes('href="#ff-icon-brand"'));
 assert.ok(html.includes('data:image/svg+xml;base64,'));
 assert.ok(!/(?:src|href)=["']\.\//u.test(html));assert.ok(!/<script[^>]+src=|<link rel="stylesheet"/iu.test(html));
 assert.ok(!/<form[\s>]/iu.test(html.slice(0,html.indexOf("<script>"))));
});
