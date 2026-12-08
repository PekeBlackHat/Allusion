// Each joint reuses the original paint through its own SVG clip and pivot.
const YALE_RIG = `{{YALE_RIG}}`;
const GRIFFIN_RIG = `{{GRIFFIN_RIG}}`;
function yaleRigMarkup(paint,id){return YALE_RIG.replaceAll('@ID@',id).replaceAll('@PAINT@',esc(paint));}
function griffinRigMarkup(paint,id){return GRIFFIN_RIG.replaceAll('@ID@',id).replaceAll('@PAINT@',esc(paint));}
const griffinMotions=new WeakMap();
function moveGriffin(element){
  if(!element)return;
  const previous=griffinMotions.get(element);
  if(previous)cancelAnimationFrame(previous);
  element.removeAttribute('data-griffin-gesture');
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  griffinMotions.set(element,requestAnimationFrame(()=>{
    griffinMotions.set(element,requestAnimationFrame(()=>{
      element.dataset.griffinGesture='wake';griffinMotions.delete(element);
    }));
  }));
}
function initGriffin(){
  const griffin=$('dispatch-beast'),companion=document.querySelector('.dispatch-companion');
  const paint=griffin.querySelector('img').src;
  griffin.innerHTML=griffinRigMarkup(paint,'griffin-hero');
  companion.innerHTML=griffinRigMarkup(paint,'griffin-report');
  griffin.addEventListener('click',()=>moveGriffin(griffin));
  $('prompt').addEventListener('focus',()=>{if(!busy&&researchMode==='news')moveGriffin(griffin);});
  const beasts=[griffin,companion],visible=new WeakMap();
  const update=()=>beasts.forEach(el=>el.classList.toggle('griffin-paused',document.hidden||!visible.get(el)));
  beasts.forEach(el=>{
    visible.set(el,false);
    el.addEventListener('animationend',e=>{if(e.animationName==='griffin-look')el.removeAttribute('data-griffin-gesture');});
  });
  const observer=new IntersectionObserver(items=>{items.forEach(item=>visible.set(item.target,item.isIntersecting));update();});
  beasts.forEach(el=>observer.observe(el));document.addEventListener('visibilitychange',update);update();
}
const yaleMotions=new WeakMap();
function moveYale(element,gesture){
  if(!element)return;
  const previous=yaleMotions.get(element);
  if(previous)cancelAnimationFrame(previous);
  element.removeAttribute('data-gesture');
  if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const frame=requestAnimationFrame(()=>{
    yaleMotions.set(element,requestAnimationFrame(()=>{
      element.dataset.gesture=gesture;
      yaleMotions.delete(element);
    }));
  });
  yaleMotions.set(element,frame);
}
function yaleResearchState(working){
  if(researchMode==='news'){if(working)moveGriffin($('dispatch-beast'));return;}
  if(working)moveYale($('yale-beast'),'listening');
  else{
    const yale=$('yale-beast');
    const pending=yaleMotions.get(yale);
    if(pending)cancelAnimationFrame(pending);
    yaleMotions.delete(yale);
    yale.removeAttribute('data-gesture');
  }
}
function animateResearchArrival(){
  if(activeReport?.mode==='news'){animateDispatchArrival();return;}
  moveYale($('research-companion'),'discovery');
}
function initYale(){
  const yale=$('yale-beast'),companion=$('research-companion');
  const paint=yale.querySelector('img').src;
  yale.innerHTML=yaleRigMarkup(paint,'yale-hero');
  companion.innerHTML=yaleRigMarkup(paint,'yale-report');
  yale.addEventListener('click',()=>moveYale(yale,'wake'));
  $('prompt').addEventListener('focus',()=>{
    if(!busy&&researchMode==='research')moveYale(yale,'wake');
  });
  const beasts=[yale,companion],visible=new WeakMap();
  const update=()=>beasts.forEach(el=>el.classList.toggle('yale-paused',document.hidden||!visible.get(el)));
  beasts.forEach(el=>{
    el.addEventListener('animationend',event=>{
      if(event.animationName==='yale-look')el.removeAttribute('data-gesture');
    });
    visible.set(el,false);
  });
  const observer=new IntersectionObserver(items=>{
    items.forEach(item=>visible.set(item.target,item.isIntersecting));update();
  });
  beasts.forEach(el=>observer.observe(el));
  document.addEventListener('visibilitychange',update);
  update();
}
