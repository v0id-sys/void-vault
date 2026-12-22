// Local-only, explicit user consent; secrets are never entered in navigation/session storage.
VIEWS.voidcellular = () => pageHtml("Cellular setup", `
  <div class="void-panel"><h2>Set up using mobile data</h2><p>Connect the V0ID loopback profile in Clash Mi. You can reuse an existing trusted pairing from this same iPhone. A brand-new pairing is not supported over cellular by this engine.</p></div>
  <div class="void-panel"><h2>Existing device trust</h2><p>Import only a record you created for this phone. It stays on this device and is verified against the iPhone before setup continues.</p>
  <button class="void-primary" onclick="voidPairExisting()">Use my previous local pairing</button>
  <button onclick="voidPairFile()">Choose my pairing file</button></div>
  <div class="void-panel"><h2>Loopback profile</h2><button class="void-primary" onclick="addClashMiProfile()">Add to Clash Mi</button><p>For the verification step you will be asked to toggle Airplane Mode. Turn it back off afterward for GitHub and Apple.</p></div>
  <div class="void-panel"><h2>Private updates</h2><button onclick="push({kind:'voidupdates'})">Configure automatic updates</button></div>`);
function voidPairExisting(){
  ask({title:"Use your own existing pairing?",message:"Only your existing same-iPhone pairing record from this a-Shell installation will be copied. No Apple ID sessions, passwords or other files are imported.",ok:"Verify pairing",run:()=>actShown("void_pair_import",{source:"existing",authorized:true})});
}
function voidPairFile(){
  ask({title:"Import your own pairing file?",message:"Choose a trusted RemotePairing .plist that belongs to this iPhone. Do not download or share another person's pairing record.",ok:"Choose file",run:()=>{
    pickFile(".plist,application/x-plist",async(name,data,file)=>{
      if(file.size>65536){toast("Pairing file too large.",true);return;}
      await actShown("void_pair_import",{source:"file",data,authorized:true});
    });
  }});
}
