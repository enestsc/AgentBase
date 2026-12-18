"use strict";

// Data-only helpers shared by the office and the offline regression tests.
const OfficeModel = (() => {
  const key = a => [a.projectId||"",a.provider,a.source,a.thread||"",a.id].join("/");
  const active = (a,online) => online && !a.stale && a.state === "working";
  const isPast = (a,hub) => hub && !a.current ? a.stale || a.state !== "working" : ["done","stopped"].includes(a.state);
  function room(rows, selected, width) {
    const count=Math.max(2,rows.length);
    const columns=Math.max(2,Math.min(5,Math.ceil(count/2),Math.floor(width/175)));
    const scale=2/columns, pitch=92*scale;
    const positions=Array.from({length:count},(_,i)=>[
      30+(i%columns+.5)*420/columns,86+29*scale+Math.floor(i/columns)*pitch
    ]);
    const height=Math.max(227,Math.ceil((columns%2?134:100)+pitch*Math.ceil(count/columns)));
    return {columns,positions,scale,height,seats:rows,
      selected:rows.some(a=>key(a)===selected)?selected:rows.length?key(rows[0]):null};
  }
  // Size the virtual floor to the viewport. Keep pixel art and hit targets
  // in the same coordinates as the side walls and the walkways expand.
  function fit(rows,selected,width,height,paged=false){
    const plan=room(rows,selected,width);
    const available=height-(paged?Math.min(48,height*.25):0);
    const aspect=width/available;
    const tall=aspect<1.1;
    const n=Math.max(rows.length,aspect<1.8?4:2);
    const columns=tall?1:plan.columns;
    const levels=Math.ceil(n/columns);
    const base=tall?Math.min(1.45,6/levels):plan.scale;
    // Odd grids need an aisle below the center desk for the cat.
    const aisle=columns%2?28:0;
    const minHeight=86+(levels*92+18)*base+aisle;
    // Keep the same camera for one or two desk rows. Additional horizontal
    // space reveals the rest of the skyline instead of zooming into two desks.
    const camera=tall?0:Math.min(540,Math.max(Math.min(288,available*2/3),available/2));
    const area=Math.max(minHeight,(tall?346:480)/aspect,camera);
    const sceneHeight=area*height/available;
    const sceneWidth=area*aspect;
    const padding=(sceneWidth-480)/2;
    const span=tall?0:Math.min(260*columns,sceneWidth-52);
    const scale=tall?base:Math.min(1,span/(210*columns),(area-86-aisle)/(levels*92+18));
    const stride=(area-86-20*scale-aisle)/levels;
    const positions=Array.from({length:n},(_,i)=>[
      240+((i%columns+.5)/columns-.5)*span,
      86+stride*(Math.floor(i/columns)+.5)-14*scale
    ]);
    const rug=sceneHeight-(aisle||paged?12:34);
    const margin=padding+positions[0][0]-86*scale;
    const lounge=!tall&&area>=266&&margin>=164?{offset:(sceneWidth-margin)/2,y:(area+86)/2}:null;
    return {...plan,columns,positions,scale,height:sceneHeight,width:sceneWidth,padding,rug,lounge};
  }
  // Size the drawing buffer in physical pixels. Bound memory on very large
  // monitors independently of the virtual room size and the number of agents.
  function raster(width,height,dpr=1){
    const ratio=Math.min(dpr,8192/Math.max(width,height),Math.sqrt(10000000/(width*height)));
    return {width:Math.max(1,Math.round(width*ratio)),height:Math.max(1,Math.round(height*ratio))};
  }
  const fold = text => text.normalize("NFD").replace(/\p{Mark}/gu,"").toLowerCase().replaceAll("ı","i");
  function search(rows, text) {
    const words=fold(text.trim()).split(/\s+/);
    return rows.filter(r=>{
      const label=fold(r.label+" "+(r.detail||""));
      return words.every(word=>label.includes(word));
    });
  }
  const move = (index,step,count) => count ? (index+step+count)%count : -1;
  function visible(rows,projectId,provider,group) {
    return rows.filter(row=>(!projectId||row.projectId===projectId) &&
      (!provider||row.provider===provider) && (!group||row.group===group));
  }
  function palette(rows,previous,size){
    const result=new Map();
    for(let start=0;start<rows.length;start+=size){
      const group=rows.slice(start,start+size),used=new Set();
      for(const a of group){
        const existing=previous.get(key(a));
        if(existing!==undefined&&!used.has(existing)){
          result.set(key(a),existing);used.add(existing);
        }
      }
      for(const a of group){
        if(result.has(key(a)))continue;
        let hash=0;
        for(const char of a.provider+"/"+a.id)hash=(hash*31+char.charCodeAt(0))>>>0;
        let color=hash%size;
        while(used.has(color))color=(color+1)%size;
        used.add(color);result.set(key(a),color);
      }
    }
    return result;
  }
  function sessions(rows){
    const groups=new Map();
    for(const row of rows){
      const identity=JSON.stringify([row.projectId,row.provider,row.group||key(row)]);
      if(!groups.has(identity))groups.set(identity,{identity,rows:[],last:0});
      const session=groups.get(identity);
      session.rows.push(row);
      session.last=Math.max(session.last,row.last||row.at||0);
    }
    const result=[...groups.values()].sort((a,b)=>b.last-a.last);
    for(const session of result){
      session.rows.sort((a,b)=>Number(!!b.primary)-Number(!!a.primary)||Number(active(b,true))-Number(active(a,true)));
      const root=session.rows[0];
      session.project=root.projectName;
      session.projectId=root.projectId;
      session.provider=root.provider;
      session.name=root.sessionName||"Oturum";
      // A conversation stays in the tree even after its main agent's turn ends.
      session.primary=session.rows.find(a=>a.primary);
      session.count=session.rows.filter(a=>active(a,true)).length;
      session.working=session.count>0;
    }
    return result;
  }
  const teamFor=(groups,online)=>groups.flatMap(s=>s.rows).filter(a=>active(a,online));
  function roster(rows,online){
    const seated=[],away=[];
    for(const row of rows)(active(row,online)?seated:away).push(row);
    return {seated,away};
  }
  function inScope(s,view){
    return (!view.project||s.projectId===view.project)&&(!view.provider||s.provider===view.provider)&&
      (!view.session||s.identity===view.session);
  }
  function scope(sessions,view,online){
    const groups=sessions.filter(s=>inScope(s,view));
    const team=teamFor(groups,online);
    const leads=team.filter(a=>a.primary).length;
    // A finished main agent can still own running children. Keep its label
    // distinct without allocating it a desk or including it in the live count.
    const overview=!view.project&&!view.provider&&!view.session;
    const roots=groups.filter(s=>s.working&&s.primary).map(s=>s.primary);
    const owners=new Map();
    for(const s of groups){
      if(!s.working||!online)continue;
      const owner={primary:s.primary,label:s.primary?mainDesk(s.primary,roots,overview):""};
      for(const a of s.rows)if(active(a,online))owners.set(a,owner);
    }
    return {groups,team,leads,helpers:team.length-leads,owners};
  }
  function agentLabel(a,session){
    if(a.primary)return "Ana ajan";
    if(a.role&&a.role!=="Subagent")return a.role;
    const ids=session.rows.filter(b=>!b.primary&&(!b.role||b.role==="Subagent")).map(key).sort();
    return "Alt ajan "+(ids.indexOf(key(a))+1);
  }
  function mainDesk(a,team,overview){
    const project=overview&&a.projectName;
    const peers=team.filter(b=>b.primary&&b.provider===a.provider&&(!project||b.projectId===a.projectId)).map(key).sort();
    const number=peers.length>1?" "+(peers.indexOf(key(a))+1):"";
    const service=a.provider==="codex"?"Codex":"Claude";
    return project?project+" · "+service+number:"Ana ajan"+number+" · "+service;
  }
  function desks(rows,width,height,selected){
    const columns=Math.max(2,Math.min(5,Math.floor(width/175)));
    const limit=columns*(height>=338?3:height>=158?2:1);
    const index=Math.max(0,rows.findIndex(a=>key(a)===selected));
    const start=Math.floor(index/limit)*limit;
    return {start,limit,rows:rows.slice(start,start+limit)};
  }
  function usage(rows){
    const unique=new Map(rows.map(r=>[key(r),r]));
    let total=0,cost=0,known=0,priced=0,incomplete=false;
    for(const a of unique.values()){
      const u=a.usage;
      if(!u||!Number.isSafeInteger(u.totalTokens)||u.totalTokens<0)continue;
      known++;total+=u.totalTokens;incomplete||=!!u.partial;
      if(Number.isFinite(u.costUsd)&&u.costUsd>=0){priced++;cost+=u.costUsd}
    }
    return {count:unique.size,known,priced,total:known?total:null,cost:priced?cost:null,
      partial:incomplete||known<unique.size,costPartial:incomplete||priced<unique.size};
  }
  return {key,active,isPast,room,search,visible,move,palette,sessions,desks,teamFor,inScope,scope,roster,agentLabel,mainDesk,fit,raster,usage};
})();
if(typeof module!=="undefined")module.exports=OfficeModel;
