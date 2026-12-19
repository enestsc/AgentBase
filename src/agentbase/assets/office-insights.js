"use strict";
(() => {
  const dialog=$("insights"),note=$("insightNote"),trail=$("skillTrail");
  const pages=["live","security","design","source"];
  const signals={invoked:"Çağrıldı",loaded:"Dosya okundu",read:"Okuma isteği",reported:"Ajan bildirdi"};
  const labels={active:"Otomatik seçim açık",manual:"Yalnız adıyla çağır",mixed:"Karma seçim",blocked:"Kontrol gerekli",missing:"Ek paket yok"};
  const counts=new Intl.NumberFormat("tr-TR"),usd=new Intl.NumberFormat("tr-TR",{style:"currency",currency:"USD",maximumFractionDigits:6});
  const metric=(n,format,partial)=>n==null?"Bildirilmedi":format.format(n)+(partial?" · kısmi":"");
  const p=txt=>element("p",txt);
  const heading=txt=>element("h3",txt);
  let agent,groups=[],selectedKey="",page="live",requestId=0;
  const pair=(left,right,cls="")=>{
    const row=element("div",null,"metric "+cls);
    row.append(element("span",left),element("strong",right));return row;
  };
  function live(){
    const all=groups.flatMap(g=>g.rows);
    let focus=all.find(r=>key(r)===selectedKey)||agent||all[0];
    selectedKey=focus?key(focus):"";
    const team=groups.find(g=>g.rows.includes(focus));
    const detail=$("activeSkill"),summary=$("usageSummary"),list=$("meterRows");
    const rows=all.filter(a=>a.skills?.length||a.usage||active(a)||a===focus);
    detail.replaceChildren();summary.replaceChildren();
    if(focus){
      const title=element("div",null,"line");
      title.append(glyph(focus.primary?"crown":"bot"),element("b",memberName(focus)),element("small",status(focus)));
      detail.append(title,p([team.project,provider(focus),sessionTitle(team)].filter(Boolean).join(" › ")));
      if(online&&focus.skills?.length){
        for(const skill of focus.skills)detail.append(pair(skill.name,signals[skill.source]+" · "+recentTime(skill.at),"observedSkill"));
      }else detail.append(p(online?"Bu ajan için güncel beceri sinyali yok.":"Bağlantı kesildi. Son ölçümler gösteriliyor."));
      const role=data.roles.find(r=>r.id===focus.role.replace(/^agentbase-/,""));
      if(role?.skills?.length)detail.append(p("Rol önerisi · "+role.skills.join(", ")));
    }else detail.append(p("Henüz ajan kaydı yok."));
    const project=team?groups.filter(g=>g.projectId===team.projectId).flatMap(g=>g.rows):[];
    const table=element("table");
    const row=(head,...values)=>{
      const tr=element("tr");
      for(const value of values)tr.append(element(head?"th":"td",value));
      table.append(tr);
    };
    row(true,"Kapsam","Token","Tutar");
    for(const [name,items] of [["Ajan",focus?[focus]:[]],["Oturum",team?.rows||[]],["Proje",project],["Görünüm",all]]){
      const u=OfficeModel.usage(items);
      row(false,name,metric(u.total,counts,u.partial),metric(u.cost,usd,u.costPartial));
    }
    const u=OfficeModel.usage(all);
    summary.append(heading("Bildirilen tüketim"),table,p(u.known+" / "+u.count+" ajan ölçüldü. Oturum toplamları görünümdeki kayıtları kapsar. Fatura hesabı değildir."));
    $("meterCount").textContent=String(rows.length);
    const current=document.activeElement?.dataset?.meter;
    const next=document.createDocumentFragment();
    for(const a of rows){
      const g=groupOf(a),name=memberName(a);
      const btn=button(name,"meterRow",()=>{selectedKey=key(a);live();$("insightBody").scrollTop=0},a===focus);
      btn.dataset.meter=key(a);btn.prepend(glyph(a.primary?"crown":"bot"));
      btn.append(element("small",[g.project,provider(a),sessionTitle(g)].filter(Boolean).join(" · ")));
      const skill=online&&a.skills?.[0];
      const value=skill?skill.name:a.usage?counts.format(a.usage.totalTokens)+" token":status(a);
      const last=element("strong",value);
      if(skill)last.title=signals[skill.source]+" · "+recentTime(skill.at);
      btn.append(last);next.append(btn);
    }
    list.replaceChildren(next);
    if(current)[...list.children].find(el=>el.dataset.meter===current)?.focus({preventScroll:true});
    note.textContent="Son 5 dakika · Dosya okundu, okuma komutunun başarıyla tamamlandığını gösterir. Talimatların uygulanıp uygulanmadığı ayrıca doğrulanır.";
  }
  function update(a,visible){
    agent=a;groups=visible;
    const skill=online&&a?.skills?.[0];
    trail.hidden=!a;
    trail.replaceChildren(glyph("layers"),element("span",skill?skill.name.replace(/^agentbase-/,""):"Beceriler"));
    trail.title=skill?skill.name+" · "+signals[skill.source]+" · "+recentTime(skill.at):"Ajanın becerileri ve tüketimi";
    if(dialog.open&&page==="live")live();
  }
  async function request(action,ticket=action){
    const result=await fetch("/updates/"+action,{method:"POST",headers:{"X-AgentBase":ticket},cache:"no-store",redirect:"error"});
    if(!result.ok)throw Error();return result.json();
  }
  function error(){
    note.textContent="Denetim tamamlanamadı. Yerel bağlantıyı kontrol edip bölümü yeniden aç.";
  }
  function integrity(target,lib){
    target.append(heading("Global dosya bütünlüğü"));
    for(const [provider,info] of Object.entries(lib.providers)){
      target.append(pair(providerName(provider),info.skills+" beceri · "+info.agents+" uzman",info.ok?"good":"warn"));
      if(info.issues.length){
        const d=element("details");
        d.append(element("summary",info.issues.length+" eksik veya değişmiş kayıt"),p(info.issues.join(" · ")));target.append(d);
      }
    }
    target.append(p("SHA-256 eşleşmesi kurulu dosyaları doğrular. Kod davranışı ve araç izinleri ayrıca incelenir."));
  }
  function security(target,lib,seq){
    integrity(target,lib);
    target.append(heading("Değişiklik incelemesi"),p("HEAD ile indeks ve çalışma dosyalarını yerelde karşılaştırır. Yalnız kontrol başlıkları ve sayılar gösterilir."));
    if(!lib.projects.length)target.append(p("Kayıtlı, erişilebilir ve benzersiz isimli bir proje gerekli."));
    for(const project of lib.projects){
      const area=element("section",null,"checkProject");
      const btn=button(project.name+" · İncele","invoke",async()=>{
        btn.disabled=true;btn.textContent="İnceleniyor…";
        try{
          const result=await request("review",project.ticket);
          if(seq!==requestId)return;
          const label={clean:"İçerik farkı yok",review:result.changed+" değişiklik",unavailable:"İnceleme yapılamadı"}[result.state];
          area.replaceChildren(pair(project.name,label,result.state==="unavailable"?"warn":""));
          if(result.state==="unavailable")area.append(p("Git kökünü, bağlantıları ve kapsam sınırlarını kontrol et."));
          for(const control of result.controls){
            const d=element("details");
            d.append(element("summary",control.title),p("İzinli · "+control.allowed),p("Ret · "+control.denied));area.append(d);
          }
          if(result.controls.length)area.append(p("Kanıt bekleniyor. Proje kökünde rapor şablonunu al."),element("code","agentbase security review --template"));
        }catch{if(seq===requestId){error();btn.textContent="Güvenlik bölümünü yeniden aç"}}
      });
      area.append(btn);target.append(area);
    }
    note.textContent="İnceleme → İzole test → Bağımsız doğrulama. Bu görünüm test çalıştırmaz ve güvenlik onayı vermez.";
  }
  function sources(target,lib,seq){
    target.append(heading("23 ek beceri"),pair("Codex ve Claude",labels[lib.auto],lib.auto==="active"?"good":"warn"));
    for(const [name,host] of Object.entries(lib.providers))target.append(pair(providerName(name),host.optionalSkills+" / 23 doğrulandı"));
    if(lib.ticket){
      const automatic=lib.mode==="automatic";
      const btn=button(automatic?"Otomatik seçimi aç":"Yalnız adıyla çağır","invoke",()=>{
        const ask=element("div",null,"ask");
        const confirm=button("Yedekle ve uygula","invoke",async()=>{
          confirm.disabled=true;cancel.disabled=true;
          try{
            await request(lib.mode,lib.ticket);
            if(seq===requestId)await select("source",false,"Ayarlar kaydedildi. Yeni oturumlarda geçerli.");
          }catch{if(seq===requestId)error()}
        });
        const cancel=button("Vazgeç","",()=>{ask.replaceWith(btn);btn.focus()});
        ask.append(p("İki aracın seçim ayarları güncellenecek. İzinler ve proje dosyaları korunacak."),cancel,confirm);
        btn.replaceWith(ask);cancel.focus();
      });
      target.append(btn);
    }
    target.append(heading("Beceri kaynakları"),p("Sabit sürümleri GitHub ile karşılaştır. Denetim hiçbir şey kurmaz. Yeni sürümler inceleme ve test sonrasında pakete alınır."));
    target.append(button("GitHub’ı denetle","invoke",()=>select("source",true)));
    const states={current:"Güncel",available:"Yeni sürüm",offline:"Erişilemedi",unchecked:"Denetlenmedi"};
    for(const row of lib.sources){
      const entry=element("section",null,"sourceEntry");
      entry.append(pair(row.name,states[row.status],row.status==="current"?"good":row.status==="unchecked"?"":"warn"));
      const link=element("a",row.repo+" · "+row.revision.slice(0,7));
      link.href="https://github.com/"+row.repo+"/tree/"+row.revision;link.target="_blank";link.rel="noopener noreferrer";
      entry.append(link,p(row.reference?"Yöntem referansı · kurulum yok":row.count+" özgün beceri"));
      if(row.compare){
        const cmp=element("a","Değişiklikleri incele → "+row.latest.slice(0,7));
        cmp.href=row.compare;cmp.target="_blank";cmp.rel="noopener noreferrer";entry.append(cmp);
        if(row.changedFiles.length)entry.append(p(row.changedFiles.join(" · ")+(row.truncated?" …":"")));
      }
      target.append(entry);
    }
    note.textContent="Otomatik seçim, araç izinlerini genişletmez. Dış betikler kendiliğinden çalıştırılmaz.";
  }
  function design(target){
    const result=agentBaseDesignCheck();
    const checks={overflow:"Yatay taşma",language:"Sayfa dili",heading:"Ana başlık",duplicate:"Yinelenen kimlik",
      label:"Kontrol adı",alt:"Görsel açıklaması",broken:"Görsel yükleme",target:"24 px hedef",order:"Sekme sırası",motion:"Sürekli hareket"};
    target.append(heading("Ofisin mevcut görünümü"),p(result.width+" × "+result.height+" px · "+result.controls+" görünür kontrol"),
      button("Yeniden ölç","invoke",()=>select("design")));
    for(const [id,title] of Object.entries(checks)){
      const num=result.issues[id],skip=id==="motion"&&!result.reduced;
      target.append(pair(title,skip?"Azaltılmış hareket kapalı":num?num+" uyarı":"Uyarı yok",skip?"":num?"warn":"good"));
    }
    target.append(heading("Başka projelerde"),p("Yerel tarayıcı testine ölçüm kodunu ekle. Dar ve geniş ekranları, ayrıca azaltılmış hareketi denetle."),
      element("code","agentbase design --script"));
    note.textContent="Hızlı kontrol · Kontrast, klavye akışı, okunaklılık ve ürün kimliğini ayrıca gözden geçir.";
  }
  async function select(id,onlineCheck=false,notice=""){
    const seq=++requestId;page=id;
    for(const item of pages){
      $(item+"Page").hidden=item!==id;
      $(item+"View").setAttribute("aria-pressed",item===id);
    }
    $("insightBody").scrollTop=0;note.textContent="";
    if(id==="live"){live();return}
    const target=$(id+"Page");target.replaceChildren();
    if(id==="design"){design(target);return}
    if(!data?.updates){target.append(p("Bu bölüm için yönetilen ofisi aç."));return}
    note.textContent=onlineCheck?"GitHub kaynakları denetleniyor…":"Kurulum doğrulanıyor…";
    try{
      const lib=await request(onlineCheck?"sources":"library");
      if(seq!==requestId)return;
      if(id==="security")security(target,lib,seq);else sources(target,lib,seq);
      if(notice)note.textContent=notice;
    }catch{if(seq===requestId)error()}
  }
  function open(){
    selectedKey=agent?key(agent):"";
    dialog.showModal();select("live");
  }
  for(const id of pages)$(id+"View").onclick=()=>select(id);
  $("showInsights").onclick=trail.onclick=open;
  dialog.onclose=()=>{requestId++};
  dialog.onclick=e=>{if(e.target===dialog&&e.clientX<dialog.getBoundingClientRect().left)dialog.close()};
  window.officeInsights={update};
  if(data)render();
})();
