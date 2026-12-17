/* v1181 : BALAYAGE AUTOMATIQUE DE L'APPLI (chercher les bugs tout seul).
   Ouvre chaque écran, clique sur les boutons visibles, note chaque erreur JavaScript.
   Usage : serveur local sur site/ (python3 -m http.server 8765), puis
     node outils/tests-balayage/balayage.js [url=http://localhost:8765/] [--rapide]
   --rapide : seulement les écrans (pas de clics), dans plusieurs langues.
   Sortie : liste des erreurs groupées ; code de sortie 1 s'il y en a. */
const {chromium}=require('playwright');
const URL0=(process.argv.find(a=>/^https?:/.test(a))||'http://localhost:8765/');
const RAPIDE=process.argv.includes('--rapide');
const PROFOND=process.argv.includes('--profond');   /* après chaque clic, 25 clics au hasard dans ce qui s'ouvre (exercices, jeux, leçons) */
const VUES=['landing','accueil','parcours','jouer','cours','piano','boutique','profil','premium','legal','ecole'];
const EVITER=/اشترِ|購入|구매|kaufen|comprar|acquista|déconnex|log ?out|sign ?out|supprimer|delete|payer|acheter|abonne|checkout|s'abonner|stripe|google play|app store|partager|share|télécharger|install/i;
const erreurs=new Map();
function noter(m,ctx){m=String(m).slice(0,400);const k=m.split('\n')[0];const e=erreurs.get(k)||{n:0,ctx:new Set(),m};e.n++;if(e.ctx.size<6)e.ctx.add(ctx);erreurs.set(k,e);}
(async()=>{
  const b=await chromium.launch();
  const configs=RAPIDE?[['fr',false],['en',false],['ar',true],['ja',true],['de',false],['pt',true]]:(PROFOND?[['fr',false],['en',true]]:[['fr',false],['fr',true],['en',true],['ar',false]]);
  for(const [lang,mobile] of configs){
    const ctx=await b.newContext(mobile?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,locale:lang}:{viewport:{width:1280,height:800},locale:lang});
    await ctx.route(/stripe|umami|plausible|googletagmanager|google-analytics|doubleclick|facebook\.net/,r=>r.abort());
    await ctx.addInitScript(()=>{document.addEventListener('securitypolicyviolation',e=>{console.error('CSP bloque : '+e.violatedDirective+' ← '+((e.target&&e.target.outerHTML)||'').slice(0,160)+' '+(e.sourceFile||'')+':'+(e.lineNumber||''));},true);});
    const p=await ctx.newPage();let ici='?';
    p.on('pageerror',e=>noter((e.message||e)+'\n'+String(e.stack||'').split('\n').slice(1,3).join('\n'),`${lang}${mobile?'/tel':''} ${ici}`));
    p.on('console',m=>{if(m.type()==='error'){const t=m.text();if(/GSI_LOGGER|Failed to load resource|net::ERR|status of 40[0-9]|CORS|favicon/i.test(t))return;if(/inline event handler violates/.test(t))return;   /* le détail arrive par « CSP bloque » */
      const l=m.location()||{};noter('console: '+t.slice(0,250)+(l.url?' ['+String(l.url).split('/').pop()+':'+l.lineNumber+']':''),`${lang}${mobile?'/tel':''} ${ici}`);}});
    p.on('dialog',d=>d.dismiss().catch(()=>{}));
    await p.goto(URL0+'?lang='+lang,{waitUntil:'load'});await p.waitForTimeout(2500);
    for(const v of VUES){
      ici=v;
      /* 17 déc. 2026 : « Execution context was destroyed » = la page s'est rechargée (nouvelle version qui arrive pendant le test) : on réessaie une fois au lieu de crier au bug (faux échecs + e-mails) */
      let okv=false;for(let essai=0;essai<2&&!okv;essai++){try{await p.evaluate(v=>{if(typeof showView==='function')showView(v);},v);await p.waitForTimeout(700);okv=true;}catch(e){if(essai===0&&/context was destroyed|navigation/i.test(e.message)){await p.waitForLoadState('load').catch(()=>{});await p.waitForTimeout(2500);continue;}noter('showView '+v+' : '+e.message,`${lang} ${v}`);break;}}
      if(!okv)continue;
      if(RAPIDE)continue;
      for(let i=0;i<14;i++){
        const n=await p.evaluate(({i,EV})=>{
          const vis=[...document.querySelectorAll('.view.active button, .view.active [role=button], .view.active a[href^="#"]')].filter(x=>x.offsetParent!==null&&!x.disabled&&!new RegExp(EV,'i').test(x.textContent||''));
          const x=vis[i];if(!x)return null;const t=(x.textContent||x.getAttribute('aria-label')||'').trim().slice(0,30);x.click();return t;
        },{i,EV:EVITER.source}).catch(()=>null);
        if(n===null)break;
        ici=`${v} → « ${n} »`;
        await p.waitForTimeout(600);
        if(PROFOND)for(let k=0;k<25;k++){
          const c=await p.evaluate(EV=>{
            const root=document.querySelector('#modalRoot:not(:empty)')||document.querySelector('.view.active')||document.body;
            const vis=[...root.querySelectorAll('button,[role=button],.key,[data-note],[data-ans],[data-choice]')].filter(x=>x.offsetParent!==null&&!x.disabled&&!new RegExp(EV,'i').test(x.textContent||''));
            if(!vis.length)return null;const x=vis[Math.floor(Math.random()*vis.length)];const t=(x.textContent||'').trim().slice(0,20);
            x.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true}));x.click();x.dispatchEvent(new PointerEvent('pointerup',{bubbles:true}));return t;
          },EVITER.source).catch(()=>null);
          if(c===null)break;await p.waitForTimeout(350);
        }
        await p.keyboard.press('Escape').catch(()=>{});
        await p.evaluate(v=>{try{document.querySelectorAll('#modalRoot .modal-close,[data-close]').forEach(b=>b.click());}catch(e){}if(typeof showView==='function')showView(v);},v).catch(()=>{});
        await p.waitForTimeout(250);
      }
    }
    await ctx.close();
  }
  await b.close();
  if(!erreurs.size){console.log('✅ Aucune erreur trouvée.');return;}
  console.log(`❌ ${erreurs.size} erreur(s) différente(s) :\n`);
  for(const e of [...erreurs.values()].sort((a,b)=>b.n-a.n))console.log(`• (${e.n}×) ${e.m}\n   vue : ${[...e.ctx].join(' | ')}\n`);
  process.exitCode=1;
})();
