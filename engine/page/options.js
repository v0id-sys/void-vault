"use strict";
// ---------------------------------------------------------------- options
function confirmEnterpriseStop(serial) {
  ask({ title: "Remove the certificate?", message: "V0ID.ONLINE forgets it. Apps it signed stay until its profile expires.",
    ok: "Remove", danger: true, run: async () => {
      await actShown("enterprise_stop", { serial });
      if (cur().kind === "certificate") goBack();
    } });
}
function confirmSignOut() {
  ask({ title: "Sign out?", message: "V0ID.ONLINE forgets this Apple ID session. Installed apps stay.", ok: "Sign out", danger: true,
    run: () => act("sign_out") });
}
function confirmReset() {
  ask({ title: "Reset V0ID.ONLINE?", message: "V0ID.ONLINE forgets the Apple ID session, the pairing, sources, settings and its app list, and starts setup again. Apps stay on the device.",
    ok: "Reset", danger: true, run: reset });
}
/** The account at the top of Options: its initials, the Apple ID and its team. */
function accountCard() {
  const st = S.setup;
  const initials = (st.name || st.team_name || st.email || "").split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
  const avatar = st.signed_in && initials ? `<span class="avatar">${esc(initials)}</span>` : `<span class="avatar" style="background:var(--track);color:var(--muted)">${ic("person")}</span>`;
  // The account holder's name large, the email under it (owner, 1.4.0-alpha.2); the email and the team without a name.
  const [name, sub] = !st.signed_in ? [t("Apple ID"), t("Not signed in.")] : st.name ? [st.name, st.email] : [st.email, st.team_name || st.team || "Apple ID"];
  // As far under the title as My Apps' Updates (owner, 1.4.0-alpha.3: Options' card sat closer).
  return `<div class="card" style="margin-top:6px"><button class="acct" onclick="push({kind:'account'})">${avatar}<div class="grow"><div class="b ell" style="font-size:19px" dir="auto">${esc(name)}</div>
    <div class="muted small ell" dir="auto">${esc(sub)}</div></div>${chev()}</button></div>`;
}
const THEMES = { system: "System", light: "Light", dark: "Dark" };
VIEWS.account = () => {
  const st = S.setup, set = S.settings;
  const anisette = navRow("push({kind:'anisette'})", sq("server", COLOURS.grey), t("Anisette server"),
    esc(set.anisette ? set.anisette.replace(/^https?:\/\//, "") : t("Automatic")));
  const body = st.signed_in ? `<div class="card"><div class="li"><div class="grow"><div class="ell b" dir="auto">${esc(st.name || st.email)}</div><div class="muted small ell" dir="auto">${esc(st.name ? st.email : st.team_name || st.team)}</div></div></div></div>
    <div class="card ics" style="margin-top:22px">${navRow("push({kind:'certs'})", sq("cert", COLOURS.purple), t("Apple certificates"))}${anisette}</div>
    <div class="card" style="margin-top:22px"><button class="li tap" onclick="actShown('reauthenticate')"><span class="grow t center">${t("Sign in again")}</span></button>
      <button class="li tap danger" onclick="confirmSignOut()"><span class="grow t center">${t("Sign out")}</span></button></div>`
    : `<div class="card"><div class="li"><div class="grow muted">${t("Not signed in.")}</div>
      <button class="get fill" onclick="signIn()">${t("Sign in")}</button></div></div>
    <div class="card ics" style="margin-top:22px">${anisette}</div>`;
  return pageHtml(t("Apple ID"), body);
};
/** Options › Certificates (the .p12s added to sign with, owner, 1.4.3: not "Enterprise", as there are other kinds): each one kept (its team, its name, until when, the apps it signed here),
 *  removed with a tap; another added. Install asks which signs when there is more than one way (issue 41). */
VIEWS.enterprises = () => {
  const rows = S.setup.enterprise.map((c) => {
    const apps = (S.installed || []).filter((i) => i.signer === c.serial).length;
    return `<button class="li tap" data-serial="${esc(c.serial)}" onclick="push({kind:'certificate', serial: this.dataset.serial})">${sq("cert", COLOURS.purple)}
      <div class="grow"><div class="ell" dir="auto">${esc(c.team_name)}</div>
      <div class="muted small ell" dir="auto">${esc(c.name)} · ${esc(t("until {0}", dateText(c.expires, true)))} · ${plural(apps, "app")}</div></div>${chev()}</button>`;
  }).join("");
  return pageHtml(t("Added certificates"), `${rows ? `<div class="card ics">${rows}</div>` : ""}
    <div class="card ics">${navRow("push({kind:'enterprise'})", sq("plus", COLOURS.green), t("Add a certificate"))}</div>
    ${foot(t("Sign apps with a certificate you have, beside or instead of an Apple ID. Install asks which signs."))}`);
};
/** A certificate: what it is, until when (the first of the certificate and its profiles to end), and its extension
 *  profiles (feature 12): an extension whose App ID one is for is signed with it, any other with the certificate's
 *  own profile. */
VIEWS.certificate = (p) => {
  const c = S.setup.enterprise.find((x) => x.serial === p.serial);
  if (!c) return pageHtml(t("Added certificates"), `<div class="empty">${t("That certificate is no longer in V0ID.ONLINE.")}</div>`);
  const line = (k, v) => `<div class="li"><span class="grow t">${k}</span><span class="val ell" dir="auto">${esc(v)}</span></div>`;
  const ext = (c.extensions || []).map((x) => `<div class="li">${sq("puzzle", COLOURS.teal)}<div class="grow">
      <div class="ell" dir="ltr">${esc(x.app_id)}</div><div class="muted small ell" dir="auto">${esc(x.name)} · ${esc(t("until {0}", dateText(x.expires, true)))}</div></div>
      <button class="get" data-id="${esc(x.app_id)}" onclick="removeExtensionProfile(this.dataset.id)">${t("Remove")}</button></div>`).join("");
  return pageHtml(c.team_name, `<div class="card">${line(t("Certificate"), c.name)}${line(t("App ID"), c.app_id)}
      ${line(t("Until"), dateText(c.expires, true))}</div>
    ${lab(t("Extension profiles"))}<div class="card ics">${ext}${navRow("addExtensionProfile()", sq("plus", COLOURS.green), t("Add an extension profile"))}</div>
    ${foot(t("An extension whose App ID a profile here is for is signed with it; the others with the certificate's own profile."))}
    <div class="card"><button class="li tap" data-serial="${esc(c.serial)}" onclick="confirmEnterpriseStop(this.dataset.serial)"><span class="grow t center bad">${t("Remove the certificate")}</span></button></div>`);
};
function addExtensionProfile() {
  const serial = cur().serial;
  pickFile(".mobileprovision", async (name, data) => {
    const r = await act("extension_profile", { serial, profile: data });
    if (!r.ok) { toast(r.message, true); return; }
    toast(t("Profile for {0} added.", r.message));
  });
}
function removeExtensionProfile(appId) {
  const serial = cur().serial;
  ask({ title: t("Remove the profile for {0}?", appId), message: "Its extension is signed with the certificate's own profile from the next install.",
    ok: "Remove", danger: true, run: () => actShown("extension_profile", { serial, remove: appId }) });
}
VIEWS.pairing = () => {
  const st = S.setup;
  return pageHtml(t("Pairing"), `<div class="card"><div class="li status">${sq("phone", st.paired ? COLOURS.green : COLOURS.grey)}<div class="grow">
      <div>${st.paired ? t("Paired") : t("Not paired")}</div><div class="muted small">${esc(st.device_name || "")}${st.devmode === false ? " · " + t("Developer Mode off") : ""}</div></div></div></div>
    <div class="card ics" style="margin-top:22px">
      ${st.paired ? `<button class="li tap act" onclick="exportPairing()">${sq("share", COLOURS.blue)}<span class="grow t">${t("Export pairing file")}</span></button>` : ""}
      <button class="li tap act" onclick="startPairing()">${sq("refresh", COLOURS.green)}<span class="grow t">${t("Pair again")}</span></button></div>`);
};
async function exportPairing() {
  const r = await act("export_pairing");
  if (!r.ok) { toast(r.message, true); return; }
  ask({ title: t("Pairing file"), message: t("SideStore, StikDebug and other tools use this file to reach this device. Keep it private."),
    ok: t("Share"), run: () => shareFile(r.file) });
}
VIEWS.install = () => {
  const set = S.settings;
  return pageHtml(t("Install options"), `<div class="card ics install-options">
    ${toggleRow("remove_extensions", t("Remove extensions"), t("Removing extensions saves App IDs but disables widgets and sharing extensions."), set.remove_extensions, false, sq("puzzle", COLOURS.purple))}
    ${!S.setup.signed_in ? "" : toggleRow("install_main_profile", t("Use main profile"), t("The app and its extensions share one App ID. On by default for free accounts."), mainProfileOn(), false, sq("idc", COLOURS.blue))}
    ${toggleRow("increased_memory", t("Raise memory limit"), t("More memory for emulators and LiveContainer, where the device supports it."), set.increased_memory, false, sq("cpu", COLOURS.orange))}
    ${!S.setup.enterprise.length ? "" : toggleRow("keep_id", t("Keep original ID"), t("The original ID may be needed for notifications. The App Store copy cannot coexist."), set.keep_id !== false, false, sq("bell", COLOURS.red))}</div>
    <div class="install-info muted small">${t("Default for new installs.")}</div>`);
};
function setTheme(theme) {
  saveSettings({ theme });
  render();
}
VIEWS.appearance = () => {
  const theme = S.settings.theme || "system";
  return pageHtml(t("Appearance"), `<div class="seg">${Object.entries(THEMES).map(([v, l]) =>
      `<button class="${theme === v ? "on" : ""}" data-v="${v}" onclick="setTheme(this.dataset.v)">${t(l)}</button>`).join("")}</div>
    <div class="card" style="margin-top:16px">${toggleRow("oled", t("Black background"), t("Dark mode on pure black, for OLED screens."), S.settings.oled)}</div>`);
};
VIEWS.language = () => {
  const set = S.settings.language || "";
  const row = (code, name) => `<button class="li tap" data-c="${code}" onclick="setLanguage(this.dataset.c)" ${code ? `lang="${code}"` : ""}>
    <span class="grow t">${name}</span>${set === code ? ic("check", "check") : ""}</button>`;
  return pageHtml(t("Language"), `<div class="card">${row("", t("Device language"))}</div>
    <div class="card" style="margin-top:22px">${LANGUAGES.map(([c, n]) => row(c, n)).join("")}</div>${moduleLanguages()}`);
};

// ---------------------------------------------------------------- JIT scripts
/** Options › JIT scripts: StikDebug's, built in, and .js files the user imports, run as StikDebug runs them
 *  (jsjit.py: the same functions); each app's is chosen on its page (owner, 1.4.0-alpha.3). */
const SCRIPT_ABOUT = { universal: "Answers both kinds of request until the app lets go (emulators, LiveContainer).",
  legacy: "One region, then lets go (UTM, DolphiniOS, Flycast).", geode: "Geode's requests.", macios: "Three regions, then lets go." };
VIEWS.scripts = () => {
  const own = S.scripts || [];
  const built = Object.entries(SCRIPT_ABOUT).map(([k, about]) => `<div class="li"><div class="grow"><div>${t(JIT_NAMES[k])}</div>
    <div class="muted small">${t(about)}</div></div></div>`).join("");
  const rows = own.map((x) => `<div class="li">${sq("code", COLOURS.red)}<div class="grow"><div class="ell" dir="auto">${esc(x.name)}</div>
    <div class="muted small" dir="ltr">${Math.max(1, Math.round(x.size / 1000))} KB</div></div>
    <button class="get" data-id="${esc(x.id)}" data-name="${esc(x.name)}" onclick="removeScript(this.dataset.id, this.dataset.name)">${t("Delete")}</button></div>`).join("");
  return pageHtml(t("JIT scripts"), `<p class="foot" style="padding-top:0">${t("A script answers what an app asks of the debugger while it runs, as StikDebug's do. Choose each app's on its page.")}</p>
    ${lab(t("Imported"))}<div class="card ics">${rows || `<div class="empty">${t("None yet.")}</div>`}</div>
    <div class="card ics" style="margin-top:12px"><button class="li tap act" onclick="importScript()">${sq("plus", COLOURS.blue)}<span class="grow t">${t("Import a script (.js)")}</span></button></div>
    ${foot(t("A script made for StikDebug works here: V0ID.ONLINE gives it the same functions."))}
    ${lab(t("Built in"))}<div class="card">${built}</div>`);
};
function importScript() {
  pickFile(".js,text/javascript,application/javascript", (name, text) => {
    if (!text.trim()) { toast("The script is empty.", true); return; }
    act("script_add", { name, text }).then((r) => { if (r.ok) toast(t("Script added")); else toast(r.message, true); });
  }, true);
}
function removeScript(id, name) {
  ask({ title: t("Delete {0}?", name), message: "Apps that use it go back to Automatic.", ok: "Delete", danger: true,
    run: () => actShown("script_remove", { id }) });
}

// ---------------------------------------------------------------- shortcuts
VIEWS.shortcuts = (p) => {
  const step = (what, more) => `<li><div>${what}</div>${more ? `<div class="muted small">${more}</div>` : ""}</li>`;
  // iOS's own Set VPN (owner, 1.4.2: Clash Mi's ON/OFF did not work). It asks for the connection and goes on; no
  // Wait after it: a task waits for the VPN itself (session.VPN_WAIT).
  const vpn = (more = t("Set VPN: Connect, Clash Mi.")) => step(t("Connect the loopback VPN"), more);
  const cmd = (text) => `<div class="cmd"><code>${esc(text)}</code><button class="get" data-t="${esc(text)}" onclick="copyText(this.dataset.t)">${t("Copy")}</button></div>`;
  // a-Shell's action and its setting are in English (a-Shell is); Show More is iOS's.
  const run = (command, open) => step(`<b>Execute Command</b> <span style="white-space:nowrap">(${APP})</span>`, `${cmd(command)}${t("Show More")} › Open the app: <b>${open}</b>`);
  // In the background as long as it takes (iOS 27; V0ID.ONLINE reports its progress): Execute Command there gives up
  // after 10 s (owner, 1.4.1: "The operation took too long").
  const runLong = (command) => step(`<b>Execute Long Command</b> <span style="white-space:nowrap">(${APP})</span>`, cmd(command));
  // A profile adds the icon with no Shortcut (home.py): its button and note are the card; the Shortcut's steps wait
  // under a disclosure (closed at first, kept in the page's state).
  const profile = (app) => `<button class="btn addhome" data-app="${esc(app)}" onclick="addHome(this.dataset.app)">${ic("plus")}<span>${t("Add to Home Screen")}</span></button>
    <p class="muted small">${t("Then Settings › Profile Downloaded › Install.")}</p>`;
  const card = (k, title, about, steps, after = "", more = "", lead = "") => {
    const open = !lead || !!p.shown?.[k];
    const expanded = (p.card ?? "home") === k;
    const head = `<button class="rowopen" aria-expanded="${expanded}" onclick="toggleShortcut(this)">
      <span class="grow b">${title}</span>${ic("down", "chev flip" + (expanded ? " up" : ""))}</button>`;
    if (!expanded) return `<div class="shortcut" data-sc="${k}">${head}</div>`;
    return `<div class="shortcut" data-sc="${k}">${head}<p class="muted small">${about}</p>${lead}${!lead ? "" :
      `<button class="disc" aria-expanded="${open}" data-sc="${k}" onclick="scDisclose(this)"><span class="grow">${open ? t("Hide the Shortcut") : t("Show the Shortcut")}</span>${ic("right", "chev turn" + (open ? " on" : ""))}</button>`}
      ${!open ? "" : `<ol class="actions">${steps}</ol>${after ? `<p class="muted small">${after}</p>` : ""}${more}`}</div>`;
  };
  // V0ID.ONLINE's apps, then LiveContainer's ("lc " before their identifier: `voidonline openjit lc APP`).
  const apps = (S.installed || []).slice().sort((a, b) => a.name.localeCompare(b.name)).map((a) => ({ id: a.bundle_id, name: a.name }));
  const inLc = lcApps().map((a) => ({ id: "lc " + a.bundle_id, name: a.name }));
  const pick = [...apps, ...inLc].find((a) => a.id === p.app) || apps[0] || inLc[0];
  const opts = (list) => list.map((a) => `<option value="${esc(a.id)}"${a === pick ? " selected" : ""}>${esc(a.name)}</option>`).join("");
  const jit = pick ? `${vpn()}${run("voidonline openjit " + pick.id, "Yes")}`
    : `<li class="plain"><div class="muted small">${t("Install an app first.")}</div></li>`;
  const picker = pick ? `<select class="pick" onchange="cur().app=this.value;render()" aria-label="${t("App")}">${opts(apps)}
    ${inLc.length ? `<optgroup label="${t("In LiveContainer")}">${opts(inLc)}</optgroup>` : ""}</select>${profile(pick.id)}` : "";
  return pageHtml(t("Shortcuts"), `<div class="sclist">
    ${moduleShortcuts(card, runLong)}
        ${card("home", t("V0ID.ONLINE on the Home Screen"), esc(APP),
      `${vpn(t("Optional: then it needs no tap. Set VPN: Connect, Clash Mi."))}${run("voidonline", "Yes")}`,
      t("Name it V0ID.ONLINE, then ⓘ › Add to Home Screen."),
      `<div class="scicon"><img src="icon.png" alt="V0ID.ONLINE" width="60" height="60"><span class="muted small">${t("Its icon: touch and hold it, Save to Photos, then choose it in Add to Home Screen.")}</span></div>`,
      profile(""))}
    ${card("refresh", t("Refresh all"), t("Renews every app for 7 more days, in the background."),
      `${vpn()}${runLong("voidonline refresh")}${step(t("Show Notification"), t("With the result of Execute Long Command: V0ID.ONLINE's answer."))}`,
      t("A question only you can answer waits for V0ID.ONLINE's page."))}
    ${card("auto", t("Refresh by itself"), t("Runs Refresh all every day. Make Refresh all first."),
      `${step(t("Automation › New Automation"), t("Time of Day, Daily (or When Charger Is Connected), Run Immediately."))}
      ${step(t("Run Shortcut: Refresh all"))}`, t("Needs Wi-Fi with the loopback VPN; off Wi-Fi, the notification says so."))}
    ${card("jit", t("Open an app with JIT"), t("Starts the app with JIT at once."), jit, pick ? t("Name it after the app, then ⓘ › Add to Home Screen.") : "", "", picker)}
    </div><div class="btns"><button class="btn sec" onclick="openShortcuts()">${t("Open Shortcuts")}</button></div>`);
};
function toggleShortcut(button) {
  const card = button.closest(".shortcut"), key = card.dataset.sc;
  const opening = button.getAttribute("aria-expanded") !== "true";
  cur().card = opening ? key : "";
  render();
  revealSection(card, opening);
}
/** A card's Shortcut steps, under their disclosure. */
function scDisclose(button) {
  const p = cur(), k = button.dataset.sc;
  p.shown = { ...p.shown, [k]: !p.shown?.[k] };
  render();
  revealSection(button.nextElementSibling || button.closest(".shortcut"), p.shown[k]);
}
/** Add to Home Screen (`app`: "" V0ID.ONLINE, "<bundle id>", "lc <bundle id>"): a profile for Safari to install, no Shortcut. */
function addHome(app) {
  haptic();
  act("add_home", { app }).then((r) => { if (!r.ok) toast(r.message, true); });
}
async function copyText(text) {
  const r = await act("copy", { text });
  toast(r.ok && r.message ? "Copied." : "Select it and copy it.", !(r.ok && r.message));
}
async function openShortcuts() {
  const r = await act("open_shortcuts");
  if (!r.ok || !r.message) toast(r.message || "Shortcuts did not open: open it from the Home Screen.", true);
}

// ---------------------------------------------------------------- certificates
// The list Apple gave last shows at once (off Wi-Fi too, as long as it takes Apple to answer); Apple's answer replaces it.
OPEN.certs = (p) => {
  p.list = null; p.error = ""; p.at = 0;
  act("kept_certificates").then((r) => { if (r.ok && r.list && !p.fresh) { p.list = r.list; p.at = r.at; render(); } });
  act("certificates").then((r) => { if (r.ok) Object.assign(p, { list: r.list, at: 0, fresh: true }); else p.error = r.message; render(); });
};
VIEWS.certs = (p) => {
  const rows = (p.list || []).map((c) => `<div class="li">${sq("cert", c.current ? COLOURS.purple : COLOURS.grey)}<div class="grow"><div class="ell" dir="auto">${esc(c.name)}</div>
      <div class="muted small">${c.expires ? esc(t("until {0}", dateText(c.expires, true))) : ""}${c.current ? `${c.expires ? " · " : ""}${t("V0ID.ONLINE signs with it")}` : ""}</div></div>
      <button class="get" data-serial="${esc(c.serial)}" data-name="${esc(c.name)}" onclick="revokeCert(this.dataset.serial, this.dataset.name)">${t("Revoke")}</button></div>`).join("");
  return pageHtml(t("Apple certificates"), `<p class="foot" style="padding-top:0">${t("Your Apple ID's development certificates. It has room for only a few: when an install says it is full, revoke one you no longer use here.")}</p>
    <div class="card ics" style="margin-top:14px">${p.error && !p.list ? `<div class="empty">${esc(tr(p.error))}</div>` : !p.list ? `<div class="empty">${t("Loading…")}</div>`
      : rows || `<div class="empty">${t("None yet: V0ID.ONLINE makes one with the first install.")}</div>`}</div>
    ${p.list && p.at ? foot(p.error ? `${esc(t("As Apple listed them on {0}.", dateText(p.at, true)))} ${esc(tr(p.error))}` : t("Asking Apple…")) : ""}
    <div class="card ics" style="margin-top:22px">
      <button class="li tap act" onclick="act('export_certificate',{bscert:true})">${sq("share", COLOURS.blue)}<span class="grow t">${t("Export to V0ID.ONLINE on another device")}</span></button>
      <button class="li tap act" onclick="act('export_certificate')">${sq("share", COLOURS.indigo)}<span class="grow t">${t("Export V0ID.ONLINE's certificate")}</span></button>
      <button class="li tap act" onclick="pickP12()">${sq("plus", COLOURS.green)}<span class="grow t">${t("Import a certificate")}</span></button></div>`);
};
/** Import: a .bscert or .p12 exported by V0ID.ONLINE on another device, and its password. Any file can be picked (iOS
 *  may not offer one whose kind it does not know): the store checks it. */
function pickP12() {
  pickFile("", (name, base64) => {
    let password = "";
    ask({ title: t("Import a certificate"), ok: t("Import"),
      html: `<p class="ell b">${esc(name)}</p><p class="muted">${t("The password V0ID.ONLINE showed when it exported the file.")}</p>
        <input class="field" id="p12pass" type="text" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="${t("Password")}">`,
      check: () => { password = ($("#p12pass")?.value || "").trim(); if (!password) toast("Enter the file's password.", true); return !!password; },
      run: () => actShown("import_certificate", { base64, password }) });
  });
}
function revokeCert(serial, name) {
  ask({ title: t("Revoke {0}?", name), message: t("Apps signed with it stop opening until they are installed again."), ok: t("Revoke"), danger: true,
    run: () => actShown("revoke_certificate", { serial }) });
}

// ---------------------------------------------------------------- storage and about
let cacheBytes = null, ipaBytes = null, offlineBytes = 0;
const mb = (bytes) => `<span dir="ltr">${Math.round(bytes / 1e6)} MB</span>`;
async function loadCacheSize() { const r = await act("cache_size"); if (r.ok) { cacheBytes = r.cache; ipaBytes = r.ipas; offlineBytes = r.offline || 0; render(); } }
OPEN.storage = () => loadCacheSize();
async function clearFiles(action) { const r = await act(action); toast(r.message, !r.ok); loadCatalog(); loadCacheSize(); }
/** Clear cache keeps the IPAs installed apps are signed from; Clear stored IPAs deletes only those. */
function confirmClearCache() {
  ask({ title: t("Clear the cache?"), message: t("Deletes pictures, the copy of the catalog and downloads no installed app needs. Installed apps and their stored IPAs stay."),
    ok: t("Clear cache"), run: () => clearFiles("clear_cache") });
}
function confirmClearIpas() {
  ask({ title: t("Clear stored IPAs?"), message: t("Deletes the IPA V0ID.ONLINE keeps for each installed app. The apps stay, but without their IPA: Increased Memory Limit or a new icon waits for the next update, a new certificate downloads the app again, and an IPA you added must be added again."),
    ok: t("Clear stored IPAs"), danger: true, run: () => clearFiles("clear_ipas") });
}
function clearOffline() {
  ask({ title: t("Clear offline sources?"), message: t("Source addresses stay. Apps and news reload online."),
    ok: t("Clear"), danger: true, run: () => clearFiles("clear_offline") });
}
VIEWS.storage = () => pageHtml(t("Storage"), `<div class="card ics">
    <button class="li tap" onclick="confirmClearCache()">${sq("image", COLOURS.blue)}<span class="grow t">${t("Clear cache")}</span>
      <span class="val">${cacheBytes != null ? mb(cacheBytes) : ""}</span></button>
    <button class="li tap" onclick="clearOffline()">${sq("layers", COLOURS.indigo)}<span class="grow t">${t("Offline sources")}</span>
      <span class="val">${cacheBytes != null ? mb(offlineBytes) : ""}</span></button>
    <button class="li tap danger" onclick="confirmClearIpas()">${sq("ipa", COLOURS.red)}<span class="grow t">${t("Clear stored IPAs")}</span>
      <span class="val">${ipaBytes != null ? mb(ipaBytes) : ""}</span></button></div>`);
async function reset() {
  await saving;
  if (!(await actShown("reset")).ok) return;
  try { for (const k of ["last", "nav"]) sessionStorage.removeItem(k); localStorage.removeItem("seen-news"); } catch (e) {}
  seenNews.clear();
  C = { apps: [], sources: [], news: [], suggested: [] };
  cacheBytes = ipaBytes = savedCatalog = oversizedCatalog = lastSaved = null;
  offlineBytes = 0;
  for (const k of TABS) stacks[k] = [{ kind: "home" }];
  stacks.setup = [{ kind: "setup" }];
  tab = "featured";
  saveNav();
  render();
  toast("V0ID.ONLINE is reset.");
}
/** Options › Quit V0ID.ONLINE: the exit screen, as the swipe at a tab's home brings it (M17). */
function quit() {
  finishSlide();
  toExitEntry();
}
