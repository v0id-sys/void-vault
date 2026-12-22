// Original V0ID.ONLINE private library dashboard; no external assets.
let voidLibrary = {apps:[],connected:false}, voidBusy = false, voidNote = "";
async function voidCall(action, payload={}) {
  if(voidBusy) return;
  voidBusy=true; voidNote="Working…"; render();
  try {
    const response=await fetch(T+"/api/void-library", {method:"POST",headers:{"Content-Type":"application/json","X-V0ID-Request":"1"},body:JSON.stringify({action,...payload}),cache:"no-store"});
    const result=await response.json();
    if(!result.ok) throw Error(result.message||"Request failed.");
    voidLibrary=result; voidNote=result.catalogError||result.message||"";
    if(result.ipa) push({kind:"local",ipa:result.ipa});
  } catch(e) {voidNote=e.message||"Could not connect."}
  finally {voidBusy=false;render()}
}
function voidConnect() {
  const el=document.getElementById("voidToken"), token=el?.value.trim();
  if(!token)return;
  const remember=document.getElementById("voidRemember")?.checked===true;
  el.value="";
  voidCall("connect",{token,remember});
}
function voidEnableUpdates(){
  const el=document.getElementById("voidUpdateToken"),token=el?.value.trim();
  if(!token)return;
  el.value="";
  voidCall("enable_updates",{token});
}
function voidDownload(el,action){voidCall(action,{id:el.dataset.id})}
function voidInstallNull(){
  if(!S?.setup?.paired){
    ask({title:"Finish device setup",message:"NULL is ready. iOS requires verified device trust before an IPA can be installed. Use your existing pairing with mobile data.",ok:"Cellular setup",run:()=>push({kind:"voidcellular"})});
    return;
  }
  if(!S.setup.signed_in && !S.setup.enterprise?.length){
    ask({title:"Choose a signing identity",message:"Import your authorized signing certificate and matching provisioning profile, or sign in with your own Apple developer account.",ok:"Import certificate",run:()=>push({kind:"enterprise"})});
    return;
  }
  voidCall("featured_install",{id:"null-ios"});
}
function voidFeatured(){
  const f=voidLibrary.featured||{name:"NULL",version:"Checking…",available:false};
  const online=(voidLibrary.apps||[]).find(a=>a.id==="null-ios");
  return `<section class="void-panel void-browser"><div class="void-browser-head"><div class="void-null-icon">N<span>.</span></div>
    <div class="void-build-info"><h2>NULL</h2><p>Relay-only private browser · iPhone</p><p>Version ${esc(f.version||"Checking…")} · Bundled</p></div></div>
    <p>Install your browser using your selected valid signing identity. A trusted HTTPS relay must be configured in NULL to browse; no direct mode or proxy server is included.</p>
    <div class="void-actions"><button class="void-primary" ${voidBusy||!f.available?"disabled":""} onclick="voidInstallNull()">Install</button>
    ${online?.latest?`<button data-id="null-ios" ${voidBusy?"disabled":""} onclick="voidDownload(this,'download')">Latest GitHub build</button>`:""}
    </div>${!f.available?'<p>Checking the bundled package or package unavailable. Connect GitHub for builds.</p>':""}</section>`;
}
VIEWS.voidapps=()=>pageHtml("Your apps", voidFeatured() + `<div class="void-panel"><h2>Signing</h2><p>Select a valid certificate you own or are authorized to use. A certificate and matching provisioning profile are required.</p><button onclick="S.setup.paired?push({kind:'enterprise'}):push({kind:'voidcellular'})">Signing setup</button><button onclick="push({kind:'voidupdates'})">Automatic updates</button></div>`);
VIEWS.home_featured=()=>{
  const entries=(voidLibrary.apps||[]).filter(a=>a.id!=="null-ios"), locked=voidBusy?"disabled":"";
  return `<section class="void-dash">
    <div class="void-head"><img src="icon.png" alt=""><div><h1>V0ID<span>.ONLINE</span></h1><p>Private app library</p></div><span class="void-pill">${voidLibrary.connected?"GitHub connected":"Local"}</span></div>
    <div class="void-panel void-hero"><h2>Your apps. Your device.</h2><p>Install your private builds or import an IPA from Files.</p>
    <div class="void-actions"><button class="void-primary" onclick="push({kind:'addipa'})">＋ Import IPA</button><button onclick="actShown('refresh_all')">Refresh signed apps</button></div></div>
    <h2 class="void-section">Featured app</h2>
    ${voidFeatured()}
    <div class="void-panel"><h2>GitHub access</h2>
    ${voidLibrary.connected?`<div class="void-actions"><button class="void-primary" ${locked} onclick="voidCall('sync')">Check builds</button><button ${locked} onclick="voidCall('disconnect')">Disconnect</button>${voidLibrary.autoUpdates?'<p>Automatic updates enabled on launch.</p>':'<button onclick="voidCall(\'remember\')">Enable automatic updates</button>'}</div>`:`<p>Enter a read-only fine-grained token for your private repositories. Keep it in memory only, or explicitly save it locally to enable automatic updates.</p><input id="voidToken" type="password" placeholder="GitHub access token" autocomplete="off" autocapitalize="off" spellcheck="false"><label><input type="checkbox" id="voidRemember"> Remember read-only token on this iPhone and automatically update on launch.</label><button class="void-primary" ${locked} onclick="voidConnect()">Connect GitHub</button>`}
    ${voidNote?`<p role="status">${esc(voidNote)}</p>`:""}</div>
    <h2 class="void-section">Your builds</h2>
    ${entries.length?entries.map(a=>{
      const latest=a.latest,saved=a.downloaded,update=latest&&saved&&latest.id!==saved.artifactId;
      return `<article class="void-panel void-build"><div class="void-app-icon">${esc(a.name.slice(0,1))}</div><div class="void-build-info"><h3>${esc(a.name)}</h3><p>${esc(a.platform)} · ${esc(a.repo||"")}</p><p>${esc(a.description||"")}</p><p>${esc(a.error||(update?"New build available":latest?"Build "+latest.commit:saved?"Downloaded":"Not synced"))}</p></div>
      <div class="void-actions">${latest?`<button class="void-primary" ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'download')">${a.platform==="iOS"?(update?"Install update":"Install"):"Download ZIP"}</button>`:""}${saved&&a.platform==="iOS"?`<button ${locked} data-id="${esc(a.id)}" onclick="voidDownload(this,'stage')">Review saved IPA</button>`:""}</div></article>`
    }).join(""):`<p class="void-empty">Connect GitHub to see your builds.</p>`}
    <div class="void-panel"><h2>Home Screen</h2><button onclick="actShown('add_home',{app:''})">Add V0ID.ONLINE icon</button><p>Use the installed apps tab for JIT, refresh and app management.</p></div>
    </section>`;
};
setTimeout(()=>voidCall("state"),1200);

VIEWS.voidupdates=()=>pageHtml("Automatic updates", `
  <div class="void-panel"><h2>Check GitHub on every launch</h2><p>Save a dedicated read-only token once. With mobile data on, running voidonline checks your private repository for a new verified release before opening the library.</p>
  ${voidLibrary.autoUpdates?`<p>Automatic updates enabled.</p><button onclick="voidCall('disconnect')">Forget token</button>`:`<input id="voidUpdateToken" type="password" placeholder="Read-only GitHub token" autocomplete="off" autocapitalize="off" spellcheck="false"><button class="void-primary" ${voidBusy?"disabled":""} onclick="voidEnableUpdates()">Enable automatic updates</button><p>Token is saved only on this iPhone.</p>`}
  ${voidNote?`<p role="status">${esc(voidNote)}</p>`:""}</div><div class="void-panel"><h2>Updates without reinstalling</h2><p>New GitHub commits trigger a packaged release. Quit V0ID.ONLINE and run voidonline; the shell reports your installed build, GitHub check and update result. Your pairing and signing settings stay intact. If a session is already active, close it before installing a newer build.</p></div>`);
