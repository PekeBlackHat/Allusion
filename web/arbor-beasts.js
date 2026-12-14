// The same clipped-paint articulation used by Yale. Original scans
// are preserved separately; the paintings are transparent adaptations.
const ARBOR_RIGS={amphisbaena:`{{AMPHISBAENA_RIG}}`,parandrus:`{{PARANDRUS_RIG}}`,basilisk:`{{BASILISK_RIG}}`,panther:`{{PANTHER_RIG}}`,
 manticore:`{{MANTICORE_RIG}}`,hydra:`{{HYDRA_RIG}}`};
let arborPaintId=0;
function arborRig(name){
 const paint=$(name==='panther'?'workspace-panther':'arbor-'+name)?.content?.querySelector('img')?.getAttribute('src');
 if(!paint||!ARBOR_RIGS[name])return '';
 return ARBOR_RIGS[name].replaceAll('@ID@','arbor-'+(++arborPaintId)).replaceAll('@PAINT@',esc(paint));
}
function arborBeast(name){
 const rig=arborRig(name);
 if(!rig)return '';
 return `<span class="arbor-beast arbor-${name}" aria-hidden="true">${rig}</span>`;
}
function initArborBeasts(){
 document.addEventListener('pointerover',e=>{const beast=e.target.closest?.('.arbor-beast');if(beast&&!beast.contains(e.relatedTarget))moveYale(beast,'wake');});
 document.addEventListener('animationend',e=>{if(e.animationName==='arbor-incline')e.target.closest('.arbor-beast')?.removeAttribute('data-gesture');});
}
