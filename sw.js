const V='gents-v8',F=['./','index.html','manifest.json','icon-192.png','icon-512.png','data/woorden.json','data/gezegden.json','data/extra.json','data/audio.json','data/items.json','data/ui-gents.json','lib/leaflet.js','lib/leaflet.css','img/wapen.png'];
self.addEventListener('install',e=>e.waitUntil(caches.open(V).then(c=>c.addAll(F).then(()=>c.add('data/gent-kaart.json').catch(()=>{})))));
self.addEventListener('message',e=>{if(e.data==='skip')self.skipWaiting()});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;e.respondWith(caches.match(e.request,{ignoreSearch:true}).then(r=>r||fetch(e.request).then(res=>{if(res.status===200&&new URL(e.request.url).origin===location.origin){const c=res.clone();caches.open(V).then(x=>x.put(e.request,c))}return res}).catch(()=>caches.match('index.html'))))});
