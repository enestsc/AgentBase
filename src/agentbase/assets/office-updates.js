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
    missing:"Kurulum bulunamadı", invalid:"Dosyalar doğrulanamadı"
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
    const globalBlocked=newer&&report.rows[0].state==="blocked";
    const note=globalBlocked?"Yeni sürüm için önce global kurulumdaki sorunu gider.":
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
      refresh.disabled=false;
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
  function open(){
    panel.showModal();
    if(!busy)request("preview");
  }
  $("showUpdates").onclick=open;
  refresh.onclick=()=>request("preview");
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
