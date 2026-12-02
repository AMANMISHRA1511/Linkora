/* Optional, manually shared high-entropy room keys. No custom cipher or key exchange. */
'use strict';
(function(root){
 const prefix='lk1:', filePrefix='linkora-encrypted-';
 const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true});
 function cryptoApi(){if(!root.crypto?.subtle)throw Error('Encryption needs a trusted HTTPS or localhost connection.');return root.crypto;}
 const b64=a=>{let s='';for(let i=0;i<a.length;i+=8192)s+=String.fromCharCode(...a.subarray(i,i+8192));return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');};
 const unb64=s=>{if(!/^[A-Za-z0-9_-]+$/.test(s))throw Error('Invalid encoded data');return Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));};
 async function generate(){return b64(cryptoApi().getRandomValues(new Uint8Array(32)));}
 async function importKey(text){const raw=unb64(text.trim());if(raw.length!==32)throw Error('Use the entire 43-character shared key.');return cryptoApi().subtle.importKey('raw',raw,{name:'AES-GCM'},false,['encrypt','decrypt']);}
 async function digest(bytes){return Array.from(new Uint8Array(await cryptoApi().subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');}
 async function seal(key,room,purpose,data){const iv=cryptoApi().getRandomValues(new Uint8Array(12));const out=new Uint8Array(await cryptoApi().subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode('linkora:v1:'+room+':'+purpose)},key,data));const all=new Uint8Array(iv.length+out.length);all.set(iv);all.set(out,iv.length);return all;}
 async function open(key,room,purpose,data){if(data.length<28)throw Error('Encrypted data incomplete');return new Uint8Array(await cryptoApi().subtle.decrypt({name:'AES-GCM',iv:data.slice(0,12),additionalData:enc.encode('linkora:v1:'+room+':'+purpose)},key,data.slice(12)));}
 async function sealText(key,room,text){return prefix+b64(await seal(key,room,'message',enc.encode(text)));}
 async function openText(key,room,text){if(!text.startsWith(prefix))throw Error('Not an encrypted message');return dec.decode(await open(key,room,'message',unb64(text.slice(prefix.length))));}
 async function sealFile(key,room,file){const meta=enc.encode(JSON.stringify({name:file.name,type:file.type||'application/octet-stream'}));if(meta.length>4096)throw Error('File metadata too large');const data=new Uint8Array(4+meta.length+file.size);new DataView(data.buffer).setUint32(0,meta.length);data.set(meta,4);data.set(new Uint8Array(await file.arrayBuffer()),4+meta.length);return new File([await seal(key,room,'file',data)],filePrefix+cryptoApi().randomUUID()+'.bin',{type:'application/octet-stream'});}
 async function openFile(key,room,data){const clear=await open(key,room,'file',new Uint8Array(data));if(clear.length<4)throw Error('Invalid file metadata');const n=new DataView(clear.buffer).getUint32(0);if(n>4096||4+n>clear.length)throw Error('Invalid file metadata');const m=JSON.parse(dec.decode(clear.slice(4,4+n)));if(typeof m.name!=='string'||typeof m.type!=='string')throw Error('Invalid file metadata');return new File([clear.slice(4+n)],m.name.replace(/[\\/]/g,'_').slice(0,180)||'file',{type:m.type});}
 root.LinkoraCrypto={generate,importKey,digest,sealText,openText,sealFile,openFile,prefix,filePrefix};
})(globalThis);
