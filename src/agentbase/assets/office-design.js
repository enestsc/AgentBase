/* Run on a page you control. Only aggregate counts leave the function. No network or storage. */
function agentBaseDesignCheck() {
  "use strict";
  const issues={};
  const check=(name,failed)=>{if(failed)issues[name]=(issues[name]||0)+1};
  const root=document.documentElement;
  check("overflow",root.scrollWidth>root.clientWidth+1);
  check("language",!root.lang.trim());
  check("heading",!document.querySelector("h1"));
  const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
  const controls="button,a[href],input:not([type=hidden]),textarea,select,[role=button]";
  const ids=new Set();
  for(const element of document.querySelectorAll("[id]")){
    if(!element.id)continue;
    check("duplicate",ids.has(element.id));ids.add(element.id);
  }
  let count=0;
  for(const el of document.querySelectorAll(controls+",img")){
    if(el.closest("[hidden],dialog:not([open]),[inert],#insights"))continue;
    const r=el.getBoundingClientRect(),cs=getComputedStyle(el);
    if(!r.width||!r.height||cs.visibility==="hidden"||cs.display==="none")continue;
    if(el.tagName==="IMG"){
      check("alt",!el.hasAttribute("alt"));
      check("broken",el.complete&&el.currentSrc&&!el.naturalWidth);
      continue;
    }
    count++;
    const label=el.getAttribute("aria-label")?.trim()||el.getAttribute("aria-labelledby")?.split(/\s+/)
      .some(id=>document.getElementById(id)?.textContent.trim())||el.labels?.length||el.textContent.trim()||
      el.title||el.querySelector("img[alt]:not([alt=''])")||el.matches("input[type=submit],input[type=reset]");
    check("label",!label);
    check("target",Math.min(r.width,r.height)<23.9);
    check("order",el.tabIndex>0);
  }
  if(reduced&&document.getAnimations){
    for(const a of document.getAnimations())check("motion",a.playState==="running"&&a.effect?.getTiming().iterations===Infinity);
  }
  return {schema:1,width:innerWidth,height:innerHeight,reduced,controls:count,issues};
}
