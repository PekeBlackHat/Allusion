// Living Binding preview. Geometry is in the original 760-unit plate.
// The figures and the vegetal bands are ornaments, never report anchors.
const bindingPlate = {
 coil: ['coil',-110,89,301,451.5,1,-7,
  'M-4 171L117 165L92 276L1 260ZM28 367L94 361L161 490L36 527ZM53 68H226V106H53Z'],
 roots: ['porters',101,552,558,186,1,0,
  'M143 563L259 572L230 675L177 692ZM617 563L501 572L530 675L583 692ZM300 668L341 675L330 728H264ZM460 668L419 675L430 728H496Z'],
 left: ['reader',-66,447,211,124,1,0,'M38 451L79 448L98 492L71 518L40 504Z'],
 right: ['reader',824,119,214,126,-1,0,'M633 122L706 183L729 224L680 248L641 181Z'],
 bands: ['M37 550C-2 721 239 681 324 715Q374 737 411 706',
         'M723 550C762 721 521 681 436 715Q386 737 349 706',
         'M82 607C169 754 276 662 350 726Q380 749 410 726C484 662 591 754 678 607']
};
function bindingPaint(){
 const painted=Object.entries(bindingPlate).filter(([k])=>k!=='bands').map(([key,[file,x,y,w,h,dir,angle,cut]])=>
  `<g class="lb-${key}"><use href="#lb-${file}" transform="translate(${x} ${y}) rotate(${angle}) scale(${dir*w} ${h})"/>${arborCrossing('lb-'+key,cut)}</g>`).join('');
 return `<g class="lb-art" aria-hidden="true">
  <g class="lb-vellum">${arborScroll('M-19 492C-91 435 -88 260 19 174S144 90 191 69Q249 34 332 43',3)}
  ${arborSprig(184,74,45,.93)+arborSprig(246,52,-48,.67)+arborSprig(144,87,64,.73,'flower')}
  ${arborScroll('M615 124C795 77 815 195 750 201C727 204 726 171 747 176M-28 527Q-33 597 66 574Q131 554 110 508',3)}
  ${arborSprig(760,200,71,.8)+arborSprig(701,115,-51,.66)+arborSprig(4,572,-60,.9)}</g>
  <clipPath id="lb-root-ends"><path d="M80 552H212Q181 648 279 665L271 701H78ZM680 552H548Q579 648 481 665L489 701H682Z"/></clipPath>
  <clipPath id="lb-ivy-ends"><path d="M-73 439H44L21 577H-73ZM830 109H728L746 257H830Z"/></clipPath>
  <g class="lb-bands"></g>${painted}<g class="lb-habitat"></g></g>`;
}
function bindingInstall(svg){
 if(svg.querySelector('.lb-art'))return;
 const engraving=svg.querySelector('.at-engraving');
 engraving.insertAdjacentHTML('beforeend',bindingPaint());
 const defs=svg.querySelector('defs');
 if(defs.querySelector('#lb-coil'))return;
 for(const img of $('binding-art').content.querySelectorAll('img')){
  const node=document.createElementNS(svg.namespaceURI,'image');
  for(const [k,v] of Object.entries({id:'lb-'+img.alt,width:1,height:1,href:img.src,preserveAspectRatio:'none'}))node.setAttribute(k,v);
  defs.append(node);
 }
}
function bindingPair(branch){
 const pair=branch?.evidence_pair;
 return Array.isArray(pair)&&pair.length===2&&pair.every(p=>typeof p?.excerpt==='string'&&p.excerpt.trim()&&(p.title||p.url))?pair:null;
}
function bindingAnchors(branch,scope,leaves){
 if(!bindingPair(branch)||branch.graft_origins?.length!==2)return null;
 const points=[];
 for(const side of branch.graft_origins){
  // Ambiguous origin lists belong in the margin. Never guess which copy.
  if(!Array.isArray(side)||side.length!==1||typeof side[0]!=='string'||!Object.hasOwn(scope?.reports||{},side[0]))return null;
  const matches=leaves.filter(l=>l.dataset.report===side[0]&&!l.hidden);
  if(matches.length!==1||points.includes(matches[0]))return null;
  points.push(matches[0]);
 }
 return points;
}
function bindingChosen(){
 return atmosphere.switching||atmosphere.drawer==='collections'||!graftCurrent?null:manuscriptChosen();
}
// Original vector studies after Walters W.82 f.193r and W.148 f.276v.
// These ornaments have no hit regions and never participate in evidence paths.
function bindingVisitor(){
 return `<g stroke="#271d16" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.5">
 <defs>
 <linearGradient id="lb-lake" x2="0" y2="1"><stop stop-color="#c0d297"/><stop offset=".5" stop-color="#468784"/><stop offset="1" stop-color="#133d49"/></linearGradient>
 <linearGradient id="lb-foil"><stop stop-color="#b78136"/><stop offset=".32" stop-color="#ffeda9"/><stop offset=".56" stop-color="#b3833a"/><stop offset=".83" stop-color="#f5d582"/><stop offset="1" stop-color="#ac7532"/></linearGradient>
 </defs>
 <g class="lb-reveal">
 <path fill="url(#lb-foil)" d="M4 53Q21 46 27 55Q47 51 55 58Q75 52 82 58Q98 48 109 57Q121 45 137 55Q146 41 164 53Q176 37 192 48Q201 28 217 41Q224 20 245 34Q253 13 270 24Q287 7 303 22L301 12C205 24 201 49 5 45Z"/>
 <path d="M1 49C199 63 214 20 302 17" fill="none" stroke="#d9ae58" stroke-width="8"/><path d="M1 49C199 63 214 20 302 17" fill="none" stroke="#204250" stroke-width="5"/>
 <path fill="#667b42" stroke="#e7c87c" d="M29 49C11 63 14 38 1 38Q21 31 29 49M26 50Q12 48 10 60Q22 64 26 50M298 17Q311 1 336 8Q317 27 298 17M300 17Q320 20 328 44Q303 43 300 17"/>
 <path d="M328 10L301 17L320 37M6 40L22 48" fill="none" stroke="#f4dc98"/>
 <path fill="url(#lb-lake)" stroke="#e6bd73" d="M63 25C95 43 119 32 148 19C176 6 190 33 219 20S252 -4 274 12Q285 21 298 15C279 33 264 2 244 18C215 42 202 29 176 34C133 39 110 53 66 42Z"/>
 <path fill="none" stroke="#173438" d="M79 30Q106 43 149 24T205 28Q229 25 247 13M78 38Q109 46 147 32M224 30Q264 1 277 16"/>
 <path fill="#be5229" stroke="#291c18" d="M147 24Q171 11 190 26L174 32L166 41Q161 50 156 45L160 39Q144 51 142 44L154 36Q135 41 138 34L158 30Z"/>
 <path fill="none" stroke="#ffd187" d="M154 23L165 28L147 36M173 27L154 44M181 27L163 44"/>
 ${Array.from({length:9},(_,i)=>`<path transform="translate(${87+i*6} ${35+Math.cos(i*.32)*3})" d="M0 0q3 6 6 0" fill="none" stroke="#f8d994" stroke-width="1"/>`).join('')}
 <circle cx="301" cy="17" r="6" fill="#983f21" stroke="#f2cf86"/><circle cx="300" cy="16" r="2" fill="#f9e7a2"/>
 </g>
 <g class="lb-beard">
 <path fill="#c7bf87" stroke="#eed595" d="M33 47Q49 43 52 29L60 14Q62 5 79 8L87 16Q98 15 91 22Q99 29 88 30Q90 37 80 35L71 41L69 52Q66 48 63 45Q62 53 52 54L54 43Q45 52 33 47Z"/>
 <path fill="#ead0a1" d="M72 10Q58 5 56 19L49 26L56 26L53 31Q61 37 68 30L77 33L83 23L78 13Z"/>
 <path fill="#d6cc9a" d="M52 30Q58 31 62 29Q65 23 73 23C69 38 79 39 71 46L66 40L63 51L59 41L51 51L51 42L41 46Q50 39 52 30"/>
 <path d="M52 20L58 17L64 19M57 22Q60 18 64 22Q60 25 57 22M53 28L59 27M74 21Q82 16 77 25M58 36L55 43M64 33L63 41M67 29L70 37M76 12Q89 8 86 21Q83 24 82 19M85 29q7 -9 6 0" fill="none"/>
 <circle cx="59" cy="22" r="1.4"/><path fill="none" stroke="#fff1c9" d="M57 34L50 41M65 32L67 37M60 13L68 11"/>
 </g></g>`;
}
const visitedMargins=new WeakSet();
function bindingPinwheel(){
 return `<g transform="translate(590 89) rotate(-18)" stroke="#362018" stroke-width="1.6" fill="url(#lb-foil)">
 <path d="M-38 0Q-22 -24 -15 -9C38 -15 41 56 10 64Q-5 71 8 81Q-12 75 4 58C25 23 5 -4 -25 3Z" fill="#41627a" stroke="#dec080"/>
 <path d="M-21 -4L-38 -16L-34 -6L-47 4L-27 7L-21 2L-14 4Z"/><circle cx="-30" cy="-1" r="1.8" fill="#38180e"/>
 <path d="M16 3C36 -11 53 31 49 56L38 37L40 54L27 30L24 42Z" fill="#ad614d" stroke="#f8d787"/>
 <path d="M19 7L35 35M23 7L42 35" fill="none"/>
 <g transform="translate(6 79)"><g class="lb-wheel">${[0,90,180,270].map((a,i)=>`<path transform="rotate(${a})" fill="${i%2?'#8d392d':'#375c77'}" stroke="#debb6d" d="M0 0Q-6 -22 5 -28L3 -19Q10 -8 0 0"/>`).join('')}<circle r="5"/></g></g></g>`;
}
function withdrawLigature(slot){
 if(!slot?.dataset.graft)return;
 slot.dataset.graft='';
 const old=slot.querySelector('.lb-tie:not(.lb-release)');
 if(!old||typeof bookMotionOff!=='function'||bookMotionOff()){slot.replaceChildren();return;}
 old.classList.add('lb-release');
 const end=()=>old.remove();
 old.addEventListener('animationend',ev=>{if(ev.animationName==='lb-release')end();});
 setTimeout(end,600);
}
function bindingHabitat(svg,leaves,g,active){
 const slot=svg.querySelector('.lb-habitat');
 if(!slot)return;
 const groups=active?g.scope.folders.filter(f=>f.report_ids.length):[];
 if(groups.length<2){withdrawLigature(slot);return;}
 const points=groups.map(f=>{
  const l=leaves.find(l=>l.dataset.report===treeSeed&&f.report_ids.includes(treeSeed))||leaves.find(l=>f.report_ids.includes(l.dataset.report));
  return l?.transform.baseVal.getItem(0).matrix;
 }).filter(Boolean).sort((l,r)=>l.e-r.e);
 if(points.length<2){withdrawLigature(slot);return;}
 const a=points[0],b=points.at(-1);
 const key=JSON.stringify([g.id,g.scope.version,treeSeed,points.map(p=>[p.e,p.f])]);
 const visit=groups.length>=3&&atmosphere.binding&&!huntBusy&&!activeHunt;
 slot.querySelector('.lb-wheel')?.getAnimations().forEach(anim=>{
  if(!visit||bookMotionOff())anim.cancel();
 });
 if(slot.dataset.graft===key)return;
 withdrawLigature(slot);
 const x=Math.max(145,Math.min(615,(a.e+b.e)/2));
 const y=Math.max(125,Math.min(560,(a.f+b.f)/2+(Math.hypot(a.e-b.e,a.f-b.f)<260?86:0)));
 const turn=Math.max(-22,Math.min(22,Math.atan2(b.f-a.f,b.e-a.e)*180/Math.PI));
 const scale=Math.min(.94,Math.max(.68,Math.abs(a.e-b.e)/375));
 const angle=turn*Math.PI/180;
 const connectors=points.map((p,i)=>{
  const u=(i===0?-162:i===points.length-1?133:0)*scale,v=(i===0?13:i===points.length-1?-19:4)*scale;
  const sx=x+u*Math.cos(angle)-v*Math.sin(angle),sy=y+u*Math.sin(angle)+v*Math.cos(angle);
  return `<path class="lb-stitch" pathLength="1" d="M${sx} ${sy} Q${(p.e+sx)/2} ${sy+35} ${p.e} ${p.f}" fill="none" stroke="#d6b467" stroke-width="2.8"/>`;
 }).join('');
 slot.dataset.graft=key;
 slot.insertAdjacentHTML('beforeend',`<g class="lb-tie" style="--delay:${slot.childElementCount?'.46s':'0s'}">${connectors}
 <g class="lb-stranger" transform="translate(${x} ${y}) rotate(${turn}) scale(${scale}) translate(-168 -36)">${bindingVisitor()}</g>
 ${groups.length>=3?bindingPinwheel():''}</g>`);
 if(visit&&!visitedMargins.has(g)){
  visitedMargins.add(g);
  if(!bookMotionOff())slot.lastElementChild.querySelector('.lb-wheel').animate(
   [{transform:'rotate(0deg)'},{transform:'rotate(360deg)'}],
   {duration:1560,delay:slot.childElementCount>1?2420:1960,easing:'cubic-bezier(.48,.04,.29,1)'});
 }
}
const bindingChecks=new WeakMap(),bindingPending=new WeakSet();
function bindingReadiness(){
 const g=graftCurrent;
 if(!g)return 'selection';
 if(g.stale)return 'stale';
 const check=bindingChecks.get(g);
 if(check?.error)return 'error';
 if(!g.scope.reports[treeSeed]){
  if(bindingPending.has(g))return 'waiting';
  return 'selection';
 }
 return check?.leaves?.[treeSeed]||'waiting';
}
function bindingRequirement(){
 const message={seed:'This report has no usable passage. Choose a different leaf or add a source with readable text.',
 within:'Only this folder has another usable source. Choose another starting leaf or add readable sources to a second folder for a cross-folder Hunt.',
 target:'Add a different source with readable text to another report, then choose the folders again.',
 selection:'Select a report in the chosen folders to explore its passages.',
 stale:'The folders have changed. Choose them again to use the latest reports.',
 error:'Could not check the saved passages.',waiting:'Checking saved passages…'}[bindingReadiness()];
 return `<p role="status">${message||''}</p>${bindingReadiness()==='error'?'<button class="at-text" data-lb-retry>Check again</button>':''}`;
}
async function bindingCheckScope(g){
 if(!g||(!g.scope.reports[treeSeed]&&!bindingPending.has(g))||g.stale||atmosphere.switching||bindingChecks.has(g))return;
 const key=recipientKey;
 bindingChecks.set(g,{});
 try{
  const data=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'hunt_readiness',graft_id:g.id}),timeoutMs:90000});
  if(data.scope_version!==g.scope.version)throw Error('Scope changed');
  bindingChecks.set(g,data);
 }catch{bindingChecks.set(g,{error:true});}
 if(key!==recipientKey||g!==graftCurrent||!canopyMode()||!manuscriptActive()||atmosphere.switching)return;
 if(bindingPending.has(g)){
  const checks=bindingChecks.get(g);
  if(checks.leaves){
   bindingPending.delete(g);
   // Respect a deliberate choice. Otherwise name a usable starting report
   // without starting an investigation or activating any evidence paths.
   if(!treeSeed){
    const ids=Object.keys(g.scope.reports);
    treeSeed=['ready','within','target','seed'].map(state=>ids.find(id=>checks.leaves[id]===state)).find(Boolean)||'';
   }
  }
  if(!atmosphere.drawer){
   atmosphereRefresh();
   if(document.activeElement===document.body)$('lb-run')?.focus({preventScroll:true});
   return;
  }
 }
 const slot=$('lb-availability');
 if(slot)slot.innerHTML=bindingExplore(g);
 if(atmosphere.drawer==='hunt'&&!activeHunt&&!huntBusy)$('at-drawer').innerHTML=atmosphereDrawerHTML();
 bindingStage();
}
function bindingExplore(g){
 const state=bindingReadiness(),ready=state==='ready';
 const h=activeHunt;
 const current=h&&h.graft_id===g.id&&h.scope_version===g.scope.version&&h.seed===treeSeed;
 if((ready||state==='within')&&huntBusy)return '<p role="status">Looking for overlooked connections…</p>';
 if((ready||state==='within')&&current&&h.status==='complete'&&h.result){
  const count=h.result.bridges?.length||0;
  const message=count?count+' possible '+(count===1?'connection':'connections')+' to review.':huntEmptyMessage(h.result);
  return `<p role="status">${esc(message)}</p><button class="at-text" data-at-drawer="hunt">${count?'Review Hunt':'Hunt details'} →</button>`;
 }
 if(ready)return `<p id="lb-ready" role="status">Your Graft is ready. Run Hunt to look for overlooked connections across these folders.</p>
  <button class="at-action" id="lb-run" aria-describedby="lb-ready lb-local">Run Hunt</button>
  <p id="lb-local" class="at-fine">Uses saved text locally. First use may download the model.</p>
  <button class="at-text" data-at-drawer="hunt">${g.hunts?.some(h=>h.seed===treeSeed)?'Saved hunts & options':'Hunt options'} →</button>`;
 if(state==='within')return bindingRequirement()+'<button class="at-text" data-at-drawer="hunt">Explore this folder →</button>';
 return bindingRequirement()+(g.hunts?.some(h=>h.seed===treeSeed)?'<button class="at-text" data-at-drawer="hunt">Revisit saved comparisons →</button>':'');
}
function bindingStage(){
 const picker=$('lb-leaves');
 if(picker&&(!canopyMode()||atmosphere.switching||picker.dataset.scope!==(graftCurrent?.id||'')))picker.close();
 const scene=$('at-scene'),svg=scene?.querySelector('#manuscript-tree-slot .account-tree-art>svg');
 if(!svg)return;
 const enabled=canopyMode();
 const tools=scene.querySelector('[data-at-drawer="scope"]');
 if(tools)tools.textContent=enabled&&!graftCurrent?'Tree settings':'Graft details';
 scene.classList.toggle('lb',enabled);
 $('binding-toggle').setAttribute('aria-pressed',String(!!atmosphere.binding));
 svg.querySelector('.lb-link')?.remove();
 svg.querySelectorAll('.lb-point,.lb-picked').forEach(l=>l.classList.remove('lb-point','lb-picked'));
 if(!enabled){
  delete scene.dataset.binding;delete scene.dataset.growth;delete scene.dataset.hunt;
  return;
 }
 scene.querySelectorAll('[data-at-drawer]').forEach(el=>el.setAttribute('aria-expanded',String(el.dataset.atDrawer===atmosphere.drawer)));
 bindingInstall(svg);
 rootMount(svg);
 const weaving=atmosphere.drawer==='collections', b=bindingChosen(), pair=bindingPair(b);
 const ready=!!pair,stage=weaving?'gather':ready?'reading':graftCurrent?.status==='draft'&&!atmosphere.switching?'prepared':'rest';
 scene.dataset.binding=stage;
 const bands=svg.querySelector('.lb-bands'), count=weaving?manuscriptScope().folders.length:stage==='prepared'?graftCurrent.scope.folders.length:0;
 if(bands.dataset.count!==String(count)){
  bands.dataset.count=count;
  bands.innerHTML=bindingPlate.bands.slice(0,Math.min(3,count)).map((d,i)=>
   arborScroll(d,5)+`<path d="${d}" fill="none" stroke="${['#254378','#833c28','#495626'][i]}" stroke-width="2"/>`).join('')+
   (count?arborSprig(65,625,-30,.9)+arborSprig(695,625,30,.9):'');
 }
 const leaves=[...svg.querySelectorAll('.canopy-leaf')];
 scene.dataset.growth=!leaves.length?'empty':leaves.length===1?'first':'many';
 scene.dataset.hunt=bindingReadiness()==='ready'&&!weaving&&!ready&&!atmosphere.switching?'ready':'rest';
 bindingHabitat(svg,leaves,graftCurrent,bindingReadiness()==='ready'&&!weaving&&!atmosphere.switching);
 for(const leaf of leaves){
  if(!graftCurrent||weaving||atmosphere.switching)leaf.classList.remove('association-dim','association-seed','association-related');
 }
 const seed=leaves.find(l=>l.dataset.report===treeSeed);
 if(!weaving&&seed)seed.classList.add('lb-picked');
 const anchors=ready?bindingAnchors(b,graftCurrent.scope,leaves):null;
 if(anchors){
  const coords=anchors.map(l=>l.transform.baseVal.getItem(0).matrix);
  const d=`M${coords[0].e} ${coords[0].f} Q380 390 ${coords[1].e} ${coords[1].f}`;
  anchors.forEach(l=>l.classList.add('lb-point'));
  svg.insertAdjacentHTML('beforeend',`<g class="lb-link" aria-hidden="true" pointer-events="none"><path d="${d}" class="graft-tree-underpaint"/><path d="${d}" class="graft-tree-vine"/>${coords.map(p=>`<path transform="translate(${p.e} ${p.f})" d="M0 -9L8 0L0 9L-8 0Z" fill="#102e29" stroke="#ffdf86" stroke-width="2"/>`).join('')}</g>`);
 }
 const hint=$('lb-anchor-note');
 if(hint)hint.textContent=anchors?'Dashed vine · two saved investigations':'See the sources below. Two unique visible leaves are unavailable.';
}
function bindingSource(p){return esc(p.title||p.url);}
function bindingMargin(){
 const b=bindingChosen(), g=graftCurrent, pair=bindingPair(b);
 if(atmosphere.drawer==='collections')return '<span class="at-eyebrow">Preparing a Graft</span><h2>Gather collections</h2><p>The bands show selection only. Reports stay in their folders.</p>';
 if(pair)return `<span class="at-eyebrow">Unverified relationship</span><h2>Facing Folios</h2><p id="lb-anchor-note"></p>${pair.map((p,i)=>`<button class="at-note" data-manuscript-lens="discernment"><small>Source ${i+1}</small>${bindingSource(p)}</button>`).join('')}<button class="at-text" id="lb-read" data-manuscript-lens="discernment">Open both passages →</button>${huntCandidate===b.id&&huntMemory(b).group==='revisit'?'<button class="at-text" data-lb-revisit>Revisit comparisons →</button>':''}<button class="at-text" data-at-drawer="connections">Other relationships</button>`;
 if(b)return '<h2>Incomplete passage pair</h2><p>Two source passages are needed for comparison.</p><button data-at-drawer="connections">Other relationships</button>';
 if(!g&&projectTree.id)return projectMargin();
 if(!g){
  const reports=treeReports(scopeReports()), first=reports.length===1, id=first?reports[0].id:reports.some(r=>r.id===treeSeed)?treeSeed:'';
  if(!reports.length)return '<h2>Your first question</h2><p>Each saved report grows a leaf here.</p><button class="at-action" data-lb-ask>Ask a research question</button>';
  const enough=researchFolders.filter(f=>f.report_ids.length).length>=2;
  return (id?`<span class="at-eyebrow">${first?'Your first leaf':'Selected leaf'}</span><h2>${esc(atmosphereTitle(id))}</h2><button class="at-text" data-lb-report="${esc(id)}">Open saved report ↗</button>`:
   '<h2>Choose a leaf</h2><button class="at-text" data-at-drawer="records">Find a saved report →</button>')+
   (enough?'<p>Choose two or more folders to compare their saved passages.</p><button class="at-text" data-at-drawer="collections">Choose folders →</button>':
   '<p>To explore overlooked passages, save reports with readable sources in two different folders.</p><button class="at-text" data-lb-folders>Organize reports →</button><button class="at-text" data-lb-ask>Ask a research question</button>');
 }
 if(!treeSeed&&bindingPending.has(g))return '<h2>Preparing your Graft</h2>'+bindingRequirement();
 if(g&&treeSeed&&(g.status==='draft'||bindingReadiness()!=='ready'))return `<span class="at-eyebrow">Starting leaf</span><h2 title="${esc(atmosphereTitle(treeSeed))}">${esc(atmosphereTitle(treeSeed))}</h2><div id="lb-availability">${bindingExplore(g)}</div><button class="at-text" data-at-drawer="records">Change starting leaf</button><button class="at-text" data-lb-report>Open saved report ↗</button>`;
 if(g&&!graftBranches(g).length&&!treeSeed)return '<span class="at-eyebrow">No saved relationship</span><h2>Choose a leaf.</h2><button class="at-text" data-at-drawer="records">Find a leaf →</button><button class="at-text" data-at-drawer="saved">Saved grafts →</button>';
 if(g&&!treeSeed)return `<span class="at-eyebrow">Saved Graft</span><h2>Follow a leaf.</h2><p>Choose an investigation or inspect a proposal from this snapshot.</p><button class="at-text" data-at-drawer="connections">${graftBranches(g).length} proposed relationships →</button>`;
 return atmosphereMarginaliaHTML();
}
function bindingInvalidate(){
 clearRootTrail();
 resetTreeDiscovery();graftBranch='';manuscriptLens='discovery';
 atmosphere.returnFocus=null;atmosphere.returnView=null;
 atmosphereParkRefinement();$('at-reading')?.close();
 $('manuscript-folios')?.replaceChildren();
 $('at-scene')?.querySelector('.lb-link')?.remove();
}
function bindingChangeScope(){
 if(!canopyMode()||atmosphere.drawer!=='collections')return;
 // Detach from the historical snapshot before rendering the edited scope.
 if(graftCurrent||treeSeed||atmosphere.switching){
  const keep=manuscriptScope().folders.some(f=>f.report_ids.includes(treeSeed))?treeSeed:'';
  ++graftEpoch;clearTimeout(graftTimer);atmosphere.switching='';graftWorking=false;
  bindingInvalidate();graftCurrent=null;treeSeed=keep;graftMessage='';atmosphere.scopeKey='';
  try{sessionStorage.removeItem('allusion-atmosphere-v1');}catch{}
  $('at-consent').replaceChildren();
  $('at-tree-plane').inert=false;
  $('at-leaf-count').textContent=treeReports(scopeReports()).length+' saved research leaves';
 }
}
function bindingSelectReport(id){
 if(!entries.some(r=>r.id===id)||atmosphere.switching||atmosphere.drawer==='collections')return;
 if(graftCurrent?.scope.reports[id])return illuminateTree(id);
 bindingInvalidate();
 if(!graftCurrent)treeSeed=id;
 if(graftCurrent||treeReports(scopeReports()).length===1){updateTreePerspective();return openReport(id);}
 treeSeed=id;updateTreePerspective();
}
function bindingReturnTarget(){
 const el=atmosphere.returnFocus;
 if(el?.isConnected&&!el.closest('[hidden]'))return el;
 return $('lb-read')||document.querySelector('#at-scene .lb-picked')||$('binding-toggle');
}
function bindingSnapshotLabel(v){
 const date=new Date(v.created);
 return esc(Number.isNaN(date.valueOf())?'':date.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'medium'}));
}
// A phone tap may hit several rotated leaf paths. Paint order is not intent.
function bindingNearby(leaves,target,x,y){
 return leaves.filter(l=>{
  if(l===target)return true;
  const path=l.querySelector('.leaf-hit'),matrix=path?.getScreenCTM();
  if(!matrix)return false;
  const b=path.getBoundingClientRect();
  return Math.hypot(b.left+b.width/2-x,b.top+b.height/2-y)<=15||
   path.isPointInFill(new DOMPoint(x,y).matrixTransform(matrix.inverse()));
 });
}
function bindingPickLeaf(e,leaf){
 if(!e.detail||!leaf.matches('.canopy-leaf')||!matchMedia('(max-width:700px), (pointer:coarse)').matches)return false;
 const near=bindingNearby([...leaf.ownerSVGElement.querySelectorAll('.canopy-leaf')],leaf,e.clientX,e.clientY);
 if(near.length<2)return false;
 const scope=graftCurrent?.scope.reports;
 const choices=near.map(l=>l.dataset.report).sort((a,b)=>Number(!!scope?.[b])-Number(!!scope?.[a]));
 const dialog=document.createElement('dialog');
 dialog.id='lb-leaves';dialog.dataset.scope=graftCurrent?.id||'';
 dialog.setAttribute('aria-labelledby','lb-choose');
 dialog.innerHTML='<h2 id="lb-choose">Which leaf?</h2>'+choices.map(id=>{
  const r=entries.find(v=>v.id===id);
  return `<button class="at-record" data-at-leaf="${esc(id)}"><span>${esc(atmosphereTitle(id))}</span><small>${esc(reportFolder(id)?.name||'Unfiled')} · ${esc(formatDate(r?.generated_at))}${scope&&!scope[id]?' · Outside this graft':''}</small></button>`;
 }).join('')+'<form method="dialog"><button class="at-text">Cancel</button></form>';
 const prior=treeSeed;
 dialog.addEventListener('close',()=>{
  dialog.remove();
  if(!dialog.returnValue&&prior&&prior===treeSeed&&!atmosphere.switching&&dialog.dataset.scope===(graftCurrent?.id||''))
   document.querySelector('#at-scene .lb-picked')?.focus({preventScroll:true});
 },{once:true});
 $('at-scene').append(dialog);dialog.showModal();return true;
}
function initBinding(){
 document.addEventListener('click',e=>{
  if(!manuscriptActive())return;
  if(e.target.closest('#binding-toggle')){
   atmosphere.binding=!atmosphere.binding;
   clearRootTrail();
   atmosphere.drawer='';updateTreePerspective();return;
  }
  if(!canopyMode())return;
  if(e.target.closest('[data-lb-ask]')){atmosphere.drawer='';if(projectTree.id&&projectTree.id!=='*')openFolderLibrary(projectTree.id,'questions');else $('new-research').click();return;}
  if(e.target.closest('[data-lb-folders]')){$('open-projects').click();return;}
  if(e.target.closest('#lb-run')){
   if(bindingReadiness()!=='ready'||atmosphere.switching||huntBusy||atmosphere.drawer==='collections')return;
   atmosphere.drawer='hunt';
   startHunt();
   $('at-drawer')?.querySelector('[data-at-close-drawer]')?.focus();
   return;
  }
  if(e.target.closest('[data-lb-revisit]')){
   atmosphereOpenDrawer('hunt');
   const lead=$('at-drawer').querySelector('[data-group="revisit"] [aria-pressed="true"]');
   lead?.focus({preventScroll:true});lead?.scrollIntoView({block:'center'});
   return;
  }
  if(e.target.closest('[data-lb-retry]')){bindingChecks.delete(graftCurrent);atmosphereRefresh();return;}
  const item=e.target.closest('#at-scene [data-tree-relationship],#at-scene [data-hunt-candidate]');
  if(item){
   e.preventDefault();e.stopImmediatePropagation();
   if(atmosphere.switching||atmosphere.drawer==='collections')return;
   if(item.dataset.huntCandidate){
    if(item.dataset.huntId!==activeHunt?.id)return;
    recordHuntEvent('shown',[item.dataset.huntCandidate]);
   }
   huntCandidate=item.dataset.huntCandidate||'';graftBranch=item.dataset.treeRelationship||'';
   const branch=manuscriptChosen();
   if(!branch)return;
   const origin=branch.originating_leaf||branch.graft_origins?.[0]?.[0];
   if(!huntCandidate&&origin&&graftCurrent.scope.reports[origin]&&treeSeed!==origin){
    resetTreeDiscovery();treeSeed=origin;
   }
   atmosphere.drawer='';updateTreePerspective();$('lb-read')?.focus({preventScroll:true});return;
  }
  const leaf=e.target.closest('#at-scene .canopy-leaf,#at-scene [data-at-leaf]');
  if(leaf){
   e.preventDefault();e.stopImmediatePropagation();
   if(atmosphere.drawer==='collections'||atmosphere.switching)return;
   if(bindingPickLeaf(e,leaf))return;
   const picker=leaf.closest('#lb-leaves'),id=leaf.dataset.report||leaf.dataset.atLeaf;
   picker?.close('chosen');
   if(picker&&picker.dataset.scope!==(graftCurrent?.id||''))return;
   atmosphere.drawer='';bindingSelectReport(id);
   if(treeSeed===id){
    const selected=document.querySelector('#at-scene .lb-picked');
    selected?.focus({preventScroll:true});
    if(!leaf.matches('.canopy-leaf'))selected?.scrollIntoView({block:'nearest'});
   }
   return;
  }
  const report=e.target.closest('#at-scene [data-lb-report],#at-marginalia [data-open-report]');
  if(report)openReport(report.dataset.lbReport||treeSeed);
 },true);
}
