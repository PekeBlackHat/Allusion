// A temporary margin over the current reading. Only explicit records enter it.
let wake=null;
function quietBook(parent){
 if(wake&&(!parent||parent.contains(wake.origin)))wake.end();
}
function bookMotionOff(){
 return !!atmosphere.reduceMotion||matchMedia('(prefers-reduced-motion: reduce)').matches;
}
function bookOpen(origin,title,content){
 document.querySelector('.lb-wheel')?.getAnimations().forEach(a=>a.cancel());
 quietBook();
 const d=document.createElement('dialog'),id=libraryFolder,owner=recipientKey,epoch=folderEpoch;
 const m=wake={d,origin,id,current:()=>wake===m&&m.origin?.isConnected&&id===libraryFolder&&owner===recipientKey&&epoch===folderEpoch};
 d.className='wake-book'+(bookMotionOff()?' wake-still':'');
 d.setAttribute('aria-label',title);
 d.innerHTML='<header><button class="wake-close" autofocus>← Return</button><span>'+esc(title)+'</span></header><section></section>';
 const body=m.body=d.querySelector('section');
 m.end=()=>{
  if(wake!==m)return;
  wake=null;d.close();d.remove();
  if(m.origin?.isConnected)m.origin.focus({preventScroll:true});
 };
 m.paint=html=>{
  body.innerHTML=html;d.scrollTop=0;
  d.querySelector('header button').focus({preventScroll:true});
 };
 function close(){
  if(m.busy||m.leaving||m.dirty&&!confirm('Discard your unsaved changes?'))return;
  m.leaving=true;
  const tracks=bookMotionOff()?[]:body.getAnimations({subtree:true}).filter(a=>a.animationName?.startsWith('wake-'));
  if(!tracks.length)return m.end();
  // Return the illustrated origin to view when reading a long record.
  d.scrollTop=0;
  body.inert=true;
  for(const a of tracks)a.reverse();
  Promise.allSettled(tracks.map(a=>a.finished)).then(m.end);
 }
 d.addEventListener('cancel',e=>{e.preventDefault();close();});
 d.querySelector('header button').onclick=close;
 d.oninput=()=>{m.dirty=true;};
 document.body.append(d);d.showModal();m.paint(content);
 return m;
}
function revisionActions(c){
 if(!c||c.archived)return '';
 return '<div class="revision-links"><button type="button" data-rethink="'+esc(c.id)+'">Revise with a reason</button>'+
 (c.revisions?.length?'<button type="button" data-earlier="'+esc(c.id)+'">❧ Earlier wording · '+c.revisions.length+'</button>':'')+'</div>';
}
function wakePaint(name){
 return esc($('arbor-'+name).content.querySelector('img').getAttribute('src'));
}
function earlierStrip(m,c,index=c.revisions.length-1){
 const entry=c.revisions[index];
 const sound=m.binding;
 m.paint(`<div class="wake-memory">
 ${sound?`<svg viewBox="0 0 2800 1180" aria-hidden="true">
 <defs>
  <image id="wake-red" width="1536" height="1024" href="${wakePaint('manticore')}"/>
  <clipPath id="wake-neck"><path d="M1020 0H1536V870H1170L1215 636L1100 459Z"/></clipPath>
  <clipPath id="wake-tail"><path d="M0 0H476V360L303 520L348 728L282 830H0Z"/></clipPath>
  <mask id="wake-trunk"><rect width="1536" height="1024" fill="white"/><rect width="1536" height="1024" clip-path="url(#wake-neck)"/><rect width="1536" height="1024" clip-path="url(#wake-tail)"/></mask>
 </defs>
 <path d="M2720 1090Q1890 1130 1440 1030T132 1050M797 1002Q462 979 325 878T90 857" stroke="#cfac65" stroke-width="10" fill="none"/>
 <path d="M2740 1110Q1900 1133 1460 1050T300 1033" stroke="#ffde94" stroke-width="4" fill="none"/>
 <g transform="translate(1250 50)">
 <use href="#wake-red" mask="url(#wake-trunk)"/>
 <g class="wake-crown"><use href="#wake-red" clip-path="url(#wake-neck)"/></g>
 <g class="wake-tail"><use href="#wake-red" clip-path="url(#wake-tail)"/></g>
 </g>
 <path class="wake-ribbon" pathLength="1" d="M1310 315 Q1210 328 1192 427 Q1150 740 1010 993" fill="none" stroke="#f2d69b" stroke-width="42"/>
 </svg>`:''}
 <button class="wake-strip" aria-expanded="false"><span>${esc(entry.previous)}<small>Read the revision ↗</small></span></button></div>
 <div class="wake-reading" hidden></div>`);
 const strip=m.body.querySelector('.wake-strip'),page=m.body.querySelector('.wake-reading');
 if(!sound)strip.parentElement.classList.add('wake-static');
 strip.onclick=()=>{
  page.hidden=!page.hidden;strip.setAttribute('aria-expanded',String(!page.hidden));
  if(page.hidden)return;
  page.innerHTML=`<h3>Previous claim</h3><p>${esc(entry.previous)}</p><h3>Revision</h3><p>${esc(entry.revised)}</p>
    <h3>Recorded reason</h3><p>${esc(entry.reason)}</p>
    <small>Versions ${entry.from_version} → ${entry.to_version} · ${esc(entry.at)}</small>
    ${entry.evidence.map(e=>`<article><h3>Linked at revision · ${esc(e.stance)}</h3>${thirdSource({...e,availability:'snapshot'})}</article>`).join('')||'<p>No evidence linked to this revision.</p>'}
    ${index?'<button data-prior>← Earlier revision</button>':''}${index<c.revisions.length-1?'<button data-next>Later revision →</button>':''}`;
  page.tabIndex=-1;page.focus({preventScroll:true});page.scrollIntoView({block:'nearest'});
  page.querySelector('[data-prior]')?.addEventListener('click',()=>earlierStrip(m,c,index-1));
  page.querySelector('[data-next]')?.addEventListener('click',()=>earlierStrip(m,c,index+1));
 };
}
function revisionBook(origin){
 const s=origin.closest('#third-face')?thirdReading:null;
 const state=s?s.state:investigationState;
 const c=state?.claims.find(v=>v.id===(origin.dataset.rethink||origin.dataset.earlier));
 if(!c||c.archived||(!s&&investigationProject!==libraryFolder))return;
 if(s?.busy||s?.dirty&&origin.dataset.rethink)return;
 const m=bookOpen(origin,'The earlier sentence','');
 m.binding=!!(s?.binding||atmosphere.binding);
 if(origin.dataset.earlier)return earlierStrip(m,c);
 m.paint(`<form class="wake-reading"><h3>Saved claim</h3><p>${esc(c.text)}</p>
 <label>Revised wording<textarea required maxlength="2000" name="text" rows="3">${esc(c.text)}</textarea></label>
 <label>Why I changed it<textarea required maxlength="2000" name="reason" rows="2"></textarea></label>
 ${c.evidence.length?'<h3>Link evidence to this revision · optional</h3>':''}
 ${c.evidence.map(e=>`<label><input type="checkbox" name="evidence" value="${esc(e.id)}"> ${esc(e.stance)} · ${esc(e.record.title)} · ${esc(e.record.provenance?.locator||'No locator')}</label>`).join('')}
 <button>Save as revision</button><p role="alert"></p></form>`);
 m.body.querySelector('form').onsubmit=async ev=>{
  ev.preventDefault();if(!m.current()||m.busy)return;
  const form=ev.target,values=new FormData(form);
  m.busy=true;form.inert=true;
  try{
   const next=await api('/api/investigations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
    folder_id:m.id,revision:state.revision,claim_id:c.id,action:'revise_claim',text:values.get('text'),reason:values.get('reason'),evidence_ids:values.getAll('evidence')})});
   if(!m.current())return m.end();
   const revised=next.claims.find(v=>v.id===c.id);
   m.dirty=false;
   if(s){
    s.state=next;thirdShow(s,revised,false,s.evidence?.id);m.origin=s.body.querySelector('[data-earlier]');
    if(investigationProject===m.id&&investigationState?.revision===state.revision)investigationState=next;
   }else{
    investigationState=next;renderInvestigation();m.origin=document.querySelector('[data-earlier="'+CSS.escape(c.id)+'"]');
   }
   earlierStrip(m,revised);
  }catch(err){form.querySelector('[role=alert]').textContent=err.message;}
  finally{m.busy=false;form.inert=false;}
 };
}
document.addEventListener('click',ev=>{
 const origin=ev.target.closest('[data-rethink],[data-earlier]');
 if(origin)revisionBook(origin);
});

function serpentKin(rows,id){
 const here=rows.find(r=>r.id===id);
 if(!here)return [];
 return rows.filter(r=>r.id!==id&&(r.id===here.parent_report_id||r.parent_report_id===id))
  .map(r=>({report:r,parent:r.id===here.parent_report_id}));
}
function serpentHint(rows,id){
 return id&&serpentKin(rows,id).length?'<button class="at-text" data-serpent="'+esc(id)+'">⌁ Question lineage →</button>':'';
}
function serpentBook(origin){
 const id=origin.dataset.serpent,rows=scopeReports(),kin=serpentKin(rows,id);
 if(!kin.length||!atmosphere.binding)return;
 const side=parent=>kin.map(({report:r,parent:p},i)=>p===parent?`<button data-kin="${i}"><small>${p?'Earlier question':'Recorded refinement'}</small>${esc(r.topic||atmosphereTitle(r.id))}</button>`:'').join('');
 const thread=(upper,d)=>`<path class="wake-thread" pathLength="1" d="${d}" stroke="#e9c57c" stroke-width="2.4" fill="none"/>`;
 const head=(upper,path,curve,enabled)=>`<clipPath id="coil-${upper}"><path d="${path}"/></clipPath><g class="${enabled?'wake-'+upper:''}" ${enabled?'data-end="'+upper+'"':''}><use href="#wake-coil" clip-path="url(#coil-${upper})"/>${enabled?thread(upper,curve):''}</g>`;
 const m=bookOpen(origin,'The question behind the question',`<div class="wake-kin">
 <div class="wake-ink"><small>Selected question</small>${esc(rows.find(r=>r.id===id).topic)}${side(true)}</div>
 <svg viewBox="0 0 440 455" aria-hidden="true">
 <defs><g id="wake-coil"><use href="#lb-coil" transform="translate(100 28) scale(240 400)"/></g></defs>
 <clipPath id="wake-spine"><path d="M0 0H250V133H440V455H182V339H0Z"/></clipPath><g clip-path="url(#wake-spine)"><use href="#wake-coil"/></g>
 ${head('forward','M250 0H440V133H250Z','M305 64Q380 17 415 68T455 96',kin.some(k=>!k.parent))}
 ${head('back','M0 339H182V455H0Z','M142 380Q42 434 34 360T-8 341',kin.some(k=>k.parent))}
 </svg><div class="wake-ink">${side(false)}</div></div>
 <article hidden class="wake-reading"></article>`);
 const article=m.body.querySelector('article');
 let seq=0;
 m.body.onclick=async ev=>{
  const end=ev.target.closest('[data-end]');
  if(end){
   const choices=[...m.body.querySelectorAll('[data-kin]')].filter(el=>kin[+el.dataset.kin].parent===(end.dataset.end==='back'));
   if(choices.length===1)choices[0].click();
   else choices[0]?.focus();
   return;
  }
  const b=ev.target.closest('[data-kin]');
  if(!b)return;
  const report=kin[Number(b.dataset.kin)].report,n=++seq;
  article.hidden=false;article.textContent='Opening saved investigation…';
  try{
   const value=imported.get(report.id)||await api('/api/reports/'+encodeURIComponent(report.id));
   if(!m.current()||n!==seq||treeSeed!==id||m.leaving)return;
   article.innerHTML=`<button data-fold>← Back to lineage</button><h3>${esc(value.topic)}</h3><p>${esc(value.markdown||value.query)}</p>
   ${(value.sources||[]).map(source=>safeURL(source.url)?`<p><a target="_blank" rel="noopener noreferrer" href="${esc(safeURL(source.url))}">${esc(source.title||source.url)} ↗</a></p>`:'').join('')}`;
   const back=article.querySelector('button');back.onclick=()=>{article.hidden=true;b.focus();};
   back.focus({preventScroll:true});article.scrollIntoView({block:'start'});
  }catch(err){if(m.current()&&n===seq)article.textContent=err.message;}
 };
}
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-serpent]');if(b)serpentBook(b);});

// Winged Readers use only a real pair, in the existing comparison dialog.
function wakeReaders(dialog,b){
 const host=$('manuscript-folios');
 host.inert=false;
 dialog._closingPair=null;
 const active=atmosphere.binding&&manuscriptLens==='discernment'&&bindingPair(b);
 dialog.classList.toggle('wake-readers',!!active);
 dialog.classList.toggle('wake-still',bookMotionOff());
 dialog._pair=active?b:null;
 if(!active)return;
 const bird=mirror=>`<svg viewBox="0 0 450 255" aria-hidden="true">
 <defs><clipPath id="wing-${mirror}"><path d="M211 0H351V92L365 155L323 151L271 99L241 60Z"/></clipPath>
 <mask id="quill-${mirror}"><rect width="450" height="255" fill="white"/><rect width="450" height="255" clip-path="url(#wing-${mirror})"/></mask></defs>
 <g transform="${mirror?'translate(450 0) scale(-1 1)':''}"><g class="wake-incline">
 <g mask="url(#quill-${mirror})"><use href="#lb-reader" transform="scale(434 255)"/></g>
 <g class="wake-quill"><g clip-path="url(#wing-${mirror})"><use href="#lb-reader" transform="scale(434 255)"/></g>
 <path pathLength="1" class="wake-feather" d="M327 141Q305 100 251 36L232 8" stroke="#ffeb9a" stroke-width="5" fill="none"/></g>
 </g></g></svg>`;
 host.querySelector('.unfolded-folios').insertAdjacentHTML('beforebegin',`<div class="wake-pair">${bird(0)}${bird(1)}</div>`);
}
function returnReaders(dialog){
 if(!dialog?.open||!dialog._pair||bookMotionOff()||manuscriptLens!=='discernment')return false;
 const b=dialog._pair,host=$('manuscript-folios');
 if(host.inert)return true;
 const tracks=host.getAnimations({subtree:true}).filter(a=>a.animationName?.startsWith('wake-'));
 if(!tracks.length)return false;
 dialog.scrollTop=0;
 dialog._closingPair=tracks;host.inert=true;
 for(const a of tracks)a.reverse();
 Promise.allSettled(tracks.map(a=>a.finished)).then(()=>{
  if(dialog._closingPair!==tracks)return;
  dialog._closingPair=null;host.inert=false;
  if(dialog.open&&b===dialog._pair&&manuscriptLens==='discernment'&&manuscriptChosen()===b){
   dialog._pair=null;setManuscriptLens('discovery');
  }
 });
 return true;
}

// Recorded alternatives are explicit claim sets, never similarity scores.
function hydraMembers(group,claims){
 if(!group||!Array.isArray(group.claims)||!Array.isArray(group.wording)||group.claims.length<2||group.claims.length>5)return null;
 const members=group.claims.map(id=>claims.find(c=>c.id===id&&!c.archived));
 return members.every((c,i)=>c&&c.text===group.wording[i])?members:null;
}
function hydraHints(state,claims){
 if(claims.length<2)return '';
 return (state.explanations||[]).map(g=>hydraMembers(g,claims)?
  `<button data-council="${esc(g.id)}">Examine explanations · ${esc(g.observation)}<small>${g.claims.length} recorded alternatives</small></button>`:
  '<p>A recorded explanation changed or was archived. Record the group again to compare the current wording.</p>').join('')+
  '<details><summary>Record competing explanations</summary><form class="wake-reading" id="wake-observe"><label>One observation<textarea name="observation" required maxlength="2000"></textarea></label><p>Choose two to five saved claims that could explain it.</p>'+
  claims.map(c=>`<label><input type="checkbox" name="claims" value="${esc(c.id)}"> ${esc(c.text)}</label>`).join('')+
  '<button>Save explanations</button><p role="alert"></p></form></details>';
}
function hydraShared(members){
 const shared=[];
 members.forEach((c,i)=>c.evidence.forEach(e=>{
  const r=e.record,url=safeURL(r.url);
  const group=shared.find(v=>url&&url===v.url||r.id&&v.id===r.id&&v.report===r.report_id&&r.excerpt&&v.excerpt===r.excerpt);
  if(group){group.indices.add(i);group.links.push({index:i,e});}
  else shared.push({url,id:r.id,report:r.report_id,excerpt:r.excerpt,e,links:[{index:i,e}],indices:new Set([i])});
 }));
 return shared.filter(v=>v.indices.size>1);
}
// Coordinates on the original 440 × 293 plate. Each boundary runs from
// the margin between two heads to the collar. Split the paint only once.
const hydraCuts=[
 'M0 55H53L66 44L103 46Q125 50 136 81C150 104 147 144 195 164L199 157Q176 148 165 108Q160 58 143 0',
 'M0 98L36 95L55 84H89Q114 83 129 108C149 124 146 158 189 171L195 164L168 126L134 40L125 0',
 'M0 142L37 130L53 125L88 121Q111 117 132 141C151 163 160 173 182 178L189 171L156 134L121 78L118 0',
 'M0 184L37 175L69 165Q105 132 140 169Q161 184 177 181L183 177L155 153L118 106L112 0',
 'M0 230H80L129 194L144 193L152 177L119 140L119 0'
];
// Give an exact pair neighboring throats. Numbers always refer to the
// original claim order. A source used by three claims is never drawn as two.
function hydraArrangement(members,shared){
 const source=shared.findIndex(v=>v.indices.size===2);
 const pair=source<0?[]:[...shared[source].indices];
 return {source,pair,order:pair.concat(members.map((_,i)=>i).filter(i=>!pair.includes(i)))};
}
function hydraEase(t){
 t=Math.max(0,Math.min(1,t));
 return t*t*(3-2*t);
}
function hydraPose(i,time,paired){
 const rise=time-i*130,tilt=hydraEase((rise-360)/560);
 const lift=hydraEase((rise-150)/620);
 const crossing=paired&&i<2?hydraEase((time-1040-i*100)/1100):0;
 // A slight lead at the nape, followed by a turn at the jaw.
 const dx=[-13,-19,-15,-10,-6][i]*lift;
 const dy=[-42,-30,-10,-7,-4][i]*lift;
 const angle=[.15,.09,.055,.028,.04][i]*tilt;
 const x=dx+[-65,-32,0,0,0][i]*crossing;
 const y=dy+[43,-90,0,0,0][i]*crossing;
 const slope=angle+[-.03,-.25,0,0,0][i]*crossing;
 return {x,y,slope,dx,dy,angle,crossing,pulse:Math.sin(Math.PI*hydraEase(rise/900))};
}
// Source x, destination x, rise and local width along each painted spine.
// Leave the two ends rigid. The ivory throat crosses over the blue once.
const hydraSpines=[
 [[117,39,1,1],[130,71,-19,1],[144,102,-60,.60],[154,129,-76,.56],[161,149,-59,1.25],[169,163,-29,1.46],[181,180,-3,1],[198,198,0,1]],
 [[92,41,-120,1],[111,72,-124,1],[129,98,-97,1.28],[143,118,-57,1.5],[155,141,-18,1.57],[170,168,-2,1.12],[192,192,0,1]]
];
function hydraSpine(i,x){
 const points=hydraSpines[i];
 let k=1;
 while(k<points.length&&points[k][0]<x)k++;
 if(k>=points.length)return [x,0,1];
 const a=points[k-1],b=points[k],prev=points[k-2]||a,next=points[k+1]||b;
 const span=b[0]-a[0],t=(x-a[0])/span;
 return [1,2,3].map(j=>a[j]+hydraEase(t)*(b[j]-a[j])+span*t*(1-t)*(
  (1-t)*(b[j]-prev[j])/(b[0]-prev[0])-t*(next[j]-a[j])/(next[0]-a[0])));
}
function hydraRig(m,art,plan){
 const canvas=art.querySelector('canvas'),ctx=canvas.getContext('2d');
 const still=bookMotionOff(),img=new Image();
 const badges=art.querySelectorAll('[data-neck]'),mark=art.querySelector('.hydra-seal');
 const ratio=3, width=440*ratio, height=293*ratio;
 const path=cmd=>new Path2D(cmd+'H0Z');
 const body=document.createElement('canvas');body.width=width;body.height=height;
 const base=body.getContext('2d');
 base.scale(ratio,ratio);
 img.onload=()=>{
  if(!m.current()||m.leaving)return;
  base.drawImage(img,0,0,440,293);
  const skins=plan.order.map((_,i)=>{
   const layer=document.createElement('canvas');
   layer.width=205*ratio;layer.height=235*ratio;
   const brush=layer.getContext('2d'),cut=path(hydraCuts[i]);
   brush.scale(ratio,ratio);brush.clip(cut);brush.drawImage(body,0,0,440,293);
   base.save();base.clip(cut);base.clearRect(0,0,440,293);base.restore();
   return layer;
  });
  const clock=art.querySelector('.hydra-clock');
  if(!still)clock.classList.add('hydra-moving');
  const track=clock.getAnimations()[0];
  function paint(){
   if(!art.isConnected)return;
   const time=track?Math.max(0,Math.min(2600,track.currentTime||0)):2600;
   ctx.setTransform(ratio,0,0,ratio,94*ratio,104*ratio);
   ctx.clearRect(-94,-104,544,408);
   ctx.drawImage(body,0,0,440,293);
   skins.forEach((skin,i)=>{
    const pose=hydraPose(i,time,plan.source>=0);
    const hinge=[117,92,93,86,94][i],root=[198,192,185,178,148][i];
    const along=u=>{
     const f=hydraEase(u),bend=4*u*(1-u);
     const x=root+(hinge-root)*u;
     // Blend the two complete poses exactly once. The head already
     // interpolates its own position, so start with the uncrossed curve.
     const c=pose.crossing;
     const px=x+pose.dx*f;
     const py=pose.dy*f+pose.angle*(x-hinge)*u*u-9*pose.pulse*bend;
     if(!c)return [px,py,1];
     const [newX,dy,width]=hydraSpine(i,x);
     const center=i===0?40+(x-117)*1.61:70+(x-92)*1.04;
     return [px+(newX-px)*c,py+(dy-py)*c,1+c*(width-1),center];
    };
    // Map adjacent bands of the painted throat to the curved spine.
    // The shoulder stays fixed and the head moves as one piece.
    const band=(a,b,left,right)=>{
     const xx=(right[0]-left[0])/(b-a),yx=(right[1]-left[1])/(b-a);
     const scale=((left[2]||1)+(right[2]||1))/2;
     const mid=left[3]||0;
     ctx.save();ctx.transform(xx,yx,0,scale,left[0]-a*xx,left[1]-a*yx+mid*(1-scale));
     ctx.drawImage(skin,a*ratio,0,(b-a)*ratio,skin.height,a,0,b-a,skin.height/ratio);
     ctx.restore();
    };
    const n=pose.crossing?96:28,len=(root-hinge)/n;
    for(let k=0;k<n;k++){
     const a=root-(k+1)*len,b=root-k*len;
     band(a,b+.43,along((k+1)/n),along((k-.43/len)/n));
    }
    band(root,205,[root,0],[205,0]);
    band(0,hinge+.4,[pose.x,pose.y-hinge*pose.slope],[hinge+.4+pose.x,pose.y+.4*pose.slope]);
    const jaw=[53,27,28,23,36][i],mouth=[34,76,116,158,207][i];
    const mx=jaw+pose.x,my=mouth+pose.y+(jaw-hinge)*pose.slope;
    badges[i].setAttribute('transform','translate('+(mx-20)+' '+(my+(plan.source>=0&&i<2?(i===0?26:-22):-13))+')');
    badges[i].setAttribute('opacity',hydraEase((time-(plan.source>=0?1830:650)-i*45)/300));
   });
   if(mark){
    const lit=hydraEase((time-2110)/420);
    mark.style.opacity=lit;
    mark.style.pointerEvents=lit>.6?'auto':'none';
   }
   if(track&&track.playState==='running')requestAnimationFrame(paint);
  }
  paint();
  // The book reverses its CSS clocks when it folds, including mid-lift.
  if(track){
   const reverse=()=>{if(track.playState==='finished')requestAnimationFrame(paint);};
   m.d.addEventListener('cancel',reverse,true);
   m.d.querySelector('.wake-close').addEventListener('click',reverse,true);
   track.onfinish=paint;
  }
 };
 img.src=wakePaint('hydra');
}
function hydraBook(origin,s,group){
 const members=hydraMembers(group,s.state.claims);
 if(!members)return;
 const shared=hydraShared(members);
 const plan=hydraArrangement(members,shared),join=plan.source;
 const linked=join<0?'':plan.pair.map(i=>i+1).join(' & ');
 const m=bookOpen(origin,'Competing explanations',`<div class="wake-council">
 <div class="hydra-art">
 <canvas width="1632" height="1224" role="img" aria-label="Five-headed Hydra · ${members.length} active heads"></canvas>
 <span class="hydra-clock" aria-hidden="true"></span>
 <svg viewBox="-94 -104 544 408" aria-hidden="true">
 ${plan.order.map((i,j)=>`<g data-neck="${i}" opacity="0">
 <circle cx="53" cy="${join>=0&&j<2?(j===0?-19:18):8}" r="25" fill="transparent"/>
 <circle r="14" stroke="#69432c" stroke-width="1.6" fill="#eed490"/><text y="6" fill="#422214" font-size="19" text-anchor="middle">${i+1}</text></g>`).join('')}
 </svg>
 ${join<0?'':`<button class="hydra-seal" data-depend="${join}" aria-label="Open shared source for explanations ${linked}" title="Shared source · ${linked}">
 <svg viewBox="-32 -32 64 64" aria-hidden="true">
 <path d="M13 -10 Q21 -16 28 -29 M13 10 Q23 16 28 30" fill="none" stroke="#f6cd71" stroke-width="2.6"/>
 <circle r="24" fill="#602f26" stroke="#e9bd65" stroke-width="2"/>
 <circle r="20" stroke="#edcb87" fill="#182c27"/>
 <path d="M0 -8Q-6 -13 -14 -11V9Q-6 7 0 12Q6 7 14 9V-11Q6 -13 0 -8Z" fill="#ffebbc" stroke="#bc8637"/>
 <path d="M0 -8V12M-11 -5L-4 -3M-11 0L-4 2M11 -5L4 -3M11 0L4 2" stroke="#8c552a" fill="none" stroke-width="1.7"/>
 </svg></button>`}
 </div>
 <div class="hydra-words"><small>One observation</small><p>${esc(group.observation)}</p>
 ${members.map((c,i)=>`<button data-neck="${i}">${i+1} · ${esc(c.text)}</button>`).join('')}
 ${shared.map((v,i)=>`<button data-depend="${i}">Shared source · ${[...v.indices].map(n=>n+1).join(' & ')} · ${esc(v.e.record.title)}</button>`).join('')}
 </div></div><div class="wake-reading" tabindex="-1" hidden></div>`);
 hydraRig(m,m.body.querySelector('.hydra-art'),plan);
 const page=m.body.querySelector('.wake-reading');
 m.body.onclick=ev=>{
  const b=ev.target.closest('[data-neck],[data-depend]');if(!b||m.leaving||!m.current())return;
  page.hidden=false;
  if(b.hasAttribute('data-neck')){
   const c=members[+b.dataset.neck];
   page.innerHTML=`<h3>Explanation · ${esc(c.review?.verdict||'Unreviewed')}${c.review?.stale?' · needs review':''}</h3><p>${esc(c.text)}</p>`+
    (c.evidence.map(e=>`<article><h3>${esc(thirdStance[e.stance])}</h3>${thirdSource(e)}</article>`).join('')||'<p>No passage attached.</p>');
  }else{
   const source=shared[+b.dataset.depend];
   const passages=[];
   for(const link of source.links){
    const r=link.e.record;
    let saved=passages.find(p=>r.id&&p.e.record.id===r.id&&p.e.record.report_id===r.report_id&&
     p.e.record.excerpt===r.excerpt&&p.e.record.provenance?.locator===r.provenance?.locator&&
     p.e.locator_note===link.e.locator_note&&p.e.availability===link.e.availability);
    if(!saved){saved={e:link.e,uses:[]};passages.push(saved);}
    saved.uses.push(link);
   }
   page.innerHTML='<h3>Shared dependence · '+[...source.indices].map(i=>i+1).join(' & ')+'</h3>'+
    '<p>The braid shows a shared source. It implies neither agreement nor equal credibility and does not indicate a citation loop.</p>'+
    passages.map(p=>'<article>'+p.uses.map(({index:i,e})=>
     `<h3>Explanation ${i+1} · ${esc(thirdStance[e.stance])}</h3><p>${esc(members[i].text)}</p>`
    ).join('')+thirdSource(p.e)+'</article>').join('');
  }
  page.focus({preventScroll:true});page.scrollIntoView({block:'start'});
 };
}
document.addEventListener('click',ev=>{
 const b=ev.target.closest('[data-council]'),s=thirdReading;
 if(b&&s&&thirdCurrent(s))hydraBook(b,s,s.state.explanations.find(g=>g.id===b.dataset.council));
});
document.addEventListener('submit',async ev=>{
 const f=ev.target,s=thirdReading;
 if(f.id!=='wake-observe'||!s||!thirdCurrent(s)||s.busy)return;
 ev.preventDefault();
 const data=new FormData(f);
 s.busy=true;f.inert=true;
 try{
  const state=await api('/api/investigations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({folder_id:s.folder,revision:s.state.revision,action:'explanations',observation:data.get('observation'),claims:data.getAll('claims')})});
  if(!thirdCurrent(s))return;
  if(investigationProject===s.folder&&investigationState?.revision===s.state.revision)investigationState=state;
  s.state=state;s.dirty=false;thirdList(s);
 }catch(err){f.querySelector('[role=alert]').textContent=err.message;}
 finally{f.inert=false;s.busy=false;}
},true);
