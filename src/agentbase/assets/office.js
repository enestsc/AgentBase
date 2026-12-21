"use strict";
const $ = id => document.getElementById(id);
const stage = $("scene"), c = stage.getContext("2d");
const colors = ["#66f4cf","#ffb364","#da93ff","#83c9ff","#ffa6ba","#c8e680","#ffdf79","#8ba4ff"];
let floor=OfficeModel.fit([],null,480,284);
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
const activities = new Map(Object.entries({
  background:"Arka planda iş sürüyor",terminal:"Terminal komutu",edit:"Dosya düzenleme",read:"Dosya okuma",search:"Dosya arama",
  delegate:"Alt ajan çağrısı",coordinate:"Ekip iletişimi",wait:"Ajan bekleme",plan:"Plan güncelleme",
  browser:"Tarayıcı işlemi",web:"Web araştırması",image:"Görsel inceleme",tool:"Araç çağrısı"
}));
const activityLabel = a => active(a)&&a.activityAt ? activities.get(a.activity)||"" : "";
const lastAction = a => activityLabel(a)?"Son işlem · "+activityLabel(a)+" · "+recentTime(a.activityAt):"";
const status = a => a.source==="catalog" ? a.access==="read"?"Salt okuma":"Kapsam içi yazma" :
  !online ? "Son kayıt" : a.stale ? "Sinyal eski" : a.source==="hook"&&a.state==="working" ? "Başladı" :
  a.source==="recent"&&a.provider==="claude"&&a.state==="working"?"Son etkinlik":
  ["native","recent"].includes(a.source)&&a.state==="done"?"Tur bitti":statuses[a.state];
const tone = a => a.source==="catalog"?"role":active(a)?"live":
  a.stale||["unknown","blocked","review"].includes(a.state)?"wait":"done";
let data, selected, online=false, team=[], tab="events", signature="";
let paused = matchMedia("(prefers-reduced-motion: reduce)").matches;
// Snap both edges of each shape to the physical pixel grid, including
// translated desks. Adjacent shapes then share an edge at fractional DPI.
let unit=1,originX=0,originY=0;
const px=x=>Math.round(originX+x*unit);
const py=y=>Math.round(originY+y*unit);
const light=(x,y,start,end)=>c.createRadialGradient(px(x),py(y),start*unit,px(x),py(y),end*unit);
function box(x,y,w,h,color,ctx=c) {
  ctx.fillStyle=color;
  if(ctx!==c){ctx.fillRect(x,y,w,h);return}
  if(w<=0||h<=0)return;
  const left=px(x),top=py(y);
  ctx.fillRect(left,top,Math.max(1,px(x+w)-left),Math.max(1,py(y+h)-top));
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
// Furnish only the free margins on wide floors. Keep both aisles independent
// of the active desk grid and its selection targets.
function lounge({offset,y}){
  const sofa=240-offset, drinks=240+offset;
  const b=(x,dy,w,h,color)=>box(sofa+x,y+dy,w,h,color);
  const v=(x,dy,w,h,color)=>box(drinks+x,y+dy,w,h,color);
  const ink=day?"#603f54":"#201e3b";
  b(-61,-17,122,65,ink);b(-59,-15,118,61,"#80516a");b(-56,-12,112,55,"#b67a76");
  b(-53,-10,106,51,"#845a74");
  for(let x=-55;x<55;x+=6)for(const dy of [-19,46])b(x,dy,3,4,"#deb093");
  b(-45,-36,90,37,ink);b(-42,-34,84,29,"#426278");
  for(const x of [-40,1]){
    b(x,-32,39,21,"#538b94");b(x,-32,39,3,"#79b5b2");
    b(x,-8,39,14,"#659c9e");b(x,3,39,3,"#95c9ba");
  }
  b(-51,5,102,13,"#302744");b(-50,6,100,8,"#345369");
  for(const x of [-51,39]){
    b(x,-19,12,32,ink);b(x+2,-17,8,27,"#487282");b(x+2,-17,8,8,"#83bab2");
  }
  b(-34,-22,17,15,"#c57a62");b(-33,-21,15,11,"#ffb577");b(-31,-19,11,2,"#ffdb94");
  b(17,-19,17,12,"#8c719f");b(18,-18,15,8,"#c7a6cc");
  b(-25,31,50,8,"#30274485");b(-21,27,42,9,ink);
  b(-26,20,52,12,"#7b4856");b(-26,18,52,10,"#cd886d");b(-26,18,52,2,"#ffca91");
  b(-17,16,14,8,"#654068");b(-16,15,12,7,"#a68cce");b(-14,16,8,1,"#f4d6d5");
  b(10,14,6,8,"#ffe0af");b(11,15,4,2,"#613a49");

  // Vending machine, lit shelves and a tall potted plant.
  v(-47,32,97,7,"#17173366");v(-44,-48,57,84,ink);v(-42,-46,53,78,"#913e5b");
  v(-42,-46,53,5,"#d67476");v(-40,-41,48,59,"#b75369");
  v(-38,-39,44,8,"#ffdc9e");v(-38,-28,33,42,ink);v(-36,-26,29,38,"#284461");
  for(let row=0;row<3;row++){
    const top=-24+row*12;
    for(let j=0;j<4;j++){
      const x=-34+j*7;
      v(x,top,5,8,["#7dd4cd","#f79d79","#9987cd","#ffc566"][(row+j)%4]);
      v(x+1,top,3,1,"#fff0d8");v(x+1,top+3,1,4,"#ffffff80");
    }
    v(-36,top+8,29,2,"#88b4bd");
  }
  v(-3,-27,9,29,ink);v(-2,-25,7,6,"#79edcd");v(-1,-15,5,2,"#ffbb7d");
  v(-33,20,32,9,ink);v(-31,21,28,2,"#683952");plant(drinks+35,y+35,26);
}
function room(t){
  const zoom=stage.height/floor.height;
  const start=stage.width/2-240*zoom;
  unit=zoom;originX=start;originY=0;
  const edge=Math.ceil(Math.max(0,floor.padding));
  const extension=60*Math.floor(edge/60);
  const leftPane=58-extension,rightPane=422+extension,glass=rightPane-leftPane;
  const wall=day?"#937c8e":"#343254";
  box(-edge,0,480+edge*2,floor.height,wall);
  // In wide rooms, extend the backdrop with bookcases on both sides.
  for(let x=extension;x<edge;x+=54)for(const left of [-54-x,480+x]){
    box(left+3,7,48,72,"#1c1d39");
    for(let j=0;j<3;j++){
      for(let k=0;k<6;k++){
        const h=8+(j*5+k*11)%9;
        box(left+7+k*7,29+22*j-h,6,h,["#7873aa","#c48371","#609c9c","#8874a6"][(j+k)%4]);
      }
      box(left+3,29+22*j,48,3,"#8f6881");
    }
  }
  // Backlit window and a layered evening skyline.
  const sky=c.createLinearGradient(0,0,0,py(80));
  sky.addColorStop(0,day?"#62abde":"#302766");sky.addColorStop(.53,day?"#9de7f8":"#9259a2");sky.addColorStop(1,day?"#ffe9bf":"#ffad7e");
  box(leftPane,0,glass,79,sky);
  if(!day)for(let i=0;i<glass/8;i++){
    const x=leftPane+1+(i*127)%(glass-4),y=(i*i*7)%51;
    box(x,y,i%4?1:2,1,"#fff3db");
    if((t+i*5)%53<3){box(x-1,y,3,1,"#fff");box(x,y-1,1,3,"#fff")}
  }
  const glow=light(364,21,7,27);
  glow.addColorStop(0,"#ffd68e88");glow.addColorStop(1,"#ffc69100");box(337,0,54,49,glow);
  for(let i=0;i<18;i++){const w=Math.round(Math.sqrt(81-(i-9)**2));box(364-w,13+i,2*w,1,day?"#fffacd":"#ffdf9f")}
  for(let i=0;i<glass/55;i++){
    const x=leftPane+17+(i*57+Math.floor(t/16))%(glass-54),y=14+(i*31)%30;
    box(x,y,15+i*2,2,day?"#ffffffab":"#ffb7bc66");
    if(day){box(x+6,y-3,8,3,"#ffffff93");box(x+11,y-1,6,2,"#ffffffab")}
  }
  for(let j=0;j<2;j++)for(let i=0;i<(glass-4)/15;i++){
    const x=leftPane+i*15+j*6,y=31+j*10+(i*41+j*31)%27;
    box(x,y,15,80-y,day?(j?"#507395":"#78a0bf"):(j?"#373365":"#71518c"));
    if(i%4===1){box(x+7,y-10,1,10,"#484078");box(x+7,y-10,1,2,"#ff9788")}
    for(let k=0;k<3;k++)for(let p=y+3;p<76;p+=6)
      if((p+i*k)%3!==1)box(x+2+k*4,p,2,3,(k+i+p)%5?"#f5a9a0":"#91cbff");
  }
  // Commuter train behind the window mullions.
  c.save();c.beginPath();c.rect(px(leftPane),0,px(rightPane)-px(leftPane),py(76));c.clip();
  box(leftPane,68,glass,4,"#242344");
  for(let i=0;i<4;i++){
    const x=leftPane-4+(t*2)%(glass+376)-32*i;
    box(x,61,31,7,"#ae7597");box(x+1,60,29,1,"#ffcfad");box(x,66,31,1,"#874976");
    for(let k=0;k<6;k++)box(x+2+k*5,62,3,3,k%2?"#ffcf92":"#ffedac");
    if(!i)box(x+29,64,3,2,"#fff7ca");
  }
  c.restore();
  for(let x=leftPane;x<rightPane;x+=60){box(x,0,5,80,"#1c1e42");box(x,0,1,80,"#676194")}
  box(leftPane,75,glass+1,5,"#af8cb2");box(-edge,80,480+2*edge,6,day?"#674655":"#1a1a36");
  const wood=day?["#b88677","#ffd3a2","#bd917e","#efb997"]:["#343052","#5c5278","#40395e","#51486a"];
  box(-edge,86,480+edge*2,floor.height-86,day?"#e0ab88":"#494263");
  for(let y=87;y<floor.height;y+=13){
    box(-edge,y,480+edge*2,1,wood[0]);box(-edge,y+1,480+edge*2,1,wood[1]);
    for(let x=(y*7)%51-54*Math.ceil(edge/54);x<480+edge;x+=54){
      box(x,y,1,13,wood[2]);box(x+4,y+7,15,1,wood[3]);
    }
  }
  for(let x=leftPane+8;x<rightPane;x+=60){
    for(let j=0;j<54;j++)box(x-Math.floor(j/2),86+j,52,1,day?"#ffd39f32":"#ffb6b016");
  }
  for(const x of [5-extension,427+extension]){
    box(x,8,48,72,"#1c1d39");
    for(let i=0;i<3;i++){
      for(let j=0;j<7;j++) {
        const h=7+(i*3+j*7)%10;
        box(x+4+6*j,29+22*i-h,5,h,["#927ac4","#dd846d","#7f93cd","#52b4b1"][((i+x+extension)*5+j)%4]);
        box(x+4+6*j,25+22*i,4,1,"#ffffff80");
      }
      box(x,29+22*i,48,3,"#9d6b77");
    }
  }
  // Neon sign, pendant lights and lounge details.
  for(const x of [92,389,...(extension>=120?[92-extension,389+extension]:[])]){
    box(x,0,2,21,"#171837");box(x-5,19,12,4,"#30365a");box(x-9,22,20,5,"#182448");
    box(x-7,27,16,3,"#ffce83");box(x-3,30,8,2,"#fff4aa");
    const g=light(x,29,1,27);g.addColorStop(0,"#ffda7b80");g.addColorStop(1,"#ffb43900");box(x-28,8,56,50,g);
  }
  for(const x of [28-edge,452+edge]){
    plant(x,113,26);
    if(floor.height>228)plant(x,floor.height-36,23);
  }
  if(floor.lounge)lounge(floor.lounge);
  for(const x of [143,321]){
    box(x,71,14,8,"#583650");box(x+1,72,12,6,"#dc805d");box(x-1,70,16,2,"#ffc48b");
    for(let i=0;i<5;i++){
      const y=60+(i%3)*2;
      box(x-2+i*4,y,4,70-y,i%2?"#249d86":"#39be97");
      box(x-2+i*4,y,4,2,"#99eabb");
    }
  }
  if(floor.columns===2){
  box(207,91,66,21,"#32263f");box(210,88,60,20,"#93616e");box(212,89,56,7,"#cc8880");
  for(let i=0;i<3;i++)box(214+i*18,98,15,8,"#6d465c");
  plant(225,93,18);box(247,70,14,20,"#1a243b");box(249,72,10,8,"#88dacd");box(252,85,5,4,"#f8d5a0");
  }
  const rug=floor.rug;
  box(213,rug-9,54,18,"#31304e");box(215,rug-11,50,19,"#a96f80");box(218,rug-9,44,15,"#70496d");
  for(let j=0;j<8;j++)for(const x of [211,265])box(x,rug-9+j*2,4,1,"#ffc583");
  for(let i=0;i<floor.positions.length;i++){
    const [x,y]=floor.positions[i];
    originX=start+x*zoom;originY=y*zoom;unit=zoom*floor.scale;
    desk(i,t);
  }
  // A sleepy ginger cat on the walkway.
  originX=start;originY=(rug-250)*zoom;unit=zoom;
  box(222,251,34,5,"#29234688");box(228,242,22,10,"#e58659");box(226,239,14,12,"#ffc277");
  box(226,236,3,5,"#f58b5f");box(237,236,3,5,"#f58b5f");box(228,244,3,1,"#643d4a");box(235,244,3,1,"#643d4a");
  const nap=t%32;
  if(!team.length&&nap<26){
    const y=232-Math.floor(nap/3);
    for(const [u,v] of [[240,y],[247,y-7]]){
      box(u,v,5,1,"#fff2d7");box(u+3,v+1,1,1,"#fff2d7");box(u+2,v+2,1,1,"#fff2d7");box(u+1,v+3,1,1,"#fff2d7");box(u,v+4,5,1,"#fff2d7");
    }
  }
  box(230,248,17,4,"#ffe6bc");box(246,246,9,4,"#e58659");box(253,243+(t%18<9?0:2),3,6,"#ffa964");
}
function desk(i,t){
  const x=0,y=0,a=team[i], selectedHere=a&&key(a)===selected;
  const color=a?agentColor(a):"#8186a5",busy=a&&active(a);
  const b=(dx,dy,w,h,col)=>box(x+dx,y+dy,w,h,col);
  b(-86,1,171,59,"#17132836");b(-80,60,160,2,"#17132825");
  b(-83,-1,166,57,selectedHere?color:day?"#995f5c":"#302b4d");b(-81,1,162,53,selectedHere?"#285062":day?"#ba756b":"#383554");
  b(-78,4,156,47,"#22224255");
  b(-63,11,126,31,"#1a1935");b(-60,16,7,31,"#161b36");b(53,16,7,31,"#161b36");
  b(-66,8,132,25,"#311f3e");b(-65,8,130,20,"#af6e65");b(-65,9,130,3,"#ffc193");
  b(-65,26,130,4,"#744255");b(-65,26,130,1,"#f39575");
  b(-55,19,24,2,"#583f57");b(-52,9,18,10,"#242140");b(-46,3,6,13,"#444164");
  b(-61,-11,37,24,"#181935");b(-59,-9,33,18,"#3f486b");b(-57,-8,29,15,"#182844");
  if(!a){
    // Sleeping monitors have no code or activity cues.
    b(-48,-4,11,7,"#3d526e");b(-47,-3,9,5,"#182844");b(-44,4,4,1,"#7182a3");
    b(-32,11,3,1,"#ffbc72");
  }else for(let j=0;j<4;j++)b(-55,-6+j*3,5+(j*7+(busy?t:6))%20,1,j%2?color:"#b49feb");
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
    if(a.primary||a.id==="chief"||a.role==="Orchestrator"){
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
const icons={
  shield:"M12 2L21 6V12Q20 18 12 22Q4 18 3 12V6ZM8 12L11 15L16 9",
  download:"M12 3V15M7 10L12 15L17 10M4 15V20H20V15",
  refresh:"M20 11A8 8 0 1 0 18 18M20 5V11H14",
  undo:"M8 4L3 9L8 14M3 9H14A6 6 0 0 1 14 21H10",
  crown:"M3 6L8 10L12 4L16 10L21 6L19 17H5ZM6 20H18",
  panel:"M4 4H20Q21 4 21 5V19Q21 20 20 20H4Q3 20 3 19V5Q3 4 4 4ZM9 4V20",
  activity:"M2 12H7L10 4L14 20L17 12H22",
  people:"M3 20V18A5 5 0 0 1 8 13H10A5 5 0 0 1 15 18V20M12.5 7.5A3.5 3.5 0 1 1 5.5 7.5A3.5 3.5 0 0 1 12.5 7.5M16 4.5A3.5 3.5 0 0 1 16 11M17.5 13.5Q21 14.5 21 19",
  back:"M20 12H4M11 5L4 12L11 19",
  close:"M6 6L18 18M18 6L6 18",
  search:"M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21",
  sun:"M16.5 12A4.5 4.5 0 1 1 7.5 12A4.5 4.5 0 1 1 16.5 12M12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.5 6.5M17.5 17.5L19 19M5 19L6.5 17.5M17.5 6.5L19 5",
  moon:"M20.8 14A9 9 0 0 1 10 3.2A9 9 0 1 0 20.8 14Z",
  pause:"M9 5V19M15 5V19",play:"M7 4L20 12L7 20Z",
  expand:"M9 4H4V9M15 4H20V9M4 15V20H9M15 20H20V15",
  shrink:"M4 9H9V4M15 4V9H20M4 15H9V20M15 20V15H20",
  left:"M14 6L8 12L14 18",right:"M9 6L15 12L9 18",
  folder:"M3 6Q3 4 5 4H10L13 7H19Q21 7 21 9V18Q21 20 19 20H5Q3 20 3 18ZM4 10H20",
  layers:"M12 3L22 8L12 13L2 8ZM2 12L12 17L22 12M2 16L12 21L22 16",
  desk:"M4 4H20V16H4ZM12 16V20M8 20H16M8 10H16",
  bot:"M4 9Q4 7 6 7H18Q20 7 20 9V17Q20 19 18 19H6Q4 19 4 17ZM12 7V3H10M8.5 12V14M15.5 12V14M2 12V14M22 12V14",
  chat:"M5 4H19Q21 4 21 6V15Q21 17 19 17H10L4 21V17Q3 17 3 15V6Q3 4 5 4Z"
};
function glyph(name){
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  const path=document.createElementNS(svg.namespaceURI,"path");
  svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");
  svg.setAttribute("class","glyph "+name);path.setAttribute("d",icons[name]);svg.append(path);
  return svg;
}
for(const el of document.querySelectorAll("[data-icon]"))el.prepend(glyph(el.dataset.icon));
for(const id of ["browse","session","past"])$(id).append(glyph("right"));
const defaultInfo=$("info").textContent;
let sessions=[],members=[],view={},folded=new Set(),pageState,showAway=false;
let owners=new Map(),selectedOwner;
const mobile=matchMedia("(max-width: 840px)");
const world=stage.closest(".world");
const groupOf=a=>sessions.find(s=>s.rows.includes(a));
const providerName=id=>id==="codex"?"Codex":"Claude";
const sessionTitle=s=>s.name==="Oturum"?"Oturum · "+recentTime(s.last):s.name;
const memberName=a=>a.primary||a.role==="Subagent"||!a.role?OfficeModel.agentLabel(a,groupOf(a)):title(a);
const projectDesk=a=>a.primary&&!!a.projectName&&!!data.hub&&!view.project&&!view.provider&&!view.session;
const childDesk=a=>!a.primary&&(a.source==="recent"||a.source==="native");
const sameTeam=a=>!!selectedOwner&&owners.get(a)===selectedOwner;
function deskName(a){
  if(a.primary)return owners.get(a).label;
  const label=memberName(a);
  const peers=childDesk(a)?groupOf(a).rows:members;
  const matches=peers.filter(b=>!b.primary&&active(b)&&memberName(b)===label);
  return matches.length>1?label+" #"+(matches.map(key).sort().indexOf(key(a))+1):label;
}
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
mobile.onchange=()=>panel(!expanded&&!mobile.matches);
panel(!mobile.matches);
$("toggle").onclick=()=>{panel($("panel").inert);if(!$("panel").inert)$("query").focus()};
$("veil").onclick=$("closePanel").onclick=()=>panel(false);
$("browse").onclick=()=>{panel(true);$("query").focus()};
function navigate(next={},agent){
  const changed=view.project!==next.project||view.provider!==next.provider||view.session!==next.session;
  if(changed)showAway=false;
  view=next;selected=agent?key(agent):undefined;
  if(mobile.matches)panel(false);
  render();
  if(changed)$("recentList").scrollTop=0;
}
$("reset").onclick=()=>{
  $("query").value="";
  if(view.session&&view.provider)navigate({project:view.project,provider:view.provider});
  else if(view.provider&&view.project)navigate({project:view.project});
  else navigate();
};
function selectSession(s,a){
  folded.delete(s.projectId);folded.delete(s.projectId+s.provider);
  navigate({project:s.projectId,provider:s.provider,session:s.identity},a);
}
function inspectAgent(s,a){
  selectSession(s,a);
  if(!active(a))showWorkers(a);
}
function choose(a){
  if(!a)return;
  selected=key(a);
  render();
  // Only explicit navigation should move a roster the user may be reading.
  for(const [list,ref] of [[$("tree"),selected],[$("recentList"),"recent"+selected]]){
    if(!list.clientHeight||list.closest("[inert]"))continue;
    const row=[...list.children].find(el=>el.dataset.ref===ref);
    row?.scrollIntoView({block:"nearest"});
  }
}
function rosterRows(s,showHistory,add,includeAway=false){
  const {seated,away}=OfficeModel.roster(s.rows,online);
  for(const a of seated)add(a);
  if(!showHistory||!away.length)return;
  const expanded=showAway||includeAway;
  const finished=away.every(a=>online&&["done","idle","stopped","completed"].includes(a.state));
  const fold=button(finished?"Tamamlananlar":"Masada olmayanlar","worker disclosure",()=>{
    showAway=!showAway;renderTree();renderRecent(OfficeModel.scope(sessions,view,online).groups);
  });
  fold.removeAttribute("aria-pressed");
  fold.setAttribute("aria-expanded",expanded);
  fold.disabled=includeAway;
  fold.prepend(glyph("right"));fold.append(element("small",String(away.length)));
  fold.title="Yalnızca güncel çalışma sinyali olan ajanlar masaya oturur.";
  add(null,fold);
  if(expanded)for(const a of away)add(a);
}
function renderTree(){
  const tree=$("tree"),scroll=tree.scrollTop;
  const query=$("query").value.trim();
  const prev=tree.contains(document.activeElement)?document.activeElement.dataset.ref:null;
  tree.replaceChildren();
  const add=(b,id)=>{b.dataset.ref=id;tree.append(b)};
  const main=button(data.hub?"Tüm projeler":"Tüm oturumlar","all",()=>{$("query").value="";navigate()},!view.project&&!view.provider&&!view.session);
  main.prepend(glyph("layers"));main.append(element("small",sessions.length+" oturum"));add(main,"all");
  const results=OfficeModel.search(sessions.map(s=>({s,label:[s.project,providerName(s.provider),sessionTitle(s),...s.rows.map(memberName)].join(" ")})),query).map(r=>r.s);
  function branch(label,cls,id,onClick,chosen,subset){
    const row=element("div",null,"branch "+cls);
    const closed=folded.has(id)&&!query;
    const toggle=element("button",null,"fold");
    toggle.append(glyph("right"));
    toggle.onclick=()=>{
      if(closed)folded.delete(id);else folded.add(id);
      renderTree();
    };
    toggle.setAttribute("aria-expanded",!closed);
    toggle.setAttribute("aria-label",label+" grubunu "+(closed?"aç":"kapat"));
    toggle.dataset.ref="fold"+id;toggle.disabled=!!query;
    const b=button(label,"group",()=>{folded.delete(id);onClick()},chosen);b.dataset.ref="group"+id;
    if(cls==="folder")b.prepend(glyph("folder"));
    const count=online?subset.filter(s=>s.working).length:0;
    const note=element("small",subset.length+" oturum");
    b.append(note);b.title=label+" · "+(cls==="folder"?"Tüm sağlayıcıları göster":"Tüm oturumları göster")+(count?" · "+count+" etkin":"");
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
        const name=data.hub?sessionTitle(s):s.rows[0].task||(data.native?"Bu oturum":title(s.rows[0]));
        const b=button(name,"chat",()=>selectSession(s),current);
        b.dataset.tone=s.working&&online?"live":"done";
        const stamp=online&&s.count?s.count+" ajan":time(s.last).slice(0,5);
        b.append(element("small",stamp));b.title=name+" · Bu oturumun ekibini göster · "+recentTime(s.last);
        add(b,s.identity);
        const byAgent=query&&!OfficeModel.search([{label:[s.project,providerName(s.provider),sessionTitle(s)].join(" ")}],query).length;
        if(!byAgent&&!OfficeModel.inScope(s,view))continue;
        rosterRows(s,current||byAgent,(a,fold)=>{
          if(fold){add(fold,"away"+s.identity);return}
          const agent=button(memberName(a),"worker",()=>inspectAgent(s,a),selected===key(a));
          agent.classList.toggle("related",sameTeam(a));
          agent.prepend(glyph(a.primary?"crown":"bot"));
          agent.title=[memberName(a),status(a),lastAction(a),active(a)?"Masaya odaklan":"Geçmişi göster"].filter(Boolean).join(" · ");
          agent.dataset.tone=tone(a);agent.append(element("small",activityLabel(a)||status(a)));add(agent,key(a));
        },!!byAgent);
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
  $("coverage").replaceChildren();
  if(notices.length)$("coverage").textContent=notices.join(" · ");
  else for(const [tone,label] of [["live","Etkin oturum"],["done","Geçmiş"]]){
    const legend=element("span",label);legend.dataset.tone=tone;$("coverage").append(legend);
  }
}
function renderRecent(groups){
  const list=$("recentList"),focused=document.activeElement.dataset.ref;
  const label=view.session?"Oturumdaki ajanlar":view.provider?providerName(view.provider)+" oturumları":
    view.project?"Proje oturumları":"Son oturumlar";
  $("recent").querySelector("h2").textContent=label;
  $("recent").setAttribute("aria-label",label);
  list.replaceChildren();
  const recent=view.project||view.provider||view.session?groups:groups.slice(0,6);
  for(const s of recent){
    if(view.session){
      rosterRows(s,true,(a,fold)=>{
        const row=fold||button(memberName(a),"recent",()=>inspectAgent(s,a),selected===key(a));
        row.dataset.ref=fold?"recentAway":"recent"+key(a);
        if(a){
          row.dataset.tone=tone(a);
          row.append(element("small",lastAction(a)||status(a)+" · "+recentTime(a.last||a.at)));
        }
        list.append(row);
        if(focused===row.dataset.ref)row.focus({preventScroll:true});
      });
      continue;
    }
    const b=button(sessionTitle(s),"recent",()=>selectSession(s),view.session===s.identity);
    b.dataset.ref="recent"+s.identity;
    b.dataset.tone=s.working&&online?"live":"done";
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
  floor=OfficeModel.fit(team,selected,width,height,members.length>pageState.limit);
  const rect=stage.getBoundingClientRect();
  const pixels=OfficeModel.raster(rect.width,rect.height,window.devicePixelRatio);
  if(stage.width!==pixels.width)stage.width=pixels.width;
  if(stage.height!==pixels.height)stage.height=pixels.height;
  stage.parentElement.querySelector(".sign").style.top=22/floor.height*100+"%";
  $("cat").style.bottom=(floor.height-floor.rug+4)/floor.height*100+"%";
  $("cat").style.width=42/floor.width*100+"%";
  $("cat").style.height=28/floor.height*100+"%";
  const names=$("names"),last=document.activeElement.closest(".tag")?.dataset.key;
  names.replaceChildren();
  team.forEach((a,i)=>{
    const [x,y]=floor.positions[i];
    const label=deskName(a);
    const overview=projectDesk(a);
    const child=childDesk(a),owner=owners.get(a);
    const b=button(overview?a.projectName:label,"tag",()=>choose(a),key(a)===selected);
    if(overview){
      b.dataset.provider=a.provider;
      b.append(element("span",label.slice(a.projectName.length),"service"));
    }
    if(a.primary||child){
      const color=owner.primary&&active(owner.primary)?agentColor(owner.primary):"#b1b7d0";
      b.style.setProperty("--team",color);
      b.classList.toggle("related",sameTeam(a)&&key(a)!==selected);
      if(a.primary){
        b.classList.add("leader");b.prepend(glyph("crown"));
      }else{
        b.classList.add("child");
        b.append(element("span",owner.label||[a.projectName,provider(a)].filter(Boolean).join(" · "),"owner-name"));
      }
    }
    b.dataset.tone=tone(a);b.dataset.key=key(a);
    const context=child?"Alt ajan":overview?memberName(a):a.primary?"":provider(a);
    const parent=child?(owner.primary?"Bağlı olduğu ana ajan — "+owner.label:"Ana ajan kaydı yok"):"";
    b.title=[label,context,status(a),lastAction(a),overview?"":a.projectName,groupOf(a)?.name,parent].filter(Boolean).join(" · ");
    b.setAttribute("aria-label",b.title);
    const fraction=Math.min(.86,(width<380?188:166)*floor.scale/floor.width);
    b.style.width=fraction*100+"%";
    b.classList.toggle("compact",fraction*width<170);
    b.style.left=(x+floor.padding)/floor.width*100+"%";b.style.top=(y+42*floor.scale)/floor.height*100+"%";
    names.append(b);
    if(key(a)===last)b.focus({preventScroll:true});
  });
  const {start,limit}=pageState;
  $("pager").hidden=members.length<=limit;
  $("prev").disabled=start===0;$("next").disabled=start+limit>=members.length;
  $("page").textContent=(start+1)+"–"+(start+team.length)+" / "+members.length;
  room(frame);
}
const refit=()=>{if(data)fitFloor()};
new ResizeObserver(refit).observe(world);
// Browser zoom or moving a window to another monitor can change only the DPR.
function watchDensity(){
  matchMedia("(resolution: "+window.devicePixelRatio+"dppx)").addEventListener("change",()=>{
    watchDensity();refit();
  },{once:true});
}
watchDensity();
$("prev").onclick=()=>choose(members[pageState.start-pageState.limit]);
$("next").onclick=()=>choose(members[pageState.start+pageState.limit]);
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
  const {groups,team:working,leads,helpers,owners:affiliations}=OfficeModel.scope(sessions,view,online);
  const subset=groups.flatMap(s=>s.rows);
  members=working;owners=affiliations;
  if(!members.some(a=>key(a)===selected))selected=members.length?key(members[0]):null;
  const a=members.find(r=>key(r)===selected);
  selectedOwner=owners.get(a);
  const group=groups[0];
  const source=view.provider?providerName(view.provider):"";
  const headline=view.session?(group?sessionTitle(group):"Oturum sona erdi"):
    source?"Tüm "+source+" oturumları":view.project?group?.project||"Kayıt süresi doldu":hub?"Tüm projeler":"Çalışma odası";
  $("headingMain").textContent=headline;$("headingMain").title=headline;
  $("reset").hidden=!view.project&&!view.session&&!view.provider;
  $("reset").title=view.session&&source?source+" oturumlarına dön":source&&view.project?"Proje görünümüne dön":hub?"Tüm projelere dön":"Tüm oturumlara dön";
  $("reset").setAttribute("aria-label",$("reset").title);
  $("window").textContent=hub?"Son 24 saat":"Bu proje";
  document.title="AgentBase • "+(hub?"Canlı ofis":"Çalışma odası");
  $("breadcrumb").hidden=!source||!group;
  $("breadcrumb").textContent=[group?.project,view.session?source:"",view.session?"Tek oturum":groups.length+" oturum"].filter(Boolean).join("  /  ");
  const primary=groups.length===1&&(view.session||view.provider)?group.primary:null;
  const sessionInfo=view.session?(primary&&!active(primary)?"Ana ajan · "+status(primary):""):(groups.filter(s=>s.working).length+" etkin oturum");
  const stats=$("stats");
  if(!online||native&&!live.ready)stats.textContent=!online?"Bağlantı yok · Son kayıtlar":"Oturum verisi alınamadı";
  else{
    stats.replaceChildren(element("strong",members.length+" çalışan ajan"));
    if((hub||native)&&members.length)stats.append(element("span",leads+" ana · "+helpers+" alt"));
    if(sessionInfo)stats.append(element("span",sessionInfo,"session-count"));
    if(live?.truncated)stats.append(element("span","İlk 200 kayıt"));
  }
  palette=OfficeModel.palette(members,palette,colors.length);
  renderTree();renderRecent(groups);renderRoles();fitFloor();
  const action=a&&lastAction(a);
  const overview=a&&projectDesk(a);
  const child=a&&childDesk(a),lead=selectedOwner?.primary;
  const actor=a&&(overview||groups.length>1?deskName(a):memberName(a));
  $("spotlight").textContent=a?[actor,child?selectedOwner.label:"",activityLabel(a),overview||child?"":a.projectName].filter(Boolean).join(" · "):"";
  $("activity").hidden=!a;
  $("actor").textContent=a?actor+" · Son işlem":"";
  $("operation").textContent=action?activityLabel(a):a?.task?"Görev bildirimi":"İşlem bilgisi yok";
  $("observed").textContent=action?recentTime(a.activityAt):"";
  $("activity").title=a?[actor,action||"Araç türü bildirilmedi",a.task].filter(Boolean).join(" · "):"";
  const portrait=$("portrait"),ctx=portrait.getContext("2d");
  portrait.hidden=!a;$("vacant").hidden=!!a;
  if(a){ctx.clearRect(0,0,44,44);bot(ctx,22,22,agentColor(a),3)}
  const workerCount=subset.length;
  const msg=!online?"Bağlantı kesildi":primary?"Ana ajan · "+status(primary):workerCount?"Çalışan ajan yok":"Masalar boş";
  const details=!online?"Son kayıtlar korunuyor. Bağlantı yeniden deneniyor.":
    view.session&&!group?"Bu oturum son 24 saatlik görünümden çıktı.":
    primary?.stale?"Ana ajanın sinyali güncel değil. Yeni sinyal bekleniyor.":
    primary?.state==="unknown"?"Tur bilgisi okunamadı. Ana ajanın çalıştığı doğrulanamıyor.":
    primary?.state==="done"||primary?.state==="idle"?"Ana ajan yeni bir tur başladığında masasına döner.":
    view.session&&!workerCount?"Bu oturumda alt ajan kaydı yok.":
    workerCount?"Önceki ajanların durumlarını geçmişten inceleyebilirsin.":"Ajanlar çalışmaya başladığında burada görünür.";
  $("focus").textContent=actor||msg;
  const role=child?"Alt ajan":overview?"Ana ajan":a?.primary&&groups.length>1?"":a&&provider(a);
  $("signal").textContent=a?[role,status(a),recentTime(a.last||a.at)].filter(Boolean).join(" · "):"";
  const trail=a&&hub?[overview?"":a.projectName,overview?"":provider(a),sessionTitle(groupOf(a))].filter(Boolean).join(" › "):"";
  $("assignment").textContent=a?(hub?trail+(a.task?" · "+a.task:""):summary(a)):details;
  $("assignment").title=$("assignment").textContent;
  window.officeInsights?.update(a,groups);
  if(action){
    $("assignment").prepend(element("span",action,"compact-action"));
    $("assignment").title=action+" · "+$("assignment").title;
  }
  $("session").hidden=!a||!hub||!!view.session;
  $("session").onclick=()=>selectSession(groupOf(a),a);
  const jump=$("lead");
  jump.hidden=!child;
  if(child){
    const live=lead&&active(lead);
    const caption=live?"Ana ajana git":lead?"Ana ajan · "+status(lead):"Ana ajan kaydı yok";
    jump.replaceChildren(glyph("crown"),element("span",caption));
    jump.title=[caption,selectedOwner.label,trail].filter(Boolean).join(" · ");
    jump.disabled=!lead;
    jump.onclick=lead?()=>live?choose(lead):showWorkers(lead):null;
  }else jump.onclick=null;
  $("past").hidden=!workerCount||!$("session").hidden||workerCount===members.length;
  $("past").onclick=()=>showWorkers();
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
  const workers=tab==="workers";
  const rows=workers?[...subset].sort((a,b)=>(b.last||b.at)-(a.last||a.at)):
    tab==="edits"?edits:hub?[...subset].sort((a,b)=>b.last-a.last).slice(0,20):tasks?data.claims:native?live?.events||[]:data.events.filter(matches);
  $("note").textContent=workers?"Seçili kapsam · "+rows.length+" ajan":data.combined&&tab==="edits"?"Bu oturum · Bildirilen dosyalar":hub?"Son 20 kayıt":tasks?"Proje planı · oturum sinyali içermez":tab==="edits"?"Dosya adı · içerik kaydedilmez":native?"Bu oturum · Son turlar":"Son bildirimler";
  if(!rows.length)log.append(element("p",workers?"Bu görünümde henüz ajan kaydı yok.":tasks?"Kayıtlı görev yok.":tab==="edits"?"Dosya bildirimi yok. Ajanlar --file ile üzerinde çalıştıkları dosyayı bildirebilir.":"Henüz bildirim yok.","empty"));
  for(const row of rows){
    const line=element("div",null,"entry");
    if(workers){
      line.tabIndex=-1;line.dataset.key=key(row);
      line.append(element("span",recentTime(row.last||row.at),"when"),element("b",memberName(row)),
        element("span",status(row)),element("span",hub?origin(row)+" · "+sessionTitle(groupOf(row)):provider(row)+" · "+summary(row)));
      if(lastAction(row))line.append(element("span",lastAction(row),"last-action"));
      log.append(line);continue;
    }
    if(hub&&tab!=="edits"){
      line.append(element("span",recentTime(row.last),"when"),element("b",origin(row)),element("span",status(row)),
        element("span",memberName(row)+" · "+summary(row)));
      log.append(line);continue;
    }
    if(row.source==="native"){
      line.append(element("span",time(row.at),"when"),element("b",row.primary?"Ana ajan":title(row)),element("span",nativeStatus[row.state]),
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
  const r=stage.getBoundingClientRect(),x=(e.clientX-r.left)*floor.width/r.width-floor.padding,y=(e.clientY-r.top)*floor.height/r.height;
  floor.positions.forEach(([cx,cy],i)=>{if(team[i]&&Math.abs(x-cx)<84*floor.scale&&y>cy-25*floor.scale&&y<cy+55*floor.scale)choose(team[i])});
};
const tabs=["events","workers","edits","tasks"];
for(const id of tabs)$(id).onclick=()=>{tab=id;for(const other of tabs)$(other).setAttribute("aria-pressed",other===tab);render()};
function motion(){
  const btn=$("motion");
  btn.title=paused?"Animasyonu sürdür":"Animasyonu durdur";
  btn.setAttribute("aria-label",btn.title);
  btn.replaceChildren(glyph(paused?"play":"pause"));
}
$("motion").onclick=()=>{paused=!paused;motion();room(frame)};motion();
matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change",e=>{paused=e.matches;motion()});
function theme(){
  const btn=$("sky");
  document.documentElement.dataset.theme=day?"day":"night";
  btn.title=day?"Gece temasına geç":"Gündüz temasına geç";
  btn.setAttribute("aria-label",btn.title);
  btn.removeAttribute("aria-pressed");
  btn.replaceChildren(glyph(day?"moon":"sun"));room(frame);
}
$("sky").onclick=()=>{
  day=!day;
  try{localStorage.setItem("agentbase-theme",day?"day":"night")}catch{}
  theme();
};
function showWorkers(agent){
  $("workers").click();
  drawer(false);
  if(agent){
    const entry=[...$("log").children].find(row=>row.dataset.key===key(agent));
    entry?.focus({preventScroll:true});entry?.scrollIntoView({block:"nearest"});
  }
}
$("showLog").onclick=()=>{$("events").click();drawer(false)};
$("showRoles").onclick=()=>drawer(true);
function drawer(roles){
  $("experts").hidden=!roles;$("history").hidden=roles;$("info").hidden=roles;
  $("drawer").showModal();
  if(roles)$("roleSearch").focus();
}
$("drawer").onclick=e=>{if(e.target===$("drawer")&&e.clientX<$("drawer").getBoundingClientRect().left)$("drawer").close()};
let expanded=false,restorePanel=false;
function expand(open){
  if(expanded===open)return;
  if(open)restorePanel=!$("panel").inert;
  expanded=open;
  document.body.classList.toggle("expanded",open);
  const b=$("expand");
  b.setAttribute("aria-pressed",open);
  b.title=open?"Tam ekrandan çık (Esc)":"Tam ekran";
  b.setAttribute("aria-label",b.title);
  b.replaceChildren(glyph(open?"shrink":"expand"));
  panel(!open&&restorePanel&&!mobile.matches);
}
async function toggleFullscreen(){
  if(expanded){
    if(document.fullscreenElement)await document.exitFullscreen().catch(()=>{});
    expand(false);
    return;
  }
  // Embedded browsers may disallow native fullscreen. Keep the same desk controls in focus mode.
  expand(true);
  if(document.fullscreenEnabled){
    try{await document.documentElement.requestFullscreen({navigationUI:"hide"})}
    catch{ /* The in-window view already fills the available area. */ }
  }
}
$("expand").onclick=toggleFullscreen;
document.addEventListener("fullscreenchange",()=>expand(!!document.fullscreenElement));
document.addEventListener("keydown",e=>{
  if(e.key!=="Escape"||$("drawer").open||$("updates").open||$("insights").open)return;
  if(mobile.matches&&!$("panel").inert)panel(false);
  else if(expanded&&!document.fullscreenElement)expand(false);
});
let heartTimer;
$("cat").onclick=()=>{
  $("cat").classList.add("happy");
  clearTimeout(heartTimer);
  heartTimer=setTimeout(()=>$("cat").classList.remove("happy"),1100);
};
let frame=0,day=false;
setInterval(()=>{if(online&&!paused&&!document.hidden)room(++frame)},140);
const quotaText={
  screen:"Claude Pro",manual:"Ekran ölçümü",historical:"Eski ekran ölçümü",title:"Kalan",five_hour:"5 saat",seven_day:"Hafta",reset:"Yenilenme",at:"Son güncelleme",
  missing:"Veri yok",partial:"Eksik veri",stale:"Ölçüm eski",offline:"Çevrimdışı",loading:"Ölçülüyor"
};
function ago(seconds){
  const m=Math.max(0,Math.floor(seconds/60));
  return m<1?"şimdi":m<60?m+" dk önce":Math.floor(m/60)+" sa "+(m%60)+" dk önce";
}
function quotaLevel(remaining){return remaining>=80?"g":remaining>=50?"l":remaining>=25?"y":remaining>=10?"o":"r"}
function renderQuota(input,offline=false,now=Date.now()/1000){
  const items=input?[input].flat():[];
  const card=$("quota");
  renderQuota.now=now;
  const signature=JSON.stringify([items,offline,items.map(i=>i.at&&Math.floor((now-i.at)/60))]);
  if(signature===renderQuota.last)return;
  renderQuota.last=signature;
  card.hidden=!items.length;
  card.replaceChildren(...items.map(item=>quotaGroup(offline?{provider:item.provider,state:"offline",windows:{}}:item)));
}
function quotaGroup(q){
  const group=element("div","","quotaGroup");
  const stamp=t=>new Date(t*1000).toLocaleString(document.documentElement.lang,
    {day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
  const title=element("div","","line");
  const screen=q.source==="screen";
  const label=screen?quotaText.screen:q.provider==="codex"?"Codex":"Claude Code";
  title.append(element("strong",label),element("small",quotaText.title+" / "+quotaText.reset));
  if(screen)group.classList.add("observed");
  if(!screen&&q.at&&!q.fresh)group.classList.add("old");
  const rows=[title];
  for(const key of ["five_hour","seven_day"]){
    const w=q.windows[key],row=element("div","","line");
    row.append(element("span",quotaText[key]),element("b",w?(w.remaining/100).toLocaleString(document.documentElement.lang,{style:"percent",maximumFractionDigits:2}):"—"),
      element("small",w?stamp(w.reset):"—"));
    if(w)row.children[1].dataset.level=quotaLevel(w.remaining);
    row.lastChild.title=quotaText.reset;
    rows.push(row);
  }
  const age=q.at?quotaText.at+": "+ago(renderQuota.now-q.at)+" ("+stamp(q.at)+")":"";
  const footer=screen?[q.state==="stale"?quotaText.historical:quotaText.manual,age].join(" · "):
    [quotaText[q.state],age].filter(Boolean).join(" · ");
  rows.push(element("small",footer));
  group.append(...rows);return group;
}
let pollFailures=0;
async function poll(){
  try{
    const res=await fetch("/state",{headers:{"X-AgentBase-Office":"1"},cache:"no-store",signal:AbortSignal.timeout(4500)});
    if(!res.ok)throw Error();
    const next=await res.json();
    pollFailures=0;
    renderQuota(next.quota,false,next.at);
    $("showUpdates").hidden=!next.updates;
    const change=JSON.stringify([next.agents,next.claims,next.events,next.edits,next.roles,next.native,next.hub,next.combined]);
    const update=signature!==change||!online;
    if(!online){$("connection").textContent="Bağlı";$("connection").className="live"}
    if(data&&!!data.hub!==!!next.hub)view={};
    data=next;signature=change;online=true;
    $("project").textContent=data.project;
    $("clock").textContent=time(data.at);
    if(update)render();
  }catch{
    // Tek bir geç yanıt (yavaş disk, antivirüs taraması) ofisi çevrimdışı göstermesin.
    if(++pollFailures<2&&online)return;
    if(data?.quota)renderQuota(data.quota,true,data.at);
    if(online||$("connection").textContent!=="Bağlantı kesildi"){
      online=false;$("connection").textContent="Bağlantı kesildi";$("connection").className="";
      render();
    }
  }finally{setTimeout(poll,2000)}
}
try{day=localStorage.getItem("agentbase-theme")==="day"}catch{}
theme();poll();
