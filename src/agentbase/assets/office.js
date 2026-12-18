"use strict";
const $ = id => document.getElementById(id);
const stage = $("scene"), c = stage.getContext("2d");
const colors = ["#66f4cf","#ffb364","#da93ff","#83c9ff","#ffa6ba","#c8e680","#ffdf79","#8ba4ff"];
let floor=OfficeModel.room([],null,480);
let palette=new Map();
const agentColor=a=>colors[palette.get(key(a))];
const statuses = {working:"Çalışıyor",blocked:"Engellendi",review:"İncelemede",done:"Tamamlandı",
  idle:"Bekliyor",stopped:"Oturum durdu",pending:"Sırada",running:"Üstlenildi",ready:"Hazır",
  failed:"Başarısız",completed:"Tamamlandı",unknown:"Durum bilinmiyor"};
const key = OfficeModel.key;
const time = t => new Date(t*1000).toLocaleTimeString("tr-TR",{hour12:false});
const recentTime = t => new Date(t*1000).toDateString()===new Date(data.at*1000).toDateString()?time(t):"Dün "+time(t).slice(0,5);
const provider = a => a.source==="catalog" ? "Rol" : a.provider === "codex" ? "Codex" : "Claude";
const origin = a => a.source==="recent"?provider(a)+" · "+a.projectName:a.source==="native"?"Codex oturumu":a.source === "hook" ? "Oturum bildirimi" : "Elle bildirim";
const titles = {
  "architect":"Mimar","task-planner":"Görev planlama","codebase-explorer":"Kod keşfi",
  "frontend-engineer":"Arayüz","backend-engineer":"Sunucu","database-engineer":"Veritabanı",
  "ai-ml-engineer":"Yapay zekâ","devops-engineer":"DevOps","integration-engineer":"Entegrasyon",
  "qa-test-engineer":"Kalite ve test","code-reviewer":"Kod inceleme","design-reviewer":"Görsel inceleme",
  "security-reviewer":"Güvenlik","security-test-engineer":"Güvenlik testi","security-verifier":"Güvenlik onayı",
  "debugger":"Hata ayıklama","context-keeper":"Bellek","documentation-engineer":"Belgeleme",
  "architecture-visualizer":"Mimari çizim","Orchestrator":"Şef ajan"
};
const title = a => {const role=a.role.replace(/^agentbase-/,"");return titles[role]||role};
const nativeStatus={working:"Tur başladı",done:"Tur bitti",stopped:"Tur durdu",idle:"Yeni mesaj bekliyor",unknown:"Tur bilgisi yok"};
const summary = a => a.source==="recent" ? a.task||a.sessionName||(a.primary?"Ana oturum":"Alt ajan") :
  a.source==="native" ? a.task||nativeStatus[a.state] :
  a.source !== "hook" ? a.task : a.state==="stopped" ? "Oturum sona erdi" : "Görev ayrıntısı paylaşılmadı";
const shortId = a => a.id.length>12 ? a.id.slice(0,10)+"…" : a.id;
const active = a => OfficeModel.active(a,online);
const status = a => a.source==="catalog" ? a.access==="read"?"Salt okuma":"Kapsam içi yazma" :
  !online ? "Son kayıt" : a.stale ? "Sinyal eski" : a.source==="hook"&&a.state==="working" ? "Başladı" :
  a.source==="recent"&&a.provider==="claude"&&a.state==="working"?"Son etkinlik":
  ["native","recent"].includes(a.source)&&a.state==="done"?"Tur bitti":statuses[a.state];
const tone = a => a.source==="catalog"?"role":active(a)?"live":
  a.stale||["unknown","blocked","review"].includes(a.state)?"wait":"done";
let data, selected, online=false, team=[], tab="events", signature="";
let paused = matchMedia("(prefers-reduced-motion: reduce)").matches;
function box(x,y,w,h,color,ctx=c) {
  ctx.fillStyle=color; ctx.fillRect(Math.floor(x),Math.floor(y),w,h);
}
function bot(ctx,x,y,color,eyes,bob=0) {
  const b=(dx,dy,w,h,col)=>box(x+dx,y+dy+bob,w,h,col,ctx);
  const ink="#10112b";
  b(-10,7,20,11,ink);b(-8,9,16,7,color);b(-5,9,10,5,"#565887");
  b(-1,-16,2,6,ink);b(-2,-17,4,4,color);
  b(-13,-8,26,15,ink);b(-10,-11,20,21,ink);b(-15,-4,30,8,ink);
  b(-13,-2,26,5,color);b(-11,-7,22,13,color);b(-9,-9,18,17,color);
  b(-8,-9,14,2,"#ffffffa6");b(-9,-5,18,10,ink);b(-7,-6,14,12,ink);
  b(-7,-4,13,2,"#2d3458");b(-6,0,3,eyes,color);b(3,0,3,eyes,color);
  b(-2,3,4,1,"#8296b8");b(-9,6,18,2,"#19164744");
}
function plant(x,y,n){
  box(x-13,y-3,26,5,"#1717337d"); box(x-7,y-14,14,14,"#803e50");box(x-6,y-12,10,11,"#dc805d");
  box(x-9,y-16,18,5,"#ffb075");box(x-1,y-16-n,2,n,"#247676");
  for(let j=0;j<6;j++){
    let d=j%2?1:-1, yy=y-20-j*3;
    box(x+(d<0?-9:1),yy,9,4,"#237074");
    box(x+(d<0?-12:5),yy-5,8,7,j%3?"#35ac89":"#62e7a8");
    box(x+(d<0?-11:6),yy-6,5,2,"#92efae");
  }
}
function room(t){
  box(0,0,480,floor.height,"#343254");
  // Backlit window and a layered evening skyline.
  const sky=c.createLinearGradient(0,0,0,80);
  sky.addColorStop(0,day?"#62abde":"#383782");sky.addColorStop(.53,day?"#9de7f8":"#ac65aa");sky.addColorStop(1,day?"#ffe9bf":"#ffad7e");
  box(58,0,364,79,sky);
  if(!day)for(let i=0;i<43;i++){
    const x=59+(i*127)%360,y=(i*i*7)%51;
    box(x,y,i%4?1:2,1,"#fff3db");
    if((t+i*5)%53<3){box(x-1,y,3,1,"#fff");box(x,y-1,1,3,"#fff")}
  }
  const glow=c.createRadialGradient(364,21,7,364,21,27);
  glow.addColorStop(0,"#ffd68e88");glow.addColorStop(1,"#ffc69100");box(337,0,54,49,glow);
  for(let i=0;i<18;i++){const w=Math.round(Math.sqrt(81-(i-9)**2));box(364-w,13+i,2*w,1,day?"#fffacd":"#ffdf9f")}
  for(let i=0;i<7;i++){
    const x=75+(i*57+Math.floor(t/16))%310,y=14+(i*31)%30;
    box(x,y,15+i*2,2,day?"#ffffffab":"#ffb7bc66");
    if(day){box(x+6,y-3,8,3,"#ffffff93");box(x+11,y-1,6,2,"#ffffffab")}
  }
  for(let j=0;j<2;j++)for(let i=0;i<24;i++){
    const x=58+i*15+j*6,y=31+j*10+(i*41+j*31)%27;
    box(x,y,15,80-y,day?(j?"#507395":"#78a0bf"):(j?"#373365":"#71518c"));
    if(i%4===1){box(x+7,y-10,1,10,"#484078");box(x+7,y-10,1,2,"#ff9788")}
    for(let k=0;k<3;k++)for(let p=y+3;p<76;p+=6)
      if((p+i*k)%3!==1)box(x+2+k*4,p,2,3,(k+i+p)%5?"#f5a9a0":"#91cbff");
  }
  // Commuter train behind the window mullions.
  c.save();c.beginPath();c.rect(58,0,364,76);c.clip();
  box(58,68,364,4,"#242344");
  for(let i=0;i<4;i++){
    const x=54+(t*2)%740-32*i;
    box(x,61,31,7,"#ae7597");box(x+1,60,29,1,"#ffcfad");box(x,66,31,1,"#874976");
    for(let k=0;k<6;k++)box(x+2+k*5,62,3,3,k%2?"#ffcf92":"#ffedac");
    if(!i)box(x+29,64,3,2,"#fff7ca");
  }
  c.restore();
  for(let x=58;x<=418;x+=60){box(x,0,5,80,"#1c1e42");box(x,0,1,80,"#676194")}
  box(58,75,365,5,"#af8cb2");box(0,80,480,6,"#1a1a36");
  box(0,86,480,floor.height-86,day?"#8d788d":"#51476b");
  for(let y=87;y<floor.height;y+=13){
    box(0,y,480,1,"#383552");box(0,y+1,480,1,"#66567d");
    for(let x=(y*7)%51;x<480;x+=54){box(x,y,1,13,"#413d62");box(x+4,y+7,15,1,"#5b5176")}
  }
  for(let x=66;x<415;x+=60){
    for(let j=0;j<54;j++)box(x-Math.floor(j/2),86+j,52,1,day?"#ffd39f32":"#ffb6b016");
  }
  for(const x of [5,427]){
    box(x,8,48,72,"#1c1d39");
    for(let i=0;i<3;i++){
      for(let j=0;j<7;j++) {
        const h=7+(i*3+j*7)%10;
        box(x+4+6*j,29+22*i-h,5,h,["#927ac4","#dd846d","#7f93cd","#52b4b1"][((i+x)*5+j)%4]);
        box(x+4+6*j,25+22*i,4,1,"#ffffff80");
      }
      box(x,29+22*i,48,3,"#9d6b77");
    }
  }
  // Neon sign, pendant lights and lounge details.
  for(const x of [92,389]){
    box(x,0,2,21,"#171837");box(x-5,19,12,4,"#30365a");box(x-9,22,20,5,"#182448");
    box(x-7,27,16,3,"#ffce83");box(x-3,30,8,2,"#fff4aa");
    const g=c.createRadialGradient(x,29,1,x,29,27);g.addColorStop(0,"#ffda7b80");g.addColorStop(1,"#ffb43900");box(x-28,8,56,50,g);
  }
  for(const x of [28,452]){plant(x,113,26);plant(x,floor.height-39,23)}
  if(floor.columns===2){
  box(207,91,66,21,"#32263f");box(210,88,60,20,"#93616e");box(212,89,56,7,"#cc8880");
  for(let i=0;i<3;i++)box(214+i*18,98,15,8,"#6d465c");
  plant(225,93,18);box(247,70,14,20,"#1a243b");box(249,72,10,8,"#88dacd");box(252,85,5,4,"#f8d5a0");
  }
  const rug=floor.height-34;
  box(213,rug-9,54,18,"#31304e");box(215,rug-11,50,19,"#a96f80");box(218,rug-9,44,15,"#70496d");
  for(let j=0;j<8;j++)for(const x of [211,265])box(x,rug-9+j*2,4,1,"#ffc583");
  for(let i=0;i<floor.positions.length;i++){
    const [x,y]=floor.positions[i];
    c.save();c.translate(x,y);c.scale(floor.scale,floor.scale);desk(i,t);c.restore();
  }
  // A sleepy ginger cat on the walkway.
  c.save();c.translate(0,floor.height-284);
  box(222,251,34,5,"#29234688");box(228,242,22,10,"#e58659");box(226,239,14,12,"#ffc277");
  box(226,236,3,5,"#f58b5f");box(237,236,3,5,"#f58b5f");box(228,244,3,1,"#643d4a");box(235,244,3,1,"#643d4a");
  box(230,248,17,4,"#ffe6bc");box(246,246,9,4,"#e58659");box(253,243+(t%18<9?0:2),3,6,"#ffa964");c.restore();
}
function desk(i,t){
  const x=0,y=0,a=team[i], selectedHere=a&&key(a)===selected;
  const color=a?agentColor(a):"#8186a5",busy=a&&active(a);
  const b=(dx,dy,w,h,col)=>box(x+dx,y+dy,w,h,col);
  b(-83,-1,166,57,selectedHere?color:"#302b4d");b(-81,1,162,53,selectedHere?"#285062":"#383554");
  b(-78,4,156,47,"#22224255");
  b(-63,11,126,31,"#1a1935");b(-60,16,7,31,"#161b36");b(53,16,7,31,"#161b36");
  b(-66,8,132,25,"#311f3e");b(-65,8,130,20,"#af6e65");b(-65,9,130,3,"#ffc193");
  b(-65,26,130,4,"#744255");b(-65,26,130,1,"#f39575");
  b(-55,19,24,2,"#583f57");b(-52,9,18,10,"#242140");b(-46,3,6,13,"#444164");
  b(-61,-11,37,24,"#181935");b(-59,-9,33,18,"#3f486b");b(-57,-8,29,15,"#182844");
  for(let j=0;j<4;j++)b(-55,-6+j*3,5+(j*7+(busy?t:6))%20,1,j%2?color:"#b49feb");
  b(-22,-6,44,27,"#1a1d3a");b(-19,-4,38,19,"#464568");
  if(a)bot(c,x,y-1,color,(t+i*7)%48===0?1:3,busy&&t%6<3?-1:0);
  if(a&&busy){
    b(-60,-10,35,1,color);b(-59,9,33,1,color);
    b(18,13,9,4,"#161834");b(19,14,6,1,t%8<5?color:"#686491");
  }
  b(-18,15,36,9,"#2d2746");b(-16,16,32,6,"#71678c");
  for(let k=0;k<8;k++)b(-15+k*4,17,2,3,"#b7b5d4");
  if(a){b(-15,12+(busy?t%3:0),8,5,color);b(7,12+(busy?(t+1)%3:0),8,5,color)}
  b(38,10,13,10,"#613e50");b(40,8,9,10,"#efdbb2");b(48,10,4,5,"#efdbb2");b(41,8,7,2,"#713d45");
  b(29,19,16,4,"#ddd0bb");
  if(a){
    if(a.id==="chief"||a.role==="Orchestrator"){
      b(-8,-13,16,4,"#f2a74d");b(-8,-16,3,5,"#ffda77");b(-1,-17,3,6,"#ffda77");b(5,-16,3,5,"#ffda77");
    }else{
      b(-15,-5,5,8,"#282443");b(10,-5,5,8,"#282443");
      b(-14,-4,3,6,color);b(11,-4,3,6,color);b(6,4,7,1,"#c9ddf8");
    }
    if(selectedHere){let d=busy?t%8<4?1:0:0;b(-5,-29+d,10,3,color);b(-3,-26+d,6,2,color);b(-1,-24+d,2,2,color)}
    if(a.state==="done"){b(27,-7,12,12,"#12283e");b(29,-2,2,2,"#76ffd0");b(31,0,2,2,"#76ffd0");for(let n=0;n<3;n++)b(33+n,-2-n,2,2,"#76ffd0")}
  }
}
function element(tag,txt,cls){
  const el=document.createElement(tag);if(txt!=null)el.textContent=txt;if(cls)el.className=cls;return el;
}
const defaultInfo=$("info").textContent;
let sessions=[],members=[],view={},folded=new Set(),pageState;
const mobile=matchMedia("(max-width: 840px)");
const world=stage.closest(".world");
const groupOf=a=>sessions.find(s=>s.rows.includes(a));
const providerName=id=>id==="codex"?"Codex":"Claude";
const sessionTitle=s=>s.name==="Oturum"?"Oturum · "+recentTime(s.last):s.name;
const memberName=a=>a.role==="Subagent"?"Alt ajan "+(groupOf(a)?.rows.filter(b=>!b.primary).indexOf(a)+1):title(a);
const deskName=a=>a.projectId&&a.primary?sessionTitle(groupOf(a)):memberName(a);
function button(label,cls,action,pressed){
  const b=element("button",null,cls);
  b.append(element("span",label));b.title=label;b.onclick=action;
  if(pressed!==undefined)b.setAttribute("aria-pressed",pressed);
  return b;
}
function panel(open){
  document.body.classList.toggle("closed",!open);
  $("toggle").setAttribute("aria-expanded",open);
  $("panel").inert=!open;
  $("veil").hidden=!mobile.matches||!open;
  $("office").inert=mobile.matches&&open;
  if(!open&&$("panel").contains(document.activeElement))$("toggle").focus();
}
mobile.onchange=()=>panel(!mobile.matches);
panel(!mobile.matches);
$("toggle").onclick=()=>{panel($("panel").inert);if(!$("panel").inert)$("query").focus()};
$("veil").onclick=$("closePanel").onclick=()=>panel(false);
$("browse").onclick=()=>{panel(true);$("query").focus()};
function navigate(next={},agent){
  view=next;selected=agent?key(agent):undefined;
  if(mobile.matches)panel(false);
  render();
}
$("reset").onclick=()=>{$("query").value="";navigate()};
function selectSession(s,a){
  folded.delete(s.projectId);folded.delete(s.projectId+s.provider);
  navigate({project:s.projectId,provider:s.provider,session:s.identity},a);
}
function choose(a){
  if(!a)return;
  selected=key(a);
  render();
}
function renderTree(){
  const tree=$("tree"),scroll=tree.scrollTop;
  const query=$("query").value;
  const prev=tree.contains(document.activeElement)?document.activeElement.dataset.ref:null;
  tree.replaceChildren();
  const add=(b,id)=>{b.dataset.ref=id;tree.append(b)};
  const main=button(data.hub?"Tüm projeler":"Tüm ajanlar","all",()=>{$("query").value="";navigate()},!view.project&&!view.session);
  main.append(element("b",online?dataRows().filter(active).length:"–"));add(main,"all");
  const results=OfficeModel.search(sessions.map(s=>({s,label:[s.project,providerName(s.provider),sessionTitle(s),...s.rows.map(memberName)].join(" ")})),query).map(r=>r.s);
  function branch(label,cls,id,onClick,chosen,subset){
    const row=element("div",null,"branch "+cls);
    const closed=folded.has(id)&&!query;
    const toggle=button(closed?"›":"⌄","fold",()=>{
      if(closed)folded.delete(id);else folded.add(id);
      renderTree();
    });
    toggle.setAttribute("aria-expanded",!closed);toggle.setAttribute("aria-label",label+" grubunu "+(closed?"aç":"kapat"));
    toggle.dataset.ref="fold"+id;toggle.disabled=!!query;
    const b=button(label,"group",onClick,chosen);b.dataset.ref="group"+id;
    const count=subset.reduce((n,s)=>n+s.count,0);
    if(count&&online)b.append(element("b",count+" etkin"));
    b.append(element("small",subset.length+" oturum"));
    row.append(toggle,b);tree.append(row);return !closed;
  }
  const projects=[...new Map(results.map(s=>[s.projectId,s.project])).entries()];
  for(const [pid,project] of projects.sort((a,b)=>(a[1]||"").localeCompare(b[1]||"","tr"))){
    const subset=results.filter(s=>s.projectId===pid);
    if(data.hub&&!branch(project,"folder",pid,()=>navigate({project:pid}),view.project===pid&&!view.provider,subset))continue;
    for(const source of ["codex","claude"]){
      const items=subset.filter(s=>s.provider===source);
      if(!items.length)continue;
      if(!branch(providerName(source),source,pid+source,()=>navigate({project:pid,provider:source}),view.project===pid&&view.provider===source&&!view.session,items))continue;
      for(const s of items){
        const current=view.session===s.identity;
        const name=data.hub?sessionTitle(s):s.rows[0].task||title(s.rows[0]);
        const b=button(name,"chat",()=>selectSession(s),current);
        b.dataset.tone=s.count&&online?"live":"done";
        const children=s.rows.filter(a=>a.primary===false).length;
        const stamp=children?children+" alt":time(s.last).slice(0,5);
        b.append(element("small",stamp));b.title=name+" · "+s.rows.length+" ajan · "+recentTime(s.last);
        add(b,s.identity);
        if(current||s.rows.length>1&&s.count&&(!view.session||query)){
          for(const a of s.rows){
            const agent=button(memberName(a),"worker",()=>selectSession(s,a),selected===key(a));
            agent.dataset.tone=tone(a);agent.append(element("small",status(a)));add(agent,key(a));
          }
        }
      }
    }
  }
  if(!results.length)tree.append(element("p",query?"Eşleşme yok":"Henüz oturum yok","empty"));
  tree.scrollTop=scroll;
  if(prev)[...tree.querySelectorAll("button")].find(b=>b.dataset.ref===prev)?.focus({preventScroll:true});
  const notices=[];
  for(const [id,p] of Object.entries(data.hub||{})){
    const name=providerName(id);
    if(!p.ready)notices.push(name+" okunamadı");
    if(p.truncated)notices.push(name+" · son 200 kayıt");
    if(p.skipped)notices.push(name+" · "+p.skipped+" okunamadı");
  }
  $("coverage").textContent=notices.join(" · ")||"Yeşil nokta etkin ajanı gösterir";
}
function renderRecent(){
  const list=$("recentList"),focused=document.activeElement.dataset.ref;
  list.replaceChildren();
  for(const s of sessions.slice(0,6)){
    const b=button(sessionTitle(s),"recent",()=>selectSession(s),view.session===s.identity);
    b.dataset.ref="recent"+s.identity;
    b.dataset.tone=s.count&&online?"live":"done";
    b.append(element("small",[s.project,providerName(s.provider),recentTime(s.last)].filter(Boolean).join(" · ")));
    list.append(b);
    if(focused===b.dataset.ref)b.focus({preventScroll:true});
  }
}
$("query").oninput=()=>{if(data)renderTree()};
$("query").onkeydown=e=>{if(e.key==="Enter")$("tree").querySelector(".chat")?.click()};
function fitFloor(){
  const width=world.clientWidth,height=world.clientHeight;
  if(!width||!height)return;
  pageState=OfficeModel.desks(members,width,height,selected);
  team=pageState.rows;
  floor=OfficeModel.room(team,selected,width);
  const canvasWidth=Math.min(width,height*540/floor.height);
  const canvasHeight=Math.min(height,canvasWidth*floor.height/416);
  stage.parentElement.style.width=canvasWidth+"px";
  stage.parentElement.style.height=canvasHeight+"px";
  const ratio=1/floor.scale;
  stage.width=Math.round(480*ratio);stage.height=Math.round(floor.height*ratio);
  c.setTransform(ratio,0,0,stage.height/floor.height,0,0);
  const names=$("names"),last=document.activeElement.closest(".tag")?.dataset.key;
  names.replaceChildren();
  team.forEach((a,i)=>{
    const [x,y]=floor.positions[i];
    const b=button(deskName(a),"tag",()=>choose(a),key(a)===selected);
    b.dataset.tone=tone(a);b.dataset.key=key(a);
    b.title=[origin(a),deskName(a),memberName(a),status(a)].join(" · ");
    b.setAttribute("aria-label",b.title);
    b.style.width=76/floor.columns+"%";
    b.style.left=x/480*100+"%";b.style.top=(y+42*floor.scale)/floor.height*100+"%";
    names.append(b);
    if(key(a)===last)b.focus({preventScroll:true});
  });
  const {start,limit}=pageState;
  $("pager").hidden=members.length<=limit;
  $("prev").disabled=start===0;$("next").disabled=start+limit>=members.length;
  $("page").textContent=(start+1)+"–"+(start+team.length)+" / "+members.length;
  room(frame);
}
new ResizeObserver(()=>{if(data)fitFloor()}).observe(world);
$("prev").onclick=()=>choose(members[pageState.start-pageState.limit]);
$("next").onclick=()=>choose(members[pageState.start+pageState.limit]);
function renderCrew(){
  const list=$("crew"),scroll=list.scrollLeft,last=document.activeElement.closest(".card")?.dataset.key;
  list.replaceChildren();
  for(const a of members){
    const b=button(a.projectName||provider(a),"card",()=>choose(a),selected===key(a));
    b.dataset.key=key(a);b.dataset.tone=tone(a);
    const icon=element("canvas");icon.width=icon.height=44;bot(icon.getContext("2d"),22,22,agentColor(a),3);
    b.prepend(icon);b.append(element("small",provider(a)+" · "+memberName(a)));
    b.title=deskName(a)+" · "+status(a);list.append(b);
    if(key(a)===last)b.focus({preventScroll:true});
  }
  if(!members.length)list.append(element("p","Etkin ajan yok. Projelerden bir oturum seçerek son ekibini görebilirsin.","empty"));
  list.scrollLeft=scroll;
  const current=list.querySelector('[aria-pressed="true"]');
  if(current){
    const outer=list.getBoundingClientRect(),inner=current.getBoundingClientRect();
    list.scrollLeft+=Math.min(0,inner.left-outer.left)+Math.max(0,inner.right-outer.right);
  }
}
let roleSelection="",roleSignature="";
function renderRoles(){
  const signature=JSON.stringify(data.roles);
  if(roleSignature===signature)return;
  roleSignature=signature;
  const grid=$("roleGrid");
  grid.replaceChildren();
  $("available").textContent=data.roles.length;
  data.roles.forEach((r,i)=>{
    const a={...r,source:"catalog",role:r.id};
    const button=element("button",null,"specialist"),avatar=element("canvas");
    avatar.width=avatar.height=44;avatar.setAttribute("aria-hidden","true");
    bot(avatar.getContext("2d"),22,22,colors[i%colors.length],3);
    button.append(avatar,element("span",title(a)));
    button.title=title(a)+" · "+r.id;
    button.setAttribute("aria-pressed","false");
    button.dataset.index=i;
    button.onclick=()=>{
      roleSelection=roleSelection===r.id?"":r.id;
      for(const b of grid.children)b.setAttribute("aria-pressed",roleSelection===data.roles[b.dataset.index].id);
      $("roleInfo").textContent=roleSelection?title(a)+" · "+status(a)+" · "+r.skills.map(s=>s.replace(/^agentbase-/,"")).join(" / "):roleHint;
    };
    grid.append(button);
  });
  searchRoles();
}
const roleHint=$("roleInfo").textContent;
function searchRoles(){
  const items=data.roles.map(r=>({label:title({role:r.id}),detail:r.id+" "+r.skills.join(" "),id:r.id}));
  const hits=new Set(OfficeModel.search(items,$("roleSearch").value).map(item=>item.id));
  for(const button of $("roleGrid").children){
    const id=items[button.dataset.index].id;
    button.hidden=!hits.has(id);
    if(button.hidden)button.setAttribute("aria-pressed","false");
  }
  if(!hits.has(roleSelection)){
    roleSelection="";
    $("roleInfo").textContent=hits.size?roleHint:"Eşleşen uzman bulunamadı.";
  }
}
$("roleSearch").oninput=()=>{if(data)searchRoles()};
$("roleSearch").onkeydown=e=>{
  if(e.key==="Enter")$("roleGrid").querySelector("button:not([hidden])")?.click();
};
function dataRows(){
  if(!data.native)return data.agents;
  return data.native.agents.map(a=>{
    const label=data.agents.find(r=>r.thread===a.id&&r.at>=a.at&&r.state==="working");
    return {...a,group:"native",task:a.state==="working"?label?.task:undefined};
  });
}
function render(){
  if(!data)return;
  const hub=!!data.hub,native=!!data.native,live=data.native;
  const all=dataRows();
  sessions=OfficeModel.sessions(all);
  const groups=sessions.filter(s=>(!view.project||s.projectId===view.project)&&(!view.provider||s.provider===view.provider)&&(!view.session||s.identity===view.session));
  const subset=groups.flatMap(s=>s.rows);
  const present=subset.filter(a=>!OfficeModel.isPast(a,hub));
  members=view.session||view.project&&!present.length?subset:present;
  if(!members.some(a=>key(a)===selected)){
    const first=members.find(active)||members[0];selected=first?key(first):null;
  }
  const group=groups[0];
  const headline=view.session?(group?sessionTitle(group):"Oturum sona erdi"):
    [view.project?(group?.project||"Kayıt süresi doldu"):"",view.provider?providerName(view.provider):""].filter(Boolean).join(" · ")||(hub?"Tüm projeler":"Çalışma odası");
  $("headingMain").textContent=headline;$("headingMain").title=headline;
  $("reset").hidden=!view.project&&!view.session&&!view.provider;
  $("window").textContent=hub?"Son 24 saat":"Bu proje";
  document.title="AgentBase • "+(hub?"Canlı ofis":"Çalışma odası");
  const n=subset.filter(active).length;
  $("stats").textContent=!online?"Bağlantı yok · Son kayıtlar":native&&!live.ready?"Oturum verisi alınamadı":
    n+" etkin · "+(view.session?subset.length+" ajan":groups.length+" oturum · "+subset.length+" ajan")+(live?.truncated?" · İlk 200 kayıt":"");
  palette=OfficeModel.palette(members,palette,colors.length);
  renderTree();renderCrew();renderRecent();renderRoles();fitFloor();
  const a=members.find(r=>key(r)===selected);
  const portrait=$("portrait"),ctx=portrait.getContext("2d");
  portrait.hidden=!a;
  if(a){box(0,0,44,44,"#111630",ctx);bot(ctx,22,22,agentColor(a),3)}
  $("focus").textContent=a?memberName(a):"Ofis sessiz";
  $("signal").textContent=a?provider(a)+" · "+status(a)+" · "+recentTime(a.last||a.at):"";
  $("assignment").textContent=a?(hub?a.projectName+" › "+sessionTitle(groupOf(a))+(a.task?" · "+a.task:""):summary(a)):"Yeni bir etkinlik algılandığında masalar güncellenir.";
  $("assignment").title=$("assignment").textContent;
  $("session").hidden=!a||!hub||!!view.session;
  $("session").onclick=()=>selectSession(groupOf(a),a);
  const matches=row=>!view.session&&!view.provider||subset.some(s=>key(s)===key(row)||s.group&&s.group===row.group);
  $("tasks").hidden=native||hub;$("edits").hidden=hub&&!data.combined;
  if($(tab).hidden){tab="events";for(const id of tabs)$(id).setAttribute("aria-pressed",id===tab)}
  $("info").textContent=hub?"Son 24 saat · Codex açık turları ve Claude bitişi görülmemiş etkinlikleri gösterir. Beş dakika sinyal gelmeyen ajanlar etkin sayılmaz. Onay veya araç bekleniyor olabilir.":defaultInfo;
  const linked=native||data.combined;
  const edits=(data.edits||[]).filter(row=>linked?subset.some(s=>s.provider==="codex"&&s.id===row.thread):matches(row));
  const edit=a&&edits.find(row=>linked?row.thread===a.id:key(row)===selected);
  $("fileInfo").hidden=!edit;
  if(edit)$("fileInfo").replaceChildren(element("span",(edit.source==="hook"?"Son düzenleme olayı":"Son bildirilen dosya")+" · "+time(edit.at)),element("code",edit.file));
  const log=$("log");log.replaceChildren();
  const tasks=tab==="tasks";
  const rows=tab==="edits"?edits:hub?[...subset].sort((a,b)=>b.last-a.last).slice(0,20):tasks?data.claims:native?live?.events||[]:data.events.filter(matches);
  $("note").textContent=data.combined&&tab==="edits"?"Bu oturum · Bildirilen dosyalar":hub?"Son 20 kayıt":tasks?"Proje planı · oturum sinyali içermez":tab==="edits"?"Dosya adı · içerik kaydedilmez":native?"Bu oturum · Son turlar":"Son bildirimler";
  if(!rows.length)log.append(element("p",tasks?"Kayıtlı görev yok.":tab==="edits"?"Dosya bildirimi yok. Ajanlar --file ile üzerinde çalıştıkları dosyayı bildirebilir.":"Henüz bildirim yok.","empty"));
  for(const row of rows){
    const line=element("div",null,"entry");
    if(hub&&tab!=="edits"){
      line.append(element("span",recentTime(row.last),"when"),element("b",origin(row)),element("span",status(row)),
        element("span",title(row)+" · "+summary(row)));
      log.append(line);continue;
    }
    if(row.source==="native"){
      line.append(element("span",time(row.at),"when"),element("b",title(row)),element("span",nativeStatus[row.state]),
        element("span",row.primary?"Ana oturum":"Alt ajan"));
      log.append(line);continue;
    }
    const isEdit=row.source==="hook"&&row.task==="PostToolUse";
    const identity=row.id==="unknown"&&isEdit?"Kimlik yok":shortId(row);
    const label=isEdit?"Düzenleme olayı":tab==="edits"?"Elle bildirim":row.task==="SubagentStart"?"Başladı":statuses[row.state];
    line.append(element("span",tasks?row.id:time(row.at),"when"),element("b",tasks?title(row):provider(row)+" / "+identity),
      element("span",label),element("span",tasks?row.task:tab==="edits"||isEdit?row.file:title(row)+" · "+summary(row)));
    log.append(line);
  }
  room(frame);
}
stage.onclick=e=>{
  const r=stage.getBoundingClientRect(),x=(e.clientX-r.left)*480/r.width,y=(e.clientY-r.top)*floor.height/r.height;
  floor.positions.forEach(([cx,cy],i)=>{if(team[i]&&Math.abs(x-cx)<84*floor.scale&&y>cy-25*floor.scale&&y<cy+55*floor.scale)choose(team[i])});
};
const tabs=["events","edits","tasks"];
for(const id of tabs)$(id).onclick=()=>{tab=id;for(const other of tabs)$(other).setAttribute("aria-pressed",other===tab);render()};
function motion(){
  const btn=$("motion");
  btn.setAttribute("aria-label",paused?"Hareketi aç":"Hareketi durdur");
  btn.title=paused?"Animasyonu sürdür":"Animasyonu durdur";
  btn.classList.toggle("paused",paused);btn.firstElementChild.textContent=paused?"Sürdür":"Durdur";
}
$("motion").onclick=()=>{paused=!paused;motion();room(frame)};motion();
matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change",e=>{paused=e.matches;motion()});
$("sky").onclick=()=>{
  day=!day;$("sky").setAttribute("aria-pressed",day);room(frame);
};
$("showLog").onclick=()=>drawer(false);
$("showRoles").onclick=()=>drawer(true);
function drawer(roles){
  $("experts").hidden=!roles;$("history").hidden=roles;$("info").hidden=roles;
  $("drawer").showModal();
  if(roles)$("roleSearch").focus();
}
$("drawer").onclick=e=>{if(e.target===$("drawer")&&e.clientX<$("drawer").getBoundingClientRect().left)$("drawer").close()};
function expand(open){
  document.body.classList.toggle("expanded",open);
  $("expand").setAttribute("aria-pressed",open);
  $("expand").title=open?"Küçült (Esc)":"Odayı büyüt";
  $("expand").setAttribute("aria-label",$("expand").title);
  panel(!open&&!mobile.matches);
}
$("expand").onclick=()=>expand(!document.body.classList.contains("expanded"));
document.addEventListener("keydown",e=>{
  if(e.key!=="Escape"||$("drawer").open)return;
  if(mobile.matches&&!$("panel").inert)panel(false);
  else if(document.body.classList.contains("expanded"))expand(false);
});
let heartTimer;
$("cat").onclick=()=>{
  $("cat").classList.add("happy");
  clearTimeout(heartTimer);
  heartTimer=setTimeout(()=>$("cat").classList.remove("happy"),1100);
};
let frame=0,day=false;
setInterval(()=>{if(online&&!paused&&!document.hidden)room(++frame)},140);
async function poll(){
  try{
    const res=await fetch("/state",{cache:"no-store",signal:AbortSignal.timeout(4500)});
    if(!res.ok)throw Error();
    const next=await res.json();
    const change=JSON.stringify([next.agents,next.claims,next.events,next.edits,next.roles,next.native,next.hub,next.combined]);
    const update=signature!==change||!online;
    if(!online){$("connection").textContent="Bağlı";$("connection").className="live"}
    if(data&&!!data.hub!==!!next.hub)view={};
    data=next;signature=change;online=true;
    $("project").textContent=data.project;
    $("clock").textContent=time(data.at);
    if(update)render();
  }catch{
    if(online||$("connection").textContent!=="Bağlantı kesildi"){
      online=false;$("connection").textContent="Bağlantı kesildi";$("connection").className="";
      render();
    }
  }finally{setTimeout(poll,2000)}
}
room(0);poll();
