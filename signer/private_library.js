// V0ID.ONLINE — local app library; credentials never enter browser storage.
let voidLibrary = {apps:[],connected:false}, voidBusy = false, voidNote = "", voidSelection = null;
let voidLastAttempt = 0;
const voidRefreshInterval = 180000, voidPublicRefreshInterval = 900000;
async function voidCall(action, payload={}, background=false) {
  if (voidBusy) return false;
  voidBusy=true;
  if(action==="sync") voidLastAttempt=Date.now();
  if(!background){voidNote="Working…";render();}
  try {
    const response=await fetch(T+"/api/void-library", {method:"POST",headers:{"Content-Type":"application/json","X-V0ID-Request":"1"},body:JSON.stringify({action,...payload}),cache:"no-store"});
    const result=await response.json();
    if(!result.ok) throw Error(result.message||"Request failed.");
    const {ipa, choices, choiceId, ...library}=result;
    voidLibrary=library;
    voidNote=result.catalogError || (result.partialScan?"Some repositories could not be scanned. Saved builds remain available.":"") || result.message || "";
    if(choices){
      voidSelection={id:choiceId,members:choices};
      push({kind:"voidarchive"});
    }
    if(ipa) push({kind:"local",ipa});
    return true;
  } catch(e) {voidNote=e.message||"Could not connect.";return false;}
  finally {voidBusy=false;if(!background || !document.activeElement?.matches("input,textarea,select"))render();}
}
async function voidEnableUpdates(){
  const input=document.getElementById("voidUpdateToken"), token=input?.value.trim();
  if(!token)return;
  input.value="";
  if(await voidCall("enable_updates",{token})) await voidCall("sync");
}
function voidDownload(el,action){voidCall(action,{id:el.dataset.id})}
function voidChooseArchive(){
  const i=Number(document.getElementById("voidArchiveSelect")?.value);
  if(voidSelection && Number.isInteger(i) && voidSelection.members[i])voidCall("download",{id:voidSelection.id,member:voidSelection.members[i]});
}
function voidSearch(){
  const query=(document.getElementById("voidSearch")?.value||"").trim().toLowerCase();
  let count=0;
  document.querySelectorAll(".void-app-row").forEach(row=>{
    row.hidden=!!query && !row.textContent.toLowerCase().includes(query);
    if(!row.hidden)count++;
  });
  const no=document.getElementById("voidNoResults");
  if(no)no.hidden=count>0 || !query;
}
function voidSize(bytes){
  if(!Number.isFinite(bytes)||bytes<=0)return "";
  return bytes>=1073741824?(bytes/1073741824).toFixed(1)+" GB":bytes>=1048576?(bytes/1048576).toFixed(1)+" MB":Math.ceil(bytes/1024)+" KB";
}
function voidTime(value){
  if(!value)return "Not synced yet";
  return new Date(value*1000).toLocaleTimeString([], {hour:"numeric",minute:"2-digit"});
}
async function voidInstallNull(){
  if(voidLibrary.featured?.updating || (S?.task && !S.task.done)) return;
  const result=await act("ipa_fetch",{source:"null_latest"});
  if(!result.ok) toast(result.message,true);
}
function voidFeatured(){
  const f=voidLibrary.featured||{};
  const locked=f.updating || (S?.task&&!S.task.done);
  const version=f.available?"Version "+esc(f.version)+" · Build "+esc(f.build):"Tor browser for iPhone";
  const summary=f.updating?"Checking and updating NULL…":f.notice?esc(f.notice):
      voidLibrary.paused?"Auto-updates paused. Install checks GitHub.":f.available?"Tor only · Updated automatically":"Waiting for a verified Tor build.";
  return `<section class="void-feature">
    <div class="void-feature-meta"><span>NULL BROWSER</span><span class="void-live"><i class="${f.available&&!f.notice?"":"offline"}"></i> Tor</span></div>
    <div class="void-feature-main"><div class="void-null-icon">N<span>.</span></div><div><h2>NULL</h2><p>${version}</p></div></div>
    <p class="void-feature-copy" role="status">${summary}</p>
    <div class="void-actions"><button class="void-primary" ${locked?"disabled":""} onclick="voidInstallNull()">${f.updating?"Updating…":"Install NULL"}</button></div></section>`;
}
async function voidInstallPlay(){
  if(voidLibrary.play?.updating || (S?.task && !S.task.done)) return;
  const result=await act("ipa_fetch",{source:"play_latest"});
  if(!result.ok) toast(result.message,true);
}
function voidPlayFeatured(){
  const f=voidLibrary.play||{};
  const locked=f.updating || (S?.task&&!S.task.done);
  const version=f.available?"Version "+esc(f.version)+" · Build "+esc(f.build):"PC game runtime for iPhone";
  const summary=f.updating?"Checking and updating v0id Play…":f.notice?esc(f.notice):
      voidLibrary.paused?"Auto-updates paused. Install checks GitHub.":f.available?"Latest verified developer preview":"Waiting for a public IPA build.";
  return `<section class="void-feature void-play-feature">
    <div class="void-feature-meta"><span>V0ID PLAY</span><span class="void-live"><i class="${f.available&&!f.notice?"":"offline"}"></i> Preview</span></div>
    <div class="void-feature-main"><div class="void-null-icon void-play-icon" aria-hidden="true">P<span>.</span></div><div><h2>v0id Play</h2><p>${version}</p></div></div>
    <p class="void-feature-copy" role="status">${summary}</p>
    <div class="void-actions"><button class="void-primary" ${locked?"disabled":""} onclick="voidInstallPlay()">${f.updating?"Updating…":"Install v0id Play"}</button></div></section>`;
}
function voidRow(a){
  const latest=a.latest,saved=a.downloaded,update=latest&&saved&&latest.id!==saved.artifactId,archive=a.source==="archive",locked=voidBusy?"disabled":"";
  const title=saved?.name||a.name;
  const meta=[a.repo?.split("/").pop(),a.source==="blob"?"Repository":a.source==="release"?"Release":archive?"Actions archive":a.platform,voidSize(latest?.bytes||saved?.bytes)].filter(Boolean).join(" · ");
  const state=a.error|| (a.stale?"Refresh required":update?"Update available":saved?"Downloaded":latest?(archive?"Inspect for IPA":"Ready to sign"):"Not available");
  const button=latest&&!a.stale&&!a.error?`<button class="void-get" ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'download')">${a.platform==="Windows"?"Get ZIP":archive?"Inspect":update?"Update":"Get"}</button>`:"";
  return `<article class="void-app-row"><div class="void-app-icon ${archive?"void-archive-icon":""}">${esc(String(title||"?").slice(0,1).toUpperCase())}</div><div class="void-row-copy"><h3>${esc(title||"Untitled")}</h3><p>${esc(meta)}</p><span class="${update?"void-update-label":"void-row-status"}">${esc(state)}</span></div><div class="void-row-actions">${button}${saved&&a.platform!=="Windows"?`<button class="void-text" ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'stage')">Review</button>`:""}</div></article>`;
}
function voidDashboard(nested=false){
  const paired=!!S?.setup?.paired;
  return `<section class="void-dash ${nested?"void-nested":"void-root"}">
    <header class="void-head"><img src="icon.png" alt=""><div><h1>v0id<span>.online</span></h1><p>IPA signer</p></div><button class="void-settings" aria-label="Settings" onclick="push({kind:'voidupdates'})">⚙</button></header>
    <div class="void-overview"><div><span class="void-kicker">DEVICE</span><strong class="void-live"><i class="${paired?"":"offline"}"></i>${paired?"Paired":"Setup required"}</strong></div><div><span class="void-kicker">MY APPS</span><strong>${(S?.installed||[]).length}</strong></div><div><span class="void-kicker">VERSION</span><strong>${esc(voidLibrary.build||"—")}</strong></div></div>
    ${!paired?`<button class="void-setup-cta" onclick="push({kind:'voidonboarding'})"><span><b>Finish device setup</b><small>Pair this device and choose a signing identity.</small></span><span aria-hidden="true">›</span></button>`:""}
    <div class="void-toolbar"><button class="void-primary" onclick="push({kind:'addipa'})">+ Import IPA</button><button class="void-secondary" onclick="actShown('refresh_all')">Refresh apps</button></div>
    ${voidFeatured()}
    ${voidPlayFeatured()}
    <footer class="void-footer"><button class="void-text" onclick="actShown('add_home',{app:''})">Add to Home Screen</button><button class="void-text" onclick="push({kind:'voidupdates'})">Settings</button></footer>
  </section>`;
}
VIEWS.home_featured=()=>voidDashboard();
VIEWS.voidapps=()=>pageHtml("Signer",voidDashboard(true));
VIEWS.voidbuilds=()=>{
  const apps=(voidLibrary.apps||[]).filter(a=>a.id!=="null-ios");
  const ready=apps.filter(a=>a.platform==="iOS"||a.likelyIPA),archives=apps.filter(a=>a.source==="archive"&&!a.likelyIPA),desktop=apps.filter(a=>a.platform==="Windows");
  const connected=voidLibrary.connected,locked=voidBusy?"disabled":"";
  return pageHtml("Builds",`<div class="void-dash void-nested">
    <section class="void-section"><div class="void-section-heading"><div><h2>GitHub builds</h2><p>${connected?(voidLibrary.publicMode?"Public GitHub":"GitHub")+" · "+voidTime(voidLibrary.syncedAt):"Loading library…"}</p></div><button class="void-get" ${locked} onclick="${connected?"voidCall('sync')":"push({kind:'voidupdates'})"}">${voidBusy?"Syncing…":connected?"Sync":"Connect"}</button></div>
      <input id="voidSearch" type="search" autocomplete="off" placeholder="Search apps and builds" aria-label="Search library" oninput="voidSearch()">
      ${voidNote?`<p class="void-notice" role="status">${esc(voidNote)}</p>`:""}
      <div class="void-app-list">${ready.length?ready.map(voidRow).join(""):`<div class="void-empty">${connected?"No additional IPA sources yet.":"Your bundled and local apps are available now."}</div>`}</div>
      ${archives.length?`<details class="void-extra"><summary>Other build archives · ${archives.length}</summary><div class="void-app-list">${archives.map(voidRow).join("")}</div></details>`:""}
      ${desktop.length?`<details class="void-extra"><summary>Desktop builds · ${desktop.length}</summary><div class="void-app-list">${desktop.map(voidRow).join("")}</div></details>`:""}
      <p id="voidNoResults" hidden class="void-empty">No matching builds.</p>
    </section>
  </div>`);
};
VIEWS.voidonboarding=()=>pageHtml("Set up your device",`
  <div class="void-panel"><h2>Your device, your trust</h2><p>Each device needs its own verified pairing record. No shared pairing keys are included.</p></div>
  <div class="void-panel"><h2>1. Device pairing</h2><p>For mobile data, reuse your own verified pairing or import your own pairing file. A new trust record requires the Wi-Fi pairing flow with this engine.</p><button class="void-primary" onclick="push({kind:'voidcellular'})">Use cellular setup</button><button onclick="addClashMiProfile()">Add loopback profile</button>
  <button onclick="startPairing()">Start new Wi-Fi pairing</button></div>
  <div class="void-panel"><h2>2. Signing identity</h2><p>Use an authorized certificate and matching provisioning profile, or your own Apple developer account in the device setup.</p><button onclick="push({kind:'enterprise'})">Import certificate</button></div>
  <div class="void-panel"><h2>3. Sign an app</h2><p>Import an IPA or install NULL or v0id Play from Home.</p><button class="void-primary" onclick="push({kind:'voidapps'})">Open signer</button></div>`);
VIEWS.voidarchive=()=>pageHtml("Choose an IPA",`<div class="void-panel"><h2>Multiple apps in this archive</h2><p>Choose which package to review.</p><select id="voidArchiveSelect" aria-label="IPA">${(voidSelection?.members||[]).map((m,i)=>`<option value="${i}">${esc(m)}</option>`).join("")}</select><button class="void-primary" onclick="voidChooseArchive()">Download &amp; review</button></div>`);
VIEWS.voidupdates=()=>pageHtml("Settings",`
  <div class="void-panel"><div class="void-setting-title"><h2>GitHub</h2><span class="void-live"><i class="${voidLibrary.connected?"":"offline"}"></i>${voidLibrary.privateConnected?"Private access":"Public access"}</span></div>
  <button onclick="push({kind:'voidbuilds'})">Browse builds</button>
  ${voidLibrary.privateConnected?`<p>When enabled, private builds sync on launch and every three minutes while this view is active. Your credential is not displayed.</p><button onclick="voidCall('sync')">Sync now</button><button onclick="voidCall('disconnect')">Disconnect private access</button>`:`<p>No account or token is needed for public releases. When enabled, public discovery checks on launch and every fifteen minutes while open. GitHub limits anonymous requests.</p><button onclick="voidCall('sync')">Sync now</button><details class="void-extra"><summary>Optional private repositories</summary><p>Only connect if you also want to access authorized private repositories or Actions archives.</p><input id="voidUpdateToken" type="password" placeholder="Optional read-only token" autocomplete="off" autocapitalize="off" spellcheck="false"><button class="void-primary" ${voidBusy?"disabled":""} onclick="voidEnableUpdates()">Connect private access</button></details>`}
  ${voidNote?`<p role="status">${esc(voidNote)}</p>`:""}</div>
  <div class="void-panel"><h2>Application updates</h2><p>Installed build ${esc(voidLibrary.build||"—")} · ${voidLibrary.paused?"Automatic checks paused":"Automatic checks enabled"}</p>
  <p>${voidLibrary.paused?"Only manual GitHub requests are enabled. Resume checks and relaunch to update.":"Each fresh launch checks GitHub for a verified release. Pausing also stops automatic library sync. Manual sync remains available."}</p>
  <button ${voidBusy?"disabled":""} onclick="voidCall('set_pause',{paused:${!voidLibrary.paused}})">${voidLibrary.paused?"Resume":"Pause"} automatic checks</button></div>
  <div class="void-panel"><h2>Device &amp; signing</h2><p>Pair locally, then choose a valid certificate or Apple developer identity.</p><button onclick="push({kind:'voidonboarding'})">Device setup</button></div>`);
let voidNullAttempt=0;
async function voidRefreshTor(){
  if(voidBusy || document.hidden || voidLibrary.paused) return;
  if(voidLibrary.featured?.updating || voidLibrary.play?.updating){
    await voidCall("state",{},true);
  }else if(Date.now()-voidNullAttempt>=300000){
    voidNullAttempt=Date.now();
    await voidCall("null_sync",{},true);
  }
}
async function voidInitial(){
  await voidRefreshTor();
  if(await voidCall("state",{},true) && voidLibrary.connected && !voidLibrary.paused && !document.hidden) await voidCall("sync",{automatic:true},true);
}
function voidAutoRefresh(){
  if(voidLibrary.connected && !voidLibrary.paused && !voidBusy && !document.hidden && Date.now()-voidLastAttempt>=(voidLibrary.publicMode?voidPublicRefreshInterval:voidRefreshInterval) && !document.activeElement?.matches("input,textarea,select")) voidCall("sync",{automatic:true},true);
}
setTimeout(voidInitial,700);
setInterval(voidAutoRefresh,15000);
setInterval(voidRefreshTor,3000);
document.addEventListener("visibilitychange",()=>{if(!document.hidden)voidRefreshTor()});
document.addEventListener("visibilitychange",voidAutoRefresh);

document.addEventListener("visibilitychange",()=>{
  if(document.hidden){
    for(const field of document.querySelectorAll('input[type="password"], #voidSearch, #swpw')) field.value="";
    if(document.getElementById("voidSearch")) voidSearch();
    if(typeof cur==="function" && typeof S!=="undefined" && S){
      const screen=cur();
      if(screen && "pass" in screen) screen.pass="";
      if(screen && "pw" in screen) screen.pw="";
    }
  }
});
