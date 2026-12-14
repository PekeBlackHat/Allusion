// Walters W.18, fol. 146r. The only paint is the museum's unaltered CC0 JPEG.
// The two trimming paths follow its folio coordinates (1275 × 1800).
// Both pieces share the collar at y=1024. No synthetic continuation at the gutter.
function rootPainting(){
 const body=`M35 312L39 333Q50 330 56 336Q65 330 81 336L55 346L66 357Q57 356 63 363L78 357L109 351L133 336L138 326Q143 325 144 335Q168 323 209 318Q201 316 193 298Q204 311 215 303Q239 292 260 325Q311 339 343 382Q355 402 352 469L347 566L338 555L333 569Q315 556 307 584Q292 611 261 602L264 617Q256 605 226 613Q204 621 196 599L175 593L182 602Q191 612 173 619L177 611L158 610L161 602L128 596Q128 621 123 625Q104 771 132 966L107 909L105 1027L81 1027Q74 936 57 889Q45 823 54 680Q34 616 34 506L46 531L51 474Q25 422 83 408L89 397Q52 395 35 378Z
 M143 350Q175 341 199 343Q176 341 163 351L142 367Z
 M62 374L87 368L97 370L93 381Q82 383 62 374Z
 M76 365Q86 359 102 359L98 367Z`;
 const foot=`M81 1022L105 1022L128 1018L126 1012L146 1016L153 1000L158 1014L174 1011L173 1019L161 1021Q181 1022 183 1039L195 1062L187 1065L188 1077L198 1079L204 1092L198 1093Q203 1112 186 1129Q210 1150 190 1164Q178 1141 153 1177Q172 1174 171 1192L156 1186L139 1208L98 1207Q94 1227 86 1236Q91 1259 56 1254Q31 1252 28 1210L29 1144L40 1120L29 1122L29 1093L42 1092L29 1075L30 1029L43 1002Q34 1006 39 990Q55 974 59 1014Q80 1029 70 1053L79 1051Z
 M34 1044Q34 1089 70 1061Q47 1058 59 1034Q40 1028 34 1044Z`;
 const photo=`<use href="#lb-rochester" transform="scale(1275 1800)"/>`;
 return `<g id="rochester" aria-hidden="true">
  <g class="rt-paint" aria-hidden="true" transform="translate(743 320) rotate(22) scale(-.47 .47) translate(-189 -463)">
   <clipPath id="rt-body"><path clip-rule="evenodd" d="${body}"/></clipPath>
   <clipPath id="rt-foot"><path clip-rule="evenodd" d="${foot}"/></clipPath>
   <g clip-path="url(#rt-body)">${photo}</g>
   <g class="rt-foot" clip-path="url(#rt-foot)">${photo}</g>
  </g>
  <use href="#ar-spur"/>
  <ellipse class="rt-touch" cx="743" cy="320" rx="78" ry="75" fill="transparent" stroke="none"/>
 </g>`;
}

// A trail is transient reading state, bound to one account, report and scope.
let rootReading=null;
function clearRootTrail(){rootReading=null}
function rootReport(){
 if(!atmosphere.binding||atmosphere.switching||atmosphere.drawer==='collections'||graftCurrent?.stale)return '';
 const rows=scopeReports();
 const id=treeSeed||(!graftCurrent&&rows.length===1?rows[0].id:'');
 return id.startsWith('adaptive-')&&rows.some(r=>r.id===id)&&reportFolder(id)?id:'';
}
function rootCurrent(){
 const r=rootReading;
 if(!r||r.owner!==recipientKey||r.report!==rootReport()||r.folder!==reportFolder(r.report)?.id||
   r.graft!==graftCurrent?.id||r.version!==graftCurrent?.scope.version||r.epoch!==treeIlluminateEpoch)return null;
 return r;
}
// The returning segment starts at the first occurrence of the repeated
// source. Any approach to it remains in the ordered trail, outside the ring.
function traceReturn(beast,t){
 const paint=beast.querySelector('.rt-paint'),previous=paint.querySelector('.rt-journey');
 if(previous?.trail===t)return;
 previous?.remove();
 if(!t)return;
 const {path}=t,start=path.indexOf(path.at(-1)),steps=path.length-1-start;
 if(start<0||steps<1)return;
 paint.insertAdjacentHTML('beforeend',`<g class="rt-journey" pointer-events="none" aria-hidden="true">
 <path d="M55 346Q95 351 112 359Q48 453 61 568C51 793 92 861 89 1024C91 1093 21 1114 39 1193Q61 1281 90 1206Q62 1167 132 1186Q208 1166 147 1104L154 1060Q132 1018 98 1029C104 883 74 799 90 661Q168 566 288 576Q369 553 312 408Q243 265 105 360L55 346" fill="none" stroke="#efb443" stroke-width="6" stroke-linecap="round" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="1"/>
 <circle r="12" stroke="#9c5513" stroke-width="4" fill="#fff9b7"/></g>`);
 const layer=paint.lastElementChild,route=layer.firstElementChild,light=layer.lastElementChild;
 layer.trail=t;
 const length=route.getTotalLength();
 const place=(dot,f)=>{
  const p=route.getPointAtLength(length*f);
  dot.setAttribute('cx',p.x);dot.setAttribute('cy',p.y);
 };
 const pins=path.slice(start,-1).map((id,i)=>{
  const dot=document.createElementNS('http://www.w3.org/2000/svg','circle');
  dot.setAttribute('fill','#f9d882');dot.setAttribute('stroke','#75532a');dot.setAttribute('r','7');
  place(dot,i/steps);layer.insertBefore(dot,light);
  return dot;
 });
 const began=performance.now(),delay=Math.min(1100,5200/steps);
 function move(now){
  if(!layer.isConnected||rootCurrent()?.selected!==t||atmosphere.drawer||bookMotionOff())return settle(1);
  const edge=(now-began)/delay,u=Math.min(1,(edge%1)/.86);
  settle(Math.min(1,(Math.floor(edge)+u*u*(3-2*u))/steps));
  if(edge<steps)requestAnimationFrame(move);
 }
 function settle(f){
  route.setAttribute('stroke-dashoffset',1-f);place(light,f);
  pins.forEach((dot,i)=>dot.setAttribute('opacity',f>=i/steps?1:0));
 }
 settle(0);move(began);
}
function rootMount(svg){
 const report=rootReport(), context=$('at-context');
 if(!rootCurrent())clearRootTrail();
 let link=$('root-source');
 if(!link){context.insertAdjacentHTML('beforeend','<button class="at-text" id="root-source" data-at-drawer="trails">Source trails →</button>');link=$('root-source')}
 link.hidden=!report;
 let beast=svg.querySelector('#rochester');
 if(!beast){
  svg.querySelector('.lb-art').insertAdjacentHTML('afterend',rootPainting());
  beast=svg.querySelector('#rochester');
  beast.querySelector('.rt-paint').addEventListener('click',()=>{
   if(rootCurrent()?.selected?.loop)atmosphereOpenDrawer('citations');
  });
  beast.querySelector('.rt-touch').addEventListener('keydown',e=>{
   if((e.key==='Enter'||e.key===' ')&&rootCurrent()?.selected?.loop){e.preventDefault();atmosphereOpenDrawer('citations')}
  });
 }
 const on=!!rootCurrent()?.selected?.loop;
 traceReturn(beast,on?rootCurrent().selected:null);
 $('at-scene').classList.toggle('root-awake',on);
 // The clipped photograph still has page-sized SVG bounds. Keep the
 // focusable control on the visible branch, including at phone widths.
 const target=beast.querySelector('.rt-touch');
 if(on){
  beast.removeAttribute('aria-hidden');
  target.setAttribute('role','button');target.setAttribute('tabindex','0');
  target.setAttribute('aria-label','The Root That Eats Itself · Open citation trail');
  target.dataset.atDrawer='citations';
 }else{
  beast.setAttribute('aria-hidden','true');
  for(const attr of ['tabindex','role','aria-label','data-at-drawer','aria-expanded'])target.removeAttribute(attr);
 }
}
async function readRootTrails(){
 const report=rootReport();if(!report)return;
 const r=rootReading={report,folder:reportFolder(report).id,owner:recipientKey,graft:graftCurrent?.id,version:graftCurrent?.scope.version,epoch:treeIlluminateEpoch};
 try{
  const data=await api('/api/grafts',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action:'source_trails',report_id:report,folder_id:r.folder,graft_id:r.graft})});
  if(data.report_id!==report)throw Error();
  r.data=data;
 }catch{r.error=true}
 if(rootCurrent()===r&&atmosphere.drawer==='trails'&&manuscriptActive())atmosphereRefresh();
}
function rootMargin(){
 const r=rootCurrent(),t=r?.selected;if(!t)return '';
 return `<span class="at-eyebrow">${esc(atmosphereTitle(r.report))}</span>${t.loop?
 '<h2>Citation loop</h2><p>This citation trail leads back to a source already in the chain.</p><p class="at-fine">The pattern alone cannot tell us whether a claim is true.</p>':
 '<h2>Source trail</h2><p>No return to an earlier source on this trail.</p>'}
 <button class="at-action" id="root-read" data-at-drawer="citations">View citations →</button>
 <button class="at-text" data-root-back>Return to leaf</button>`;
}
function rootDrawerHTML(kind){
 const r=rootCurrent();
 if(!r||r.error)return '<p role="status">This report’s saved references are unavailable. Reopen its project to check the current records.</p>';
 if(!r.data)return '<p role="status">Reading saved references…</p>';
 const {nodes,trails}=r.data, name=id=>esc(nodes[id].title);
 if(kind==='trails'){
  return `<p>${esc(atmosphereTitle(r.report))}</p>${trails.length?'<p>Choose a starting source to trace its references.</p>':'<p>No documented citation trail was saved for this report.</p>'}${trails.map((t,i)=>`<button class="at-record" data-root-path="${i}"><span>${name(t.path[0])} → ${name(t.path[1])}</span><small>Trail ${i+1} · ${t.path.length-1} ${t.path.length===2?'citation':'citations'}</small></button>`).join('')}`;
 }
 if(!r.selected)return '';
 const {path,loop}=r.selected;
 const link=(id,label)=>`<a href="${esc(safeURL(nodes[id].url||'https://doi.org/'+encodeURIComponent(id).replace('%2F','/'))||'#')}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`;
 return `<div class="rt-evidence"><p>${loop?'Citation loop':'Recorded references'} · ${esc(atmosphereTitle(r.report))}</p>
 <ol>${path.slice(1).map((target,i)=>{
   const source=path[i];
   return `<li>${link(source,name(source))} <em>cites</em> ${link(target,name(target))}
    <small>${esc(source)} → ${esc(target)}</small>
    <a href="${esc(safeURL(nodes[source].record||'https://api.crossref.org/works/'+encodeURIComponent(source))||'#')}" target="_blank" rel="noopener noreferrer">Source reference list ↗</a></li>`
 }).join('')}</ol>${loop?`<p>Returns to source ${path.indexOf(path.at(-1))+1}. Citation alone does not establish agreement.</p>`:''}
 <button class="at-text" data-at-drawer="trails">Other trails →</button></div>`;
}
function initRootTrail(){
 document.addEventListener('click',e=>{
  if(!manuscriptActive()||!atmosphere.binding)return;
  const b=e.target.closest('[data-root-path],[data-root-back],[data-at-drawer="trails"]');
  if(!b)return;
  if(b.dataset.atDrawer==='trails'){
   if(atmosphere.drawer!=='trails')readRootTrails();
   return;
  }
  const r=rootCurrent();if(!r)return;
  if(b.hasAttribute('data-root-back'))clearRootTrail();
  else r.selected=r.data?.trails[Number(b.dataset.rootPath)];
  atmosphereOpenDrawer('');
  ($('root-read')||$('root-source'))?.focus({preventScroll:true});
  if(matchMedia('(max-width:700px)').matches)$('at-tree-plane').scrollIntoView({block:'start'});
 },true);
}
