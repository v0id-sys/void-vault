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
async function voidInstallPlay(){
  if(voidLibrary.play?.updating || (S?.task && !S.task.done)) return;
  const result=await act("ipa_fetch",{source:"play_latest"});
  if(!result.ok) toast(result.message,true);
}
function voidFeature(game) {
  const f=(game?voidLibrary.play:voidLibrary.featured)||{}, name=game?"ARES":"NULL";
  const locked=f.updating || !!(S?.task && !S.task.done);
  const details=f.available?[f.version?"v"+f.version:"",f.build?"Build "+f.build:"",voidSize(f.bytes)].filter(Boolean).join(" · "):"";
  const notice=f.updating?"Checking release…":f.notice || (f.available?"":"No verified release cached");
  return `<article class="void-feature ${game?"void-play-feature":"void-null-feature"}" aria-label="${name}">
    <div class="void-hero-copy"><h3>${name}</h3><p>${game?"PC game emulator":"Private Tor browser"}</p>
    ${details?`<div class="void-meta">${esc(details)}</div>`:""}
    <button class="void-primary" ${locked?"disabled":""} onclick="${game?"voidInstallPlay":"voidInstallNull"}()">${ic("dl")}${f.updating?"Checking…":"Install "+name}</button></div>
    ${notice?`<div class="void-state" role="status">${esc(notice)}</div>`:""}
  </article>`;
}
function voidFeatured(){return voidFeature(false)}
function voidPlayFeatured(){return voidFeature(true)}
function voidRow(a){
  const latest=a.latest,saved=a.downloaded,update=latest&&saved&&latest.id!==saved.artifactId,archive=a.source==="archive",locked=voidBusy?"disabled":"";
  const title=saved?.name||a.name;
  const meta=[a.repo?.split("/").pop(),a.source==="blob"?"Repository":a.source==="release"?"Release":archive?"Actions archive":a.platform,voidSize(latest?.bytes||saved?.bytes)].filter(Boolean).join(" · ");
  const state=a.error|| (a.stale?"Refresh required":update?"Update available":saved?"Downloaded":latest?(archive?"Inspect for IPA":"Ready to sign"):"Not available");
  const button=latest&&!a.stale&&!a.error?`<button class="void-get" ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'download')">${a.platform==="Windows"?"Get ZIP":archive?"Inspect":update?"Update":"Get"}</button>`:"";
  return `<article class="void-app-row"><div class="void-app-icon ${archive?"void-archive-icon":""}">${esc(String(title||"?").slice(0,1).toUpperCase())}</div><div class="void-row-copy"><h3>${esc(title||"Untitled")}</h3><p>${esc(meta)}</p><span class="${update?"void-update-label":"void-row-status"}">${esc(state)}</span></div><div class="void-row-actions">${button}${saved&&a.platform!=="Windows"?`<button class="void-text" ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'stage')">Review</button>`:""}</div></article>`;
}
function voidDashboard(nested=false){
  const paired=!!S?.setup?.paired, count=(S?.installed||[]).length;
  const locked=S?.task&&!S.task.done;
  return `<section class="void-dash ${nested?"void-nested":"void-root"}">
    <header class="void-head">
      <h1><span class="void-mark" aria-hidden="true"></span>V0ID<span class="void-domain">.ONLINE</span></h1>
      <button class="void-device" onclick="push({kind:'${paired?"pairing":"voidonboarding"}'})">
        <i class="${paired?"":"offline"}"></i>${paired?"Paired":"Set up device"}${ic("right")}</button>
    </header>
    <div class="void-toolbar">
      <button class="void-import" onclick="push({kind:'addipa'})">${ic("plus")}Import IPA</button>
      <button class="void-refresh" ${locked||!count?"disabled":""} onclick="actShown('refresh_all')">${ic("refresh")}Refresh apps</button>
    </div>
    <div class="void-heading"><h2>Library</h2><button onclick="push({kind:'voidbuilds'})">Browse builds${ic("right")}</button></div>
    <div class="void-showcase">${voidFeatured()}${voidPlayFeatured()}</div>
    <div class="void-links">
      ${voidLink("share","Add to Home Screen","actShown('add_home',{app:''})")}
      ${voidLink("help","Help &amp; support","push({kind:'help'})")}
    </div>
  </section>`;
}
function voidLink(symbol,label,action,detail=""){
  return `<button class="void-link" onclick="${action}">${ic(symbol)}<span>${label}</span>${detail?`<small>${esc(detail)}</small>`:""}${ic("right")}</button>`;
}
function voidMenu(symbol,label,kind,detail=""){
  return voidLink(symbol,label,"push({kind:'"+kind+"'})",detail);
}
VIEWS.home_options=()=>{
  const st=S.setup, list=st.enterprise||[];
  return `<div class="large"><h1>Settings</h1></div>
  <div class="void-pref">
  ${accountCard()}
  <h2>Device &amp; signing</h2><div class="void-links">
    ${voidMenu("phone","Device pairing","pairing",st.paired?"Paired":"Set up")}
    ${voidMenu("cert","Certificates","enterprises",String(list.length))}
    ${voidMenu("sliders","Install options","install")}
    ${voidMenu("shield","Loopback VPN","loopback")}
    ${voidMenu("code","JIT scripts","scripts")}
  </div>
  <h2>V0ID.ONLINE</h2><div class="void-links">
    ${voidMenu("update","Updates &amp; builds","voidupdates",voidLibrary.paused?"Paused":"")}
    ${voidMenu("box","Storage","storage")}
    ${voidMenu("cmd","Shortcuts","shortcuts")}
    ${voidMenu("moon","Appearance","appearance")}
    ${voidMenu("globe","Language","language")}
  </div>
  <div class="void-links">${voidMenu("help","Help &amp; support","help")}${voidMenu("info","About","about",voidLibrary.build?"Build "+voidLibrary.build:"")}</div>
  </div>`;
};
VIEWS.help=()=>pageHtml("Help & support",`<div class="void-pref">
  <h2>Device status</h2><div class="void-links">
    ${voidMenu("link","Pairing","voidonboarding",S?.setup?.paired?"Paired":"Setup needed")}
    ${voidMenu("cert","Signing identity","account",S?.setup?.signed_in?"Apple ID":S?.setup?.enterprise?.length?"Certificate":"Setup needed")}
    ${voidMenu("refresh","Updates","voidupdates",voidLibrary.paused?"Paused":"Automatic")}
  </div>
  <h2>Troubleshooting</h2>
  <div class="void-links void-faq">
    <details><summary>How do I install an app?</summary><p>Open Home and tap Install NULL or Install ARES. For your own file, choose Import IPA. Check the version and signing identity before confirming the install.</p></details>
    <details><summary>Why can’t I connect?</summary><p>For a new pairing, connect to Wi-Fi, enable Developer Mode, and follow Device setup. If you already paired this iPhone, use Cellular setup to verify the saved record. The ARES tunnel is for its own debugger.</p>
    <button onclick="push({kind:'voidonboarding'})">Device setup</button></details>
    <details><summary>What if I’m out of App IDs?</summary><p>Deleting an app leaves its ID registered until expiry. When signing, choose a reusable ID belonging to an app you no longer use. Keep IDs for apps still on the phone. An extension may need its own ID.</p></details>
    <details><summary>How do I refresh a signed app?</summary><p>Open My Apps and tap Refresh beside the app. Keep V0ID.ONLINE open until signing finishes. Refreshing a signature and downloading a new release are separate actions.</p></details>
    <details><summary>Why is a build missing?</summary><p>Check your internet connection, then open Updates &amp; builds and tap Sync now. An unpublished build or a release that fails verification cannot be installed.</p><button onclick="push({kind:'voidupdates'})">Updates &amp; builds</button></details>
  </div></div>`);
VIEWS.about=()=>pageHtml("About",`<div class="void-pref">
 <div class="void-panel"><h2>V0ID.ONLINE</h2><p>${voidLibrary.build?"Build "+esc(voidLibrary.build)+" · ":""}${esc(APP)}</p>
 <p>Signing runs on this device. Updates come from v0id-sys/void-vault. The signing engine’s MIT licence is included with the installer.</p></div>
 <div class="void-links">${voidMenu("update","Updates &amp; builds","voidupdates")}${voidMenu("help","Help &amp; support","help")}</div>
 <div class="void-links void-caution">${voidLink("x","Quit V0ID.ONLINE","quit()")}${voidLink("trash","Reset V0ID.ONLINE","confirmReset()")}</div>
 </div>`);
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
  <div class="void-panel"><h2>Before you start</h2><p>Pair this iPhone once, then choose how to sign your apps.</p></div>
  <div class="void-panel"><h2>1. Device pairing</h2><p>For mobile data, reuse your own verified pairing or import your own pairing file. A new trust record requires the Wi-Fi pairing flow with this engine.</p><button class="void-primary" onclick="push({kind:'voidcellular'})">Use cellular setup</button><button onclick="addClashMiProfile()">Add loopback profile</button>
  <button onclick="startPairing()">Start new Wi-Fi pairing</button></div>
  <div class="void-panel"><h2>2. Signing identity</h2><p>Use an authorized certificate and matching provisioning profile, or your own Apple developer account in the device setup.</p><button onclick="push({kind:'account'})">Apple ID</button><button onclick="push({kind:'enterprise'})">Import certificate</button></div>
  <div class="void-panel"><h2>3. Sign an app</h2><p>Import an IPA or install NULL or ARES from Home.</p><button class="void-primary" onclick="push({kind:'voidapps'})">Open signer</button></div>`);
VIEWS.voidarchive=()=>pageHtml("Choose an IPA",`<div class="void-panel"><h2>Multiple apps in this archive</h2><p>Choose which package to review.</p><select id="voidArchiveSelect" aria-label="IPA">${(voidSelection?.members||[]).map((m,i)=>`<option value="${i}">${esc(m)}</option>`).join("")}</select><button class="void-primary" onclick="voidChooseArchive()">Download &amp; review</button></div>`);
VIEWS.voidupdates=()=>pageHtml("Updates & builds",`
  <div class="void-panel"><div class="void-setting-title"><h2>GitHub</h2><span class="void-live"><i class="${voidLibrary.connected?"":"offline"}"></i>${voidLibrary.privateConnected?"Private access":"Public access"}</span></div>
  <button onclick="push({kind:'voidbuilds'})">Browse builds</button>
  ${voidLibrary.privateConnected?`<p>When enabled, private builds sync on launch and every three minutes while this view is active. Your credential is not displayed.</p><button onclick="voidCall('sync')">Sync now</button><button onclick="voidCall('disconnect')">Disconnect private access</button>`:`<p>No account or token is needed for public releases. When enabled, public discovery checks on launch and every fifteen minutes while open. GitHub limits anonymous requests.</p><button onclick="voidCall('sync')">Sync now</button><details class="void-extra"><summary>Optional private repositories</summary><p>Only connect if you also want to access authorized private repositories or Actions archives.</p><input id="voidUpdateToken" type="password" placeholder="Optional read-only token" autocomplete="off" autocapitalize="off" spellcheck="false"><button class="void-primary" ${voidBusy?"disabled":""} onclick="voidEnableUpdates()">Connect private access</button></details>`}
  ${voidNote?`<p role="status">${esc(voidNote)}</p>`:""}</div>
  <div class="void-panel"><h2>Application updates</h2><p>Installed build ${esc(voidLibrary.build||"—")} · ${voidLibrary.paused?"Automatic checks paused":"Automatic checks enabled"}</p>
  ${voidLibrary.track28?`<p>Patch 1 · Build 26 signing. V0ID.ONLINE stays on 28 while NULL and ARES can update independently.</p><button onclick="voidCall('leave_28')">Allow newer signer builds on relaunch</button>`:
  `<p>${voidLibrary.paused?"Only manual GitHub requests are enabled. Resume checks and relaunch to update.":"Each fresh launch checks GitHub for a verified release. Pausing also stops automatic library sync. Manual sync remains available."}</p>`}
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

