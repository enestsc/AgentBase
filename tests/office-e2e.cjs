"use strict";

// Optional development test. Use only a disposable browser profile and the fixture server.
const assert = require("node:assert/strict");
const {spawn,execFileSync} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const {createInterface} = require("node:readline");
const {chromium} = require("playwright-core");
const output = path.resolve(process.argv[2]||"build/office-evidence");

async function check(){
  const fixture=spawn(process.env.PYTHON||"python",["-u","tests/office_scenarios.py","--updates"],{
    env:{...process.env,PYTHONPATH:[path.resolve("src"),path.resolve(".")].join(path.delimiter)},stdio:["pipe","pipe","inherit"],windowsHide:true
  });
  const lines=createInterface({input:fixture.stdout})[Symbol.asyncIterator]();
  let browser;
  const errors=[], report=[];
  const script=execFileSync(process.env.PYTHON||"python",["-m","agentbase","design","--script"],{
    env:{...process.env,PYTHONPATH:path.resolve("src")},encoding:"utf8",windowsHide:true
  });
  try {
    const url=(await lines.next()).value;
    assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/$/);
    browser=await chromium.launch({channel:process.env.OFFICE_BROWSER||"chrome",headless:true});
    const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:"reduce"});
    page.setDefaultTimeout(15000);
    page.on("pageerror",error=>errors.push(error.message));
    let disconnected=false;
    await page.route("**/*",route=>{
      const target=route.request().url();
      if(disconnected&&target===url+"state")return route.fulfill({status:503,body:""});
      return target.startsWith(url)?route.continue():route.abort();
    });
    const select=selector=>page.locator(selector);
    const size=(width,height)=>page.setViewportSize({width,height});
    const total=n=>page.waitForFunction(count=>document.querySelector("#stats strong")?.textContent===count+" çalışan ajan",n);
    async function load(value){
      fixture.stdin.write(JSON.stringify(value)+"\n");
      assert.equal((await lines.next()).value,"ready");
      await total(({mixed:12,pair:2,handoff:1,"long-turn":2})[value]??value);
    }
    async function settle(){
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    }
    async function measure(name){
      await settle();
      const sample=await page.evaluate(script);
      fs.writeFileSync(path.join(output,"design-"+name+".json"),JSON.stringify(sample));
      assert.ok(sample.reduced&&sample.controls>0);
      assert.deepEqual(sample.issues,{});
    }
    async function capture(name,expected){
      if(expected!==null)await total(expected);
      await settle();
      const facts=await page.evaluate(()=>{
        const room=document.querySelector(".world").getBoundingClientRect();
        const labels=[...document.querySelectorAll(".tag")].map(e=>e.getBoundingClientRect());
        const intersects=(a,b)=>a.x<b.right&&b.x<a.right&&a.y<b.bottom&&b.y<a.bottom;
        const pager=document.querySelector("#pager");
        return {
          size:[innerWidth,innerHeight],scope:document.querySelector("h1").textContent,
          visible:labels.length,page:pager.hidden?"":document.querySelector("#page").textContent,
          overflow:document.documentElement.scrollWidth>innerWidth||document.documentElement.scrollHeight>innerHeight,
          clipped:labels.some(r=>r.left<room.left-1||r.top<room.top-1||r.right>room.right+1||r.bottom>room.bottom+1),
          collision:labels.some((r,i)=>labels.slice(i+1).some(s=>intersects(r,s))||
            (!pager.hidden&&intersects(r,pager.getBoundingClientRect())))
        };
      });
      const entry={name,expected,...facts};
      console.log(JSON.stringify(entry));
      await page.screenshot({path:path.join(output,name+".png")});
      assert.ok(!facts.overflow&&!facts.clipped&&!facts.collision,name);
      assert.ok(facts.page?facts.visible>0&&facts.visible<expected:facts.visible===(expected??0),name);
      report.push(entry);
    }
    await page.goto(url);
    await total(0);
    await select("#showUpdates").click();
    await select("#applyUpdates:enabled").waitFor();
    assert.equal(await select("#updateList li[data-state=ready]").count(),2);
    assert.equal(await select("#updateList li[data-state=blocked]").count(),1);
    await capture("update-preview",0);
    await size(320,640);
    await capture("update-mobile",0);
    assert.ok(await select("#applyUpdates").evaluate(e=>e.getBoundingClientRect().bottom<=innerHeight));
    await select("#applyUpdates").press("Enter");
    await select("#updateList li[data-state=updated]").first().waitFor();
    assert.equal(await select("#updateList li[data-state=updated]").count(),2);
    assert.equal(await select("#updateList li[data-state=blocked]").count(),1);
    await size(1440,900);
    await capture("update-result",0);
    await select("#projectView").press("Enter");
    const deniz=select("#installations li").filter({hasText:"Deniz"});
    await deniz.getByRole("button",{name:/Güncellemelere ekle/}).waitFor();
    assert.equal(await select("#installations li").count(),4);
    assert.match(await select("#globalRuntime").innerText(),/Global CLI .*aaaaaaa/);
    assert.match(await select("#routingState").innerText(),/yönlendirme açık/);
    assert.match(await deniz.locator(".runtime").innerText(),/Global CLI aaaaaaa · Uyumlu/);
    assert.match(await deniz.locator(".delegation").innerText(),/Alt ajan kısıtlı · Sıralı/);
    assert.equal(await select("#installations li").filter({hasText:"Pusula"}).locator("button").count(),0);
    await capture("project-discovery",0);
    await deniz.locator("button").click();
    await deniz.getByRole("button",{name:/Globale geç/}).click();
    await page.keyboard.press("Escape");
    assert.ok(await select("#sharePrompt").isHidden());
    await size(320,640);
    await deniz.locator("button").press("Enter");
    await capture("project-confirm-mobile",0);
    assert.ok(await select("#acceptShare").evaluate(e=>e.getBoundingClientRect().bottom<=innerHeight));
    await select("#acceptShare").click();
    await deniz.locator(".shared").waitFor();
    assert.match(await deniz.locator(".delegation").innerText(),/Alt ajan kısıtlı/);
    await capture("project-shared-mobile",0);
    assert.ok(await select("#updatesTitle").evaluate(e=>e.getBoundingClientRect().top>=0));
    assert.ok(await select("#updates").evaluate(e=>e.scrollWidth<=e.clientWidth));
    await size(1440,900);
    await capture("project-shared",0);
    await select("#updateView").click();
    await select("#undoUpdates").click();
    assert.match(await select("#undoDetails").innerText(),/Deniz/);
    await select("#acceptUndo").click();
    await select("#updateList li[data-state=restored]").first().waitFor();
    assert.equal(await select("#updateList li[data-state=restored]").count(),1);
    await select("#checkUpdates").click();
    await select("#undoUpdates").click();
    await capture("update-undo",0);
    await select("#acceptUndo").click();
    await select("#updateList li[data-state=restored]").first().waitFor();
    assert.equal(await select("#updateList li[data-state=restored]").count(),2);
    await page.keyboard.press("Escape");
    await select("#updates").waitFor({state:"hidden"});
    await select("#tree .chat").click();
    await capture("idle",0);
    await load("long-turn");
    assert.equal(await select(".tag.leader").count(),1);
    assert.equal(await select(".tag.child").count(),1);
    await capture("long-turn",2);
    for(const n of [1,4,5,10,4,1,0,10]){
      await load(n);
      assert.equal(await select("#tree .worker:not(.disclosure)").count(),n);
      if(!report.some(r=>r.expected===n))await capture("team-"+n,n);
    }
    await select("#tree .disclosure").press("Enter");
    assert.equal(await select("#tree .worker:not(.disclosure)").count(),12);
    await select("#tree .worker[data-tone=done]").filter({hasText:"Plan"}).click();
    await select("#drawer[open]").waitFor();
    await capture("history",10);
    for(const selector of ["#drawer form button","#workers","#log .entry:focus"]){
      assert.ok(await select(selector).evaluate(e=>{
        const r=e.getBoundingClientRect();
        return r.top>=0&&r.bottom<=innerHeight&&e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
      }),selector);
    }
    await page.keyboard.press("Escape");
    await select("#tree .disclosure").click();
    await size(390,844);
    await capture("mobile-10",10);
    await select("#next").click();
    await capture("mobile-next",10);
    await select("#lead").click();
    assert.ok(await select(".tag.leader[aria-pressed=true]").isVisible());
    await select("#next").click();
    await select("#prev").click();
    await size(1440,900);
    await load(120);
    const seen=new Set();
    for(let i=0;i<120;i++){
      const tags=await select(".tag").evaluateAll(rows=>rows.map(e=>e.dataset.key));
      for(const key of tags){assert.ok(!seen.has(key),"duplicate desk");seen.add(key)}
      if(!i)await capture("load-first",120);
      if(await select("#next").isDisabled())break;
      await select("#next").click();
    }
    assert.equal(seen.size,120);
    await capture("load-last",120);
    assert.ok(await select("#tree .worker[aria-pressed=true]").evaluate(e=>{
      const tree=e.parentElement.getBoundingClientRect(),r=e.getBoundingClientRect();
      return r.top>=tree.top-1&&r.bottom<=tree.bottom+1;
    }));
    await select("#lead").click();
    assert.equal(await select("#page").innerText(),"1–15 / 120");
    assert.equal(await select("#focus").innerText(),"Ana ajan");
    await select("#tree .all").click();
    await load("handoff");
    await capture("finished-lead",1);
    assert.equal(await select(".tag.leader").count(),0);
    assert.equal(await select(".tag.child .owner-name").innerText(),"Atlas · Codex");
    assert.equal(await select("#lead").innerText(),"Ana ajan · Tur bitti");
    await select("#lead").click();
    await select("#drawer[open]").waitFor();
    assert.equal(await select("#log .entry:focus b").innerText(),"Ana ajan");
    await page.keyboard.press("Escape");
    await load("pair");
    await capture("two-projects",2);
    assert.deepEqual((await select(".tag").allTextContents()).sort(),["AtlasDemo · Codex","Pusula · Codex"]);
    await select(".tag").filter({hasText:"Pusula"}).click();
    assert.equal(await select("#focus").innerText(),"Pusula · Codex");
    assert.equal(await select("#assignment").innerText(),"Sipariş akışı");
    await size(390,844);
    await capture("two-projects-mobile",2);
    assert.ok(await select(".tag span").evaluateAll(spans=>spans.every(s=>s.scrollWidth<=s.clientWidth+1)));
    await size(1440,900);
    await load("mixed");
    await capture("mixed",12);
    assert.equal(await select("#focus").innerText(),await select(".tag[aria-pressed=true]").textContent());
    assert.deepEqual((await select(".tag[data-provider]").allTextContents()).sort(),[
      "Atlas · Claude","Atlas · Codex 1","Atlas · Codex 2","Pusula · Claude","Pusula · Codex"
    ]);
    assert.equal(await select("#tree .chat").count(),5);
    await select(".tag.child").filter({hasText:"Arayüz"}).filter({hasText:"Atlas"}).click();
    const parent=await select(".tag.child[aria-pressed=true] .owner-name").innerText();
    assert.match(parent,/^Atlas · Codex [12]$/);
    assert.equal(await select(".tag.leader.related").textContent(),parent);
    assert.equal(await select(".tag.related").count(),2);
    assert.equal(await select("#assignment").innerText(),"Atlas › Codex › Harita görünümü");
    assert.match(await select("#tree .worker[aria-pressed=true]").innerText(),/Arayüz/);
    await capture("team-links",12);
    await measure("desktop");
    await select("#skillTrail").press("Enter");
    await select("#activeSkill .observedSkill").waitFor();
    assert.match(await select("#activeSkill").innerText(),/hallmark/);
    assert.match(await select("#activeSkill").innerText(),/Okuma isteği/);
    assert.match(await select("#usageSummary").innerText(),/2\.250/);
    await capture("insights-live",12);
    await select(".meterRow").filter({hasText:"agentbase-explain-project"}).filter({hasText:"Harita görünümü"}).click();
    assert.match(await select("#activeSkill").innerText(),/Dosya okundu/);
    assert.doesNotMatch(await select("#activeSkill").innerText(),/Ajan bildirdi|hallmark/);
    await capture("insights-automatic-read",12);
    await select(".meterRow").filter({hasText:"agentbase-visual-review"}).first().click();
    assert.match(await select("#activeSkill").innerText(),/Çağrıldı/);
    assert.match(await select("#usageSummary").innerText(),/0,0175/);
    await size(320,640);
    await capture("insights-mobile",12);
    await measure("mobile");
    for(const id of ["security","design","source"]){
      await select("#"+id+"View").click();
      await select("#"+id+"Page h3").first().waitFor();
      assert.ok(await select("#insightBody").evaluate(e=>e.scrollWidth<=e.clientWidth+1));
      await capture("insights-"+id,12);
    }
    assert.equal(await select(".sourceEntry").count(),5);
    await size(1440,900);
    if(process.env.AGENTBASE_TEST_REFS){
      await select("#sourcePage .invoke").filter({hasText:"Otomatik seçimi aç"}).click();
      await select("#sourcePage .ask").getByText("Vazgeç").click();
      await select("#sourcePage .invoke").filter({hasText:"Otomatik seçimi aç"}).click();
      await select("#sourcePage .ask").getByText("Yedekle ve uygula").click();
      await select("#sourcePage .metric").filter({hasText:"Otomatik seçim açık"}).waitFor();
      assert.equal(await select("#sourcePage .metric").filter({hasText:"23 / 23"}).count(),2);
      await capture("insights-automatic",12);
    }
    await select("#securityView").click();
    await select("#securityPage .invoke").filter({hasText:"Atlas · İncele"}).click();
    await select("#securityPage .checkProject .metric").first().waitFor();
    await select("#securityPage summary").filter({hasText:"Yetkilendirme"}).click();
    assert.match(await select("#securityPage").innerText(),/Yetkisiz istek/);
    if(process.env.AGENTBASE_TEST_REFS)assert.equal(await select("#securityPage .metric.good").count(),2);
    await capture("insights-security-wide",12);
    await page.keyboard.press("Escape");
    await select("#lead").press("Enter");
    assert.equal(await select(".tag.leader[aria-pressed=true]").textContent(),parent);
    assert.equal(await select(".tag.child.related").count(),2);
    await select(".tag.child").filter({hasText:"Arayüz"}).filter({hasText:"Pusula"}).click();
    assert.equal(await select(".tag.leader.related").textContent(),"Pusula · Codex");
    assert.equal(await select(".tag.related").count(),1);
    await size(390,844);
    await capture("team-links-mobile",12);
    await select("#lead").click();
    assert.equal(await select(".tag.leader[aria-pressed=true]").textContent(),"Pusula · Codex");
    await size(1440,900);
    await select("#tree .folder .group").filter({hasText:"Atlas"}).click();
    await capture("project",6);
    assert.equal(await select("h1").innerText(),"Atlas");
    assert.ok(await select(".tag").evaluateAll(tags=>tags.every(t=>t.title.includes(" · Atlas · "))));
    await select("#tree .codex .group").filter({hasText:"2 oturum"}).click();
    await capture("provider",4);
    await select("#tree .chat").filter({hasText:"Harita görünümü"}).click();
    await capture("session",3);
    assert.equal(await select(".tag[aria-pressed=true]").textContent(),"Ana ajan · Codex");
    assert.equal(await select("#tree .worker[data-tone=live]").count(),3);
    assert.equal(await select("#operation").innerText(),"Terminal komutu");
    await select("#tree .worker").filter({hasText:"Arayüz"}).click();
    assert.equal(await select("#operation").innerText(),"Dosya düzenleme");
    await capture("worker",3);
    await select("#tree .chat").filter({hasText:"Kargo takibi"}).click();
    await total(4);
    await select("#tree .worker").filter({hasText:"Dosya okuma"}).click();
    assert.equal(await select("#operation").innerText(),"Dosya okuma");
    assert.equal(await select(".tag.leader.related").textContent(),"Ana ajan · Claude");
    await select("#sky").click();
    await capture("claude",4);
    await select("#expand").click();
    await select("body.expanded").waitFor();
    await capture("fullscreen",4);
    await select("#expand").click();
    await select("body:not(.expanded)").waitFor();
    await select("#sky").click();
    await size(320,640);
    await capture("small",4);
    assert.ok(await select(".tag.leader span").evaluate(s=>s.scrollWidth<=s.clientWidth+1));
    await size(768,1024);
    await capture("tablet",4);
    await size(844,390);
    await capture("landscape",4);
    await size(1920,1080);
    await select("#tree .all").click();
    await capture("wide",12);
    disconnected=true;
    await page.locator("#connection").filter({hasText:"Bağlantı kesildi"}).waitFor();
    assert.equal(await select(".tag").count(),0);
    assert.equal(await select("#activity").isVisible(),false);
    await capture("offline",null);
    disconnected=false;
    await capture("reconnected",12);
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(output,"checks.json"),JSON.stringify({scenarios:report,uniqueDesks:seen.size,errors},null,2));
    console.log("OK",report.length,"screenshots,",seen.size,"unique desks");
  } finally {
    fixture.stdin.end();
    if(browser)await browser.close();
  }
}

check().catch(e=>{console.error(e);process.exitCode=1});
