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
      session.count=session.rows.filter(a=>active(a,true)).length;
    }
    return result;
  }
  function desks(rows,width,height,selected){
    const columns=Math.max(2,Math.min(5,Math.floor(width/175)));
    const limit=columns*(height>=338?3:height>=158?2:1);
    const index=Math.max(0,rows.findIndex(a=>key(a)===selected));
    const start=Math.floor(index/limit)*limit;
    return {start,limit,rows:rows.slice(start,start+limit)};
  }
  return {key,active,isPast,room,search,visible,move,palette,sessions,desks};
})();
if(typeof module!=="undefined")module.exports=OfficeModel;
