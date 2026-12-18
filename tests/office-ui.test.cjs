"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {key,active,isPast,room,search,visible} = require("../src/agentbase/assets/office-model.js");

test("usage keeps unknown prices distinct from zero and counts each thread once",()=>{
  const {usage}=require("../src/agentbase/assets/office-model.js");
  const a={id:"main",usage:{totalTokens:5,costUsd:0}},b={id:"worker",usage:{totalTokens:17}};
  assert.deepEqual(usage([a,a,b]),{count:2,known:2,priced:1,total:22,cost:0,partial:false,costPartial:true});
  assert.equal(usage([b]).cost,null);
  assert.equal(usage([a,{id:"missing"}]).partial,true);
  assert.equal(usage([{id:"missing"}]).total,null);
  assert.equal(usage([{id:"child",usage:{totalTokens:5,partial:true}}]).partial,true);
});

const workers=Array.from({length:19},(_,i)=>({
  id:String(i),provider:i%2?"claude":"codex",projectId:i<8?"A":"B",group:"g"+(i%4),state:"working"
}));
test("overview names main desks by project and numbers only same-provider peers there",()=>{
  const {mainDesk}=require("../src/agentbase/assets/office-model.js");
  const root={...workers[0],primary:true,projectName:"Atlas"};
  const other={...root,projectId:"B",projectName:"Pusula",id:"1"};
  const second={...root,id:"2"};
  const claude={...root,provider:"claude",id:"3"};
  const team=[root,other,claude,workers[4]];
  assert.equal(mainDesk(root,team,true),"Atlas · Codex");
  assert.equal(mainDesk(other,team,true),"Pusula · Codex");
  assert.equal(mainDesk(claude,team,true),"Atlas · Claude");
  team.unshift(second);
  assert.equal(mainDesk(root,team,true),"Atlas · Codex 1");
  assert.equal(mainDesk(second,team,true),"Atlas · Codex 2");
  assert.equal(mainDesk(other,team,true),"Pusula · Codex");
  assert.equal(mainDesk(root,[root],true),"Atlas · Codex");
  assert.equal(mainDesk(root,[root],false),"Ana ajan · Codex");
  assert.equal(mainDesk(second,[root,second],false),"Ana ajan 2 · Codex");
});
test("ownership is tied to the precise project, provider and chat, even with duplicate role names",()=>{
  const {sessions,scope}=require("../src/agentbase/assets/office-model.js");
  const root={...workers[0],primary:true,projectName:"Atlas",sessionName:"Aynı başlık"};
  const other={...root,group:"g1",id:"1"};
  const child={...root,primary:false,id:"2",role:"Test"};
  const sibling={...child,id:"3",group:"g1"};
  const foreign={...child,provider:"claude"};
  const orphan={...child,projectId:"B",projectName:"Pusula"};
  const {owners}=scope(sessions([child,other,foreign,root,sibling,orphan]),{},true);
  assert.equal(owners.get(child),owners.get(root));
  assert.equal(owners.get(child).primary,root);
  assert.equal(owners.get(child).label,"Atlas · Codex 1");
  assert.equal(owners.get(sibling).label,"Atlas · Codex 2");
  assert.equal(owners.get(sibling).primary,other);
  assert.equal(owners.get(foreign).primary,undefined);
  assert.equal(owners.get(orphan).primary,undefined);
  const done={...root,state:"done"};
  const live=scope(sessions([done,child,other]),{},true);
  assert.deepEqual(live.team,[child,other]);
  assert.equal(live.owners.get(child).primary,done);
  assert.equal(live.owners.get(child).label,"Atlas · Codex 1");
  assert.equal(live.owners.get(other).label,"Atlas · Codex 2");
});
test("roster keeps only working desks above the inactive disclosure",()=>{
  const {roster}=require("../src/agentbase/assets/office-model.js");
  const away=[{state:"idle"},{state:"done"},{state:"working",stale:true},{state:"unknown"}];
  const seated=workers.slice(0,3);
  const mixed=[away[0],seated[0],...away.slice(1),...seated.slice(1)];
  assert.deepEqual(roster(mixed,true),{seated,away});
  assert.deepEqual(roster(mixed,false),{seated:[],away:mixed});
});
test("Turkish names, project codes and short IDs are searchable together",()=>{
  const items=[{label:"İş Akışı · Codex · a0123"},{label:"Güvenlik · Claude · b42"}];
  assert.deepEqual(search(items,"is akisi  A012"),[items[0]]);
  assert.deepEqual(search(items," GUVENLIK "),[items[1]]);
  assert.deepEqual(search(items,"  "),items);
  assert.deepEqual(search(items,"no matches"),[]);
});
test("keyboard navigation wraps at either edge and handles empty results",()=>{
  const {move}=require("../src/agentbase/assets/office-model.js");
  assert.equal(move(0,-1,3),2);
  assert.equal(move(2,1,3),0);
  assert.equal(move(0,1,0),-1);
});
test("search also finds the underlying role, keeping Turkish labels visible",()=>{
  const role={label:"Arayüz",detail:"frontend-engineer"};
  assert.deepEqual(search([role],"frontend"),[role]);
  assert.deepEqual(search([role],"ARAYUZ"),[role]);
});
test("online, waiting, stale and ended never inflate live counts",()=>{
  const a=workers[0];
  assert.ok(active(a,true));
  assert.ok(!active(a,false));
  assert.ok(!active({...a,stale:true},true));
  for(const state of ["idle","unknown","blocked","review","done","stopped"]) {
    assert.ok(!active({...a,state},true));
    assert.equal(isPast({...a,state},true),true);
    assert.equal(isPast({...a,state},false),["done","stopped"].includes(state));
  }
});
test("project, provider and thread filtering intersect and never widen an expired scope",()=>{
  assert.equal(visible(workers,"A","codex","g2").length,2);
  assert.equal(visible(workers,"A","claude","g2").length,0);
  assert.equal(visible(workers,"B","","gone").length,0);
  assert.equal(visible(workers,"","","").length,19);
});
test("all agents remain visible on one floor across desktop and narrow screen sizes",()=>{
  for(const width of [300,390,640,860,1040,1440]){
    for(const size of [0,1,4,5,8,9,10,16,19,200,400]){
      const rows=Array.from({length:size},(_,i)=>({...workers[0],id:String(i)}));
      const state=room(rows,null,width);
      assert.equal(state.seats.length,size);
      if(!size)assert.equal(state.selected,null);
      assert.ok(state.columns>=2&&state.columns<=5);
      assert.equal(new Set(state.positions.map(([x,y])=>x+"-"+y)).size,Math.max(2,size));
      for(const [x,y] of state.positions){
        assert.ok(x>=82*state.scale&&x<=480-82*state.scale);
        assert.ok(y>=80&&y+56*state.scale<state.height);
      }
      if(width>=860&&size<=10)assert.ok(state.height<=300);
    }
  }
});
test("agent selection survives reordering, resize and departure",()=>{
  const id=key(workers[18]);
  assert.equal(room(workers,id,340).selected,id);
  assert.equal(room([...workers].reverse(),id,960).selected,id);
  assert.equal(room(workers.slice(0,7),id,340).selected,key(workers[0]));
  for(const property of ["thread","provider","projectId","source"])assert.notEqual(id,key({...workers[18],[property]:"new"}));
});
test("every desk has a distinct color, retained on reorder, without relying on displayed IDs",()=>{
  const {palette}=require("../src/agentbase/assets/office-model.js");
  const group=workers.slice(0,8);
  const first=palette(group,new Map(),8);
  assert.equal(new Set(first.values()).size,8);
  assert.deepEqual(palette([...group].reverse(),first,8),first);
});
test("the same session name in two projects or providers never merges workers",()=>{
  const {sessions}=require("../src/agentbase/assets/office-model.js");
  const root={projectId:"A",provider:"codex",primary:true,id:"root",group:"thread",sessionName:"Arayüz",state:"working"};
  const child={...root,primary:false,id:"worker",state:"done"};
  const groups=sessions([child,root,{...root,provider:"claude"},{...root,projectId:"B"}]);
  assert.equal(groups.length,3);
  assert.deepEqual(groups[0].rows,[root,child]);
  assert.equal(groups[0].working,true);
  assert.equal(groups[0].count,1);
  assert.equal(groups[0].primary,root);
  assert.equal(groups[0].name,"Arayüz");
});
test("a live primary occupies one desk under its role, never the conversation title",()=>{
  const {sessions,teamFor,agentLabel}=require("../src/agentbase/assets/office-model.js");
  for(const provider of ["codex","claude"]){
    const root={provider,primary:true,id:"chat",group:"chat",sessionName:"Private chat",role:"Orchestrator",state:"working"};
    const worker={...root,primary:false,id:"child",role:"design"};
    const [s]=sessions([root,worker,{...worker,id:"ended",state:"done"},{...worker,id:"quiet",stale:true}]);
    assert.equal(s.count,2);
    assert.deepEqual(teamFor([s],true),[root,worker]);
    assert.deepEqual(teamFor([s],false),[]);
    assert.deepEqual(teamFor(sessions([{...root,stale:true}]),true),[]);
    assert.deepEqual(teamFor(sessions([root]),true),[root]);
    assert.equal(agentLabel(root,s),"Ana ajan");
    for(const state of ["idle","unknown","done","stopped"]){
      const quiet={...root,state};
      assert.deepEqual(teamFor(sessions([quiet]),true),[]);
      assert.deepEqual(teamFor(sessions([quiet,worker]),true),[worker]);
    }
    assert.equal(agentLabel(worker,s),"design");
    assert.deepEqual(teamFor(sessions([worker]),true),[worker]);
    assert.deepEqual(teamFor(sessions([{...worker,state:"done"}]),true),[]);
  }
});
test("provider shows all matching conversations, picking a session isolates its own team",()=>{
  const {sessions,scope}=require("../src/agentbase/assets/office-model.js");
  const root={projectId:"A",provider:"codex",primary:true,id:"r1",group:"one",state:"working"};
  const child={...root,id:"w1",primary:false};
  const second={...root,id:"r2",group:"two"};
  const all=sessions([root,child,second,{...root,projectId:"B"},{...root,provider:"claude"}]);
  const provider={project:"A",provider:"codex"};
  const group=scope(all,provider,true);
  assert.equal(group.groups.length,2);
  assert.equal(group.leads,2);
  assert.equal(group.helpers,1);
  assert.deepEqual(group.team,[root,child,second]);
  const single={...provider,session:group.groups[1].identity};
  assert.deepEqual(scope(all,single,true).team,[second]);
  assert.deepEqual(scope(all,single,false).team,[]);
  assert.deepEqual(scope(sessions([root]),single,true).team,[]);
  assert.equal(scope(all,{},true).team.length,5);
});
test("manual and hook workers can occupy desks without a provider primary",()=>{
  const {sessions,teamFor}=require("../src/agentbase/assets/office-model.js");
  for(const source of ["signal","hook"]){
    const worker={provider:"claude",source,id:"agent",role:"Tester",state:"working"};
    assert.deepEqual(teamFor(sessions([worker]),true),[worker]);
  }
});
test("dense rooms have reachable seats without scrolling the page",()=>{
  const {desks}=require("../src/agentbase/assets/office-model.js");
  for(const width of [300,390,860,1440]){
    for(const a of workers)assert.ok(desks(workers,width,420,key(a)).rows.includes(a));
  }
  assert.equal(desks(workers.slice(0,10),1000,550,null).rows.length,10);
  assert.equal(desks(workers.slice(0,4),370,210,null).rows.length,4);
});
test("sparse offices extend the view without enlarging desks on wide displays",()=>{
  const {fit}=require("../src/agentbase/assets/office-model.js");
  for(const width of [1440,1893,2560,3440]){
    const layouts=[0,1,2,3,4].map(n=>fit(workers.slice(0,n),null,width,687));
    const zoom=layouts.map(f=>f.scale*width/f.width);
    assert.ok(zoom.every(z=>z<=2.01),String(zoom));
    assert.ok(Math.max(...zoom)-Math.min(...zoom)<.01);
    assert.ok(layouts[0].padding>0);
    if(width===1893)assert.ok(layouts.every(f=>f.lounge));
  }
});
test("the drawing buffer follows real display pixels and stays bounded on large screens",()=>{
  const {raster}=require("../src/agentbase/assets/office-model.js");
  for(const dpr of [1,1.25,1.5,2]){
    assert.deepEqual(raster(1893,687,dpr),{width:Math.round(1893*dpr),height:Math.round(687*dpr)});
  }
  const large=raster(7680,4320,2);
  assert.ok(large.width<=8192&&large.width*large.height<=10010000);
  assert.ok(Math.abs(large.width/large.height-16/9)<.001);
});
test("all visible agents and nameplates fit inside wide, narrow and full screen floors",()=>{
  const {desks,fit}=require("../src/agentbase/assets/office-model.js");
  for(const [width,height] of [[320,205],[390,288],[390,844],[1000,420],[1366,768],[1895,900],[740,147]]){
    for(const n of [0,1,2,4,5,10,19]){
      const page=desks(workers.slice(0,n),width,height,null);
      const paged=n>page.limit;
      const f=fit(page.rows,null,width,height,paged);
      assert.ok(f.positions.length>=page.rows.length);
      assert.ok(Math.abs(f.width-f.height*width/height)<=1);
      for(const [x,y] of f.positions){
        if(f.lounge)assert.ok(Math.abs(x-240)+86*f.scale<=f.lounge.offset-62);
        assert.ok(x+f.padding>=86*f.scale&&x+f.padding<=f.width-86*f.scale);
        assert.ok(y-25*f.scale>=80&&y+56*f.scale<=f.height);
        const below=height*(1-(y+42*f.scale)/f.height);
        assert.ok(below>=Math.min(34,Math.max(19,width*.033))/2+(paged?Math.min(48,height*.25):0));
        if(x===240)assert.ok(y+60*f.scale<f.rug-14);
      }
    }
  }
});
