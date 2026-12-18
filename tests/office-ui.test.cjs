"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {key,active,isPast,room,search,visible} = require("../src/agentbase/assets/office-model.js");

const workers=Array.from({length:19},(_,i)=>({
  id:String(i),provider:i%2?"claude":"codex",projectId:i<8?"A":"B",group:"g"+(i%4),state:"working"
}));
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
  assert.equal(groups[0].count,1);
  assert.equal(groups[0].name,"Arayüz");
});
test("dense rooms have reachable seats without scrolling the page",()=>{
  const {desks}=require("../src/agentbase/assets/office-model.js");
  for(const width of [300,390,860,1440]){
    for(const a of workers)assert.ok(desks(workers,width,420,key(a)).rows.includes(a));
  }
  assert.equal(desks(workers.slice(0,10),1000,550,null).rows.length,10);
  assert.equal(desks(workers.slice(0,4),370,210,null).rows.length,4);
});
