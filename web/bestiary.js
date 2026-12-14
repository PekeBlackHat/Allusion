// Each joint reuses the original paint through its own SVG clip and pivot.
const YALE_RIG = `{{YALE_RIG}}`;
function yaleRigMarkup(paint,id){return YALE_RIG.replaceAll('@ID@',id).replaceAll('@PAINT@',esc(paint));}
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
