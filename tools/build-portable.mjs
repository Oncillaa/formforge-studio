/** Deterministic, dependency-free single-file build of the known FormForge runtime.
 * This is not a general JS bundler. Unknown imports, exports and runtime asset
 * references fail the build rather than being fetched or copied automatically. */
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const root=new URL('../',import.meta.url);
const read=name=>fs.readFile(new URL(name,root),'utf8').then(s=>s.replace(/\r\n?/g,'\n'));
const digest=text=>createHash('sha256').update(text,'utf8').digest('base64');
const modules=[
 ['src/core.mjs','core'],
 ['src/render.mjs','render'],
 ['src/i18n.mjs','i18n'],
 ['src/app.mjs','app'],
];
const imports={
 './core.mjs':'core',
 './render.mjs':'render',
 './i18n.mjs':'i18n',
};
const namePattern=/^[A-Za-z_$][\w$]*$/;
function exactly(source,needle,replacement){
 const index=source.indexOf(needle);
 if(index<0||source.indexOf(needle,index+needle.length)>=0)throw Error('Missing or duplicated runtime marker: '+needle);
 return source.slice(0,index)+replacement+source.slice(index+needle.length);
}
function combine(s,name,available){
 let source=s.replace(/(^|\n)import\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"]\s*;(?=\n|$)/g,(_,line,list,spec)=>{
  const dependency=imports[spec], names=list.split(',').map(x=>x.trim());
  if(!available.has(dependency)||!names.length||names.some(n=>!namePattern.test(n)||!available.get(dependency).has(n)))throw Error('Unknown portable import in '+name+': '+spec);
  return line+'const {'+names.join(',')+'}=_ff_'+dependency+';';
 });
 const members=new Set();
 source=source.replace(/^export\s+(const|let|var|function|class)\s+([A-Za-z_$][\w$]*)/gm,(_,kind,member)=>{
  if(members.has(member))throw Error('Duplicate portable export '+member);
  members.add(member);return kind+' '+member;
 });
 if(/(^|\n)\s*(?:import\s|export\s)/.test(source)||/\bimport\s*\(/u.test(source))throw Error('Unsupported module statement in '+name);
 if(name==='app'&&members.size)throw Error('App entry may not expose exports');
 available.set(name,members);
 return 'const _ff_'+name+'=(()=>{\n'+source+'\nreturn Object.freeze({'+[...members].join(',')+'});\n})();\n';
}
export async function buildPortable(){
 let html=await read('index.html');
 const css=await read('style.css'), originalSprite=await read('assets/icons.svg'), favicon=await read('assets/favicon.svg');
 const available=new Map();let script="'use strict';\n";
 for(const [file,name] of modules)script+=combine(await read(file),name,available);
 // The HTML parser treats literal </script sequences as delimiters even inside JS
 // strings. Escape the slash; JavaScript still constructs the original text at runtime.
 script=script.replaceAll('./assets/icons.svg#','#ff-icon-').replace(/<\/script/giu,match=>match.replace('/','\\/'));
 const iconRefs=html.match(/\.\/assets\/icons\.svg#[\w-]+/g)||[];
 if(!iconRefs.length)throw Error('SVG references not found');
 const ids=new Set();
 let sprite=originalSprite.replace(/<symbol id="([\w-]+)"/g,(_,id)=>{ids.add(id);return '<symbol id="ff-icon-'+id+'"';});
 for(const ref of iconRefs)if(!ids.has(ref.split('#')[1]))throw Error('Unknown SVG symbol: '+ref);
 sprite=exactly(sprite,'<svg xmlns="http://www.w3.org/2000/svg">','<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false" style="position:absolute;width:0;height:0;overflow:hidden">');
 if(/<\/style/iu.test(css))throw Error('Unexpected raw style delimiter');
 const csp="default-src 'none'; script-src 'sha256-"+digest(script)+"'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";
 const old=html.match(/<meta http-equiv="Content-Security-Policy" content="[^"]*">/);
 if(!old)throw Error('Missing CSP');
 html=exactly(html,old[0],'<meta http-equiv="Content-Security-Policy" content="'+csp+'">');
 html=exactly(html,'<link rel="icon" href="./assets/favicon.svg" type="image/svg+xml">','<link rel="icon" href="data:image/svg+xml;base64,'+Buffer.from(favicon).toString('base64')+'" type="image/svg+xml">');
 html=exactly(html,'<link rel="stylesheet" href="./style.css">','<style>\n'+css+'\n</style>');
 html=exactly(html,'<script defer type="module" src="./src/app.mjs"></script>','');
 html=html.replaceAll('./assets/icons.svg#','#ff-icon-');
 html=exactly(html,'<body>','<body>\n'+sprite.trim()+'\n');
 html=exactly(html,'</body>','<script>'+script+'</script>\n</body>');
 if(/(?:src|href)=["']\.\//u.test(html))throw Error('Unexpected relative runtime URL in portable build');
 return html;
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const out=process.argv[2]?path.resolve(process.argv[2]):fileURLToPath(new URL('../dist/FormForge.html',import.meta.url));
 const html=await buildPortable();await fs.mkdir(path.dirname(out),{recursive:true});await fs.writeFile(out,html,'utf8');
 console.log('Portable editor: '+path.basename(out)+' ('+Buffer.byteLength(html)+' bytes)');
}
