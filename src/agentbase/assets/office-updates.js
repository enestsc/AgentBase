"use strict";

(() => {
  const panel=$("updates"), apply=$("applyUpdates"), undo=$("undoUpdates"), refresh=$("checkUpdates");
  const message=$("updateStatus"), list=$("updateList");
  let plan, busy=false;
  const channels={
    current:"GitHub · main güncel",
    available:"GitHub · main üzerinde testleri geçen yeni sürüm hazır. Dosya sayıları kurulum sırasında belirlenir.",
    offline:"GitHub'a ulaşılamadı. Kurulu sürümle eşitleyebilirsin.",
    pending:"GitHub denetimleri tamamlanmadı veya başarısız oldu. Kurulu sürüm kullanılacak.",
    diverged:"Sürüm geçmişi uyuşmuyor. Kurulu sürüm kullanılacak.",
    local:"Yerel sürümle eşitleme"
  };
  const reasons={
    edited:"Yerel düzenleme var", busy:"Yazma kilidi var",
    missing:"Kurulum bulunamadı", invalid:"Dosyalar doğrulanamadı",
    tasks:"Projenin görev planı doğrulanamadı", pinned:"Yerel CLI veya sürüm sabitlemesi bulundu",
    compatibility:"Proje uyumsuzluğu nedeniyle mevcut CLI korundu",
    global:"Önce global kurulumu denetle",review:"Proje kökünde agentbase update --dry-run ile denetle",
    ambiguous:"Aynı isimde projeler var. Proje kökünden yönet."
  };
  const labels={current:"Güncel",ready:"Güncellenecek",updated:"Güncellendi",restored:"Geri alındı",blocked:"Atlandı"};
  const failures={
    account:"Windows kullanıcı hesabı doğrulanamadı. Ofisi aynı kullanıcı hesabından aç.",
    expired:"Önizleme değişti veya süresi doldu. Yeniden denetle.",
    busy:"Başka bir güncelleme sürüyor. Biraz sonra yeniden denetle.",
    failed:"İşlem doğrulanamadı. Son durumu görmek için yeniden denetle."
  };
  function show(report, preview){
    const newer=preview&&!!report.candidate;
    const rev=report.revision?" · "+report.revision.slice(0,7):"";
    $("buildName").textContent="AgentBase "+report.version+rev+(newer?" → "+report.candidate.slice(0,7):"");
    $("channel").textContent=preview?channels[report.channel]:report.restart?"Ofis yeniden başlatılıyor…":"İşlem sonucu";
    const projects=report.rows.filter(r=>!r.global).length;
    $("targetCount").textContent=[report.rows.some(r=>r.global)?"Global":"",projects+" proje"].filter(Boolean).join(" ve ");
    list.replaceChildren();
    for(const row of report.rows){
      const li=element("li");
      li.dataset.state=row.state;
      const info=element("div");
      const title=row.global?"Global kurulum":row.name;
      info.append(element("b",title),element("small",reasons[row.reason]||
        (row.global?"Codex ve Claude · Roller ve beceriler":"Projeye özel AgentBase dosyaları")));
      const status=newer&&row.state!=="blocked"?"Denetlenecek":
        preview&&row.state==="blocked"?"Korunacak":
        row.state==="ready"?row.count+" dosya":labels[row.state]+(row.count?" · "+row.count+" dosya":"");
      li.append(glyph(row.global?"layers":"folder"),info,element("span",status));
      list.append(li);
    }
    const blocked=report.rows.filter(r=>r.state==="blocked").length;
    const changed=report.rows.filter(r=>["updated","restored"].includes(r.state)).length;
    const ready=report.rows.some(r=>r.state==="ready");
    const globalBlocked=newer&&blocked>0;
    const note=globalBlocked?"Yeni sürüm için önce işaretli kurulumları denetle.":
      preview?(newer||ready?"Değişikliklerden önce yedek alınacak.":blocked?"Uygulanabilir değişiklik yok.":"Tüm kurulumlar eşleşiyor."):
        changed+" kurulum değişti.";
    message.textContent=note+(blocked?" "+blocked+(preview?" kurulum korunacak.":" kurulum atlandı."):"");
    message.dataset.tone=blocked?"warning":"ok";
    apply.disabled=!preview||(!newer&&!ready)||globalBlocked;
    apply.lastChild.textContent=preview?"Tümünü güncelle":"Yeniden denetle";
    if(!preview)apply.disabled=!!report.restart;
    undo.hidden=!preview||!report.backup;
    if(report.backup){
      undo.title="Yedek · "+new Date(Number(report.backup.slice(0,13))).toLocaleString("tr-TR");
      $("undoDetails").textContent=undo.title+" · "+report.backupNames.join(", ");
    }
  }
  function confirmUndo(open){
    $("undoPrompt").hidden=!open;
    undo.hidden=open||!plan?.backup;
    apply.hidden=open;
    if(open)$("cancelUndo").focus();
  }
  async function request(action){
    if(busy||(!plan&&action!=="preview"))return;
    busy=true;
    const key=action==="preview"?"preview":plan.ticket;
    plan=null;
    confirmUndo(false);
    refresh.disabled=apply.disabled=true;
    $("projectView").disabled=true;
    message.dataset.tone="";
    message.textContent=action==="preview"?"Global kurulum ve projeler denetleniyor…":action==="undo"?"Yedek geri yükleniyor…":"Dosyalar denetleniyor ve güncelleniyor…";
    panel.setAttribute("aria-busy","true");
    if(action==="preview"){
      list.replaceChildren();
      $("buildName").textContent="AgentBase";
      $("channel").textContent="Sürüm denetleniyor…";
      $("targetCount").textContent="";
    }
    try{
      const res=await fetch("/updates/"+action,{method:"POST",headers:{"X-AgentBase":key},cache:"no-store",redirect:"error"});
      const result=await res.json();
      if(!res.ok)throw Error(result.error);
      if(action==="preview")plan=result;
      show(result,action==="preview");
      if(result.restart){
        try{sessionStorage.setItem("office-updated","1")}catch{ /* Storage is optional. */ }
        reconnect(result.revision);
      }
    }catch(err){
      message.dataset.tone="warning";
      message.textContent=failures[err.message]||"Ofise ulaşılamadı. Bağlantıyı kontrol edip yeniden denetle.";
      $("channel").textContent="İşlem tamamlanamadı";
      apply.disabled=false;
      apply.lastChild.textContent="Yeniden denetle";
    }finally{
      busy=false;
      panel.removeAttribute("aria-busy");
      refresh.disabled=$("projectView").disabled=false;
    }
  }
  async function reconnect(revision){
    for(let i=0;i<20;i++){
      await new Promise(resolve=>setTimeout(resolve,600));
      try{
        const res=await fetch("/state",{cache:"no-store",signal:AbortSignal.timeout(3500)});
        if(res.ok&&(await res.json()).build===revision){location.reload();return}
      }catch{ /* The replacement process is starting. */ }
    }
    message.textContent="Ofis henüz bağlanmadı. agentbase-office ile yeniden açabilirsin.";
  }
  const installs=$("installations"), status=$("scanStatus"), prompt=$("sharePrompt");
  let chosen, origin;
  function cancel(){
    chosen=null;
    prompt.hidden=true;
    installs.inert=false;
  }
  function confirm(row,btn){
    chosen=row;
    origin=btn;
    $("shareTitle").textContent=row.name+" · Globale geçilsin mi?";
    $("shareNote").textContent=row.copies+" dosya yedeklenip projeden kaldırılacak. Git bunları silinmiş gösterebilir. Diğer bilgisayarlarda global kurulum ve uyumlu CLI gerekir."+
      (row.model==="role"?" Doğrudan çağrıda modeli araç seçer. Görevlerde rol önerileri korunur.":"");
    prompt.hidden=false;
    installs.inert=true;
    status.textContent="";
    $("cancelShare").focus();
  }
  function renderProjects(data,notice,recent){
    $("globalRuntime").textContent="Global CLI "+data.version+(data.revision?" · "+data.revision.slice(0,7):"");
    const route=$("routingState");
    const states={active:"açık",off:"kapalı",blocked:"kontrol gerekli",pending:"güncelleme bekliyor"};
    route.textContent="Otomatik yönlendirme "+states[data.routing];
    route.dataset.tone=data.routing==="blocked"?"warning":"";
    const checks=$("globalChecks");
    checks.replaceChildren();
    for(const [id,name] of [["codex","Codex"],["claude","Claude"]]){
      const badge=element("span",name+(data.global[id]?" · Beceriler ve roller hazır":" · Kontrol gerekli"));
      if(!data.global[id])badge.dataset.tone="warning";
      checks.append(badge);
    }
    const count=data.rows.filter(r=>r.registered).length;
    $("projectCount").textContent=count+" kayıtlı · "+(data.rows.length-count)+" yeni";
    installs.replaceChildren();
    let selected;
    for(const row of data.rows){
      const item=element("li"), name=element("b",row.name);
      name.prepend(glyph("folder"));
      item.append(name);
      const shared=row.layout==="shared";
      const providers=(row.providers||[]).map(p=>(p==="codex"?"Codex":"Claude")+(row.access[p]?"":" (eksik)")).join(" ve ");
      item.append(element("p",[row.registered?"Kayıtlı":"Yeni bulundu",providers].filter(Boolean).join(" · ")));
      if(row.layout){
        const cli=row.cli==="local"?"Yerel CLI":"Global CLI"+(row.revision?" "+row.revision.slice(0,7):"");
        item.append(element("p",cli+(row.compatibility==="compatible"?" · Uyumlu":" · Kontrol gerekli"),"runtime"));
        item.append(element("p",shared?"Global beceriler ve ajanlar":row.copies+" yerel dosya",shared&&!row.reason?"shared":""));
        const limits=row.delegation==="restricted"?"Alt ajan kısıtlı":"Alt ajanlar izne bağlı";
        const execution=row.execution.mode==="sequential"?"Sıralı":"En fazla "+row.execution.max_concurrency+" eşzamanlı";
        item.append(element("p",limits+" · "+execution,"delegation"));
      }
      if(row.reason){
        const note=element("p",reasons[row.reason]||"Kontrol gerekli");
        note.dataset.tone="warning";
        item.append(note);
      }
      if(row.ticket){
        const btn=element("button",row.action==="share"?"Globale geç":"Güncellemelere ekle");
        btn.setAttribute("aria-label",row.name+" · "+btn.textContent);
        btn.onclick=()=>row.action==="share"?confirm(row,btn):scan(row);
        item.append(btn);
      }
      installs.append(item);
      if(recent===row.name)selected=item;
    }
    if(!data.rows.length)installs.append(element("li","Bu konumlarda kurulu proje bulunamadı."));
    status.dataset.tone=data.limited?"warning":notice?"ok":"";
    status.textContent=(notice||"Tarama dosyaları değiştirmez. Yalnızca kayıtlı projeler toplu güncellenir.")+
      (data.limited?" Tarama sınırına ulaşıldı.":"");
    if(selected)selected.scrollIntoView({block:"nearest"});
  }
  async function projectRequest(action,key){
    const res=await fetch("/updates/"+action,{method:"POST",headers:{"X-AgentBase":key},cache:"no-store",redirect:"error"});
    const result=await res.json();
    if(!res.ok)throw Error(result.error);
    return result;
  }
  async function scan(row){
    if(busy)return;
    busy=true;
    cancel();
    plan=null;
    refresh.disabled=$("updateView").disabled=true;
    installs.inert=true;
    panel.setAttribute("aria-busy","true");
    status.dataset.tone="";
    status.textContent=row?"Kurulum doğrulanıyor…":"Kurulu projeler aranıyor…";
    let notice="";
    try{
      if(row){
        await projectRequest(row.action,row.ticket);
        notice=row.name+(row.action==="share"?" globale geçti. Geri almak için Güncellemeler bölümünü aç.":" güncellemelere eklendi.");
      }
      renderProjects(await projectRequest("projects","projects"),notice,row?.name);
    }catch(err){
      installs.replaceChildren();
      $("projectCount").textContent="";
      $("globalChecks").replaceChildren();
      $("globalRuntime").textContent="Global CLI";
      $("routingState").textContent="";
      status.dataset.tone="warning";
      status.textContent=notice+" "+(failures[err.message]||failures.failed);
    }finally{
      panel.removeAttribute("aria-busy");
      busy=installs.inert=refresh.disabled=$("updateView").disabled=false;
      if(row)status.focus();
    }
  }
  function view(projects){
    if(busy)return;
    cancel();
    $("projectPage").hidden=!projects;
    $("updatePage").hidden=projects;
    $("projectView").setAttribute("aria-pressed",String(projects));
    $("updateView").setAttribute("aria-pressed",String(!projects));
    if(projects)scan();else request("preview");
  }
  $("projectView").onclick=()=>view(true);
  $("updateView").onclick=()=>view(false);
  $("cancelShare").onclick=()=>{cancel();origin.focus()};
  $("acceptShare").onclick=()=>scan(chosen);
  panel.oncancel=e=>{if(chosen){e.preventDefault();cancel();origin.focus()}};
  function open(){
    panel.showModal();
    view(false);
  }
  $("showUpdates").onclick=open;
  refresh.onclick=()=>view(!$("projectPage").hidden);
  apply.onclick=()=>request(plan?"apply":"preview");
  undo.onclick=()=>confirmUndo(true);
  $("acceptUndo").onclick=()=>request("undo");
  $("cancelUndo").onclick=()=>{confirmUndo(false);undo.focus()};
  panel.onclick=e=>{if(e.target===panel&&e.clientX<panel.getBoundingClientRect().left)panel.close()};
  try{
    if(sessionStorage.getItem("office-updated")){
      sessionStorage.removeItem("office-updated");
      open();
    }
  }catch{ /* Storage is optional. */ }
})();
