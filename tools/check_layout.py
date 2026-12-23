"""Exercise the actual packaged library with simulated iPhone safe insets in CI."""
from pathlib import Path
from html import escape
import re
import shutil
import subprocess
import tempfile

page = Path("dist/V0ID.ONLINE/app/baristore/page")
css = (page/"base.css").read_text() + (page/"screens.css").read_text()
js = Path("signer/private_library.js").read_text().split("async function voidInitial()")[0]
chrome = shutil.which("google-chrome") or shutil.which("chromium")
if not chrome:
    raise RuntimeError("Chrome is required for the safe-area check")

for width, height, top, side in [(430,932,59,0),(375,812,44,0),(320,568,20,0),(932,430,0,59)]:
    insets = {"top":top, "right":side, "left":side, "bottom":34}
    styles = re.sub(r"env\(safe-area-inset-(\w+)[^)]*\)",lambda m:str(insets[m[1]])+"px",css)
    html = """<!DOCTYPE html><meta charset="utf-8"><style>""" + styles + """</style>
    <div id="views"><div class="pg"><div class="sc"><div class="pc"></div></div></div></div>
    <script>
    const VIEWS={}, S={setup:{paired:false}}, esc=String, ic=()=>"";
    """+ js + """
    const root=document.querySelector('.pc');
    root.innerHTML=VIEWS.home_featured();
    if(root.querySelector('.void-app-list,#voidSearch,.void-section') || !root.querySelector('.void-feature .void-primary')) throw Error("Unexpected signer home controls");
    if(root.querySelectorAll('.void-feature button').length!==2 ||
       root.querySelector('.void-feature button').textContent!=="Install NULL" ||
       root.querySelector('.void-play-feature button').textContent!=="Install ARES" ||
       /Get latest build|Use bundled IPA|WARP/.test(root.textContent)) throw Error("Unexpected NULL controls");
    const rect=root.querySelector('.void-head h1').getBoundingClientRect();
    const clipped=[...document.querySelectorAll('.void-head,.void-head *,.void-overview div,.void-overview strong,.void-dash,.pc')]
      .filter(el=>el.clientWidth>0 && el.scrollWidth>el.clientWidth+1);
    const topInset="""+str(top)+""", sideInset="""+str(side)+""";
    if(rect.width>0 && rect.height>0 && rect.y>=topInset && rect.y<topInset+65 &&
       rect.x>=sideInset && rect.right<=root.getBoundingClientRect().right+1 && rect.right<=innerWidth-sideInset+1 && !clipped.length &&
       parseFloat(getComputedStyle(root.querySelector('.void-dash')).paddingTop)>=topInset+12){
       root.innerHTML=voidDashboard(true);
       if(parseFloat(getComputedStyle(root.querySelector('.void-dash')).paddingTop)<=24)
         parent.document.body.dataset.layout='pass';
    }
    parent.document.body.append('bounds='+JSON.stringify(rect)+' overflow='+clipped.map(el=>el.className));
    </script>"""
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)/"library.html"
        # Headless Chrome enforces a minimum outer window width. Use a sized
        # inner viewport and require the exact dimensions under test.
        html = html.replace('if(rect.width>0',f'if(innerWidth==={width} && innerHeight==={height} && rect.width>0')
        p.write_text(f'<!DOCTYPE html><body><iframe width="{width}" height="{height}" srcdoc="{escape(html)}"></iframe></body>')
        result = subprocess.run([chrome,"--headless","--disable-gpu","--no-sandbox","--disable-background-networking",
            "--user-data-dir="+td+"/chrome",f"--window-size={width},{height}","--dump-dom",p.as_uri()],
            check=True,capture_output=True,text=True,timeout=30)
        print(width,result.stdout.split("</iframe>")[-1][:300])
        if 'data-layout="pass"' not in result.stdout:
            raise RuntimeError(f"{width}px library layout failed: {result.stderr[-300:]}")

# Render the production application shell with fixed local state and no device requests.
import json
assets=[p for p in re.findall(r'src="page/([^"]+\.js)"',(page/'index.html').read_text()) if p!='boot.js']
scripts='\n'.join('<script>'+ (page/name).read_text().replace('</script>', '<\\/script>')+'</script>' for name in assets)
snapshots=Path("ui-checks")
snapshots.mkdir(exist_ok=True)
for view in ('home_featured','home_options','help'):
    style=re.sub(r"env\(safe-area-inset-(\w+)[^)]*\)",lambda m:{"top":"56px","bottom":"34px","left":"0","right":"0"}[m[1]],css)
    source="""<!doctype html><html lang="en" data-theme="dark"><meta charset="utf-8"><style>"""+style+"""</style>
    <body><div id="pipwrap"><canvas width="640" height="352" id="pipcv"></canvas><video muted id="pipvid"></video></div><div id="exit"></div><div id="closing"></div><div id="app"><nav id="side" hidden></nav><main id="views"><div class="pg"><div class="sc"><div class="pc"></div></div><div class="pbar"></div></div></main><nav id="tabs"></nav></div><div id="ovl"></div>
    <script>window.fetch=()=>Promise.reject(Error('offline test')); window.errors=[];window.onerror=(e)=>window.errors.push(String(e));</script>"""+scripts+"""
    <script>
    S={installed:[{}],setup:{paired:true,signed_in:false,enterprise:[]},settings:{setup_done:true}};
    voidLibrary={build:27,featured:{available:true,version:'1.0.0',build:'39',bytes:5500000},play:{available:true,version:'1.1.0',build:'12',bytes:310000000}};
    const screenName="""+json.dumps(view)+""";
    const target=document.querySelector('.pc');
    target.innerHTML=VIEWS[screenName]();
    const nav=document.getElementById('tabs');
    if(screenName==='help'){
        nav.hidden=true;
        document.querySelector('.pbar').innerHTML=barHtml;
        target.querySelector('summary').click();
        if(!target.querySelector('details[open]') || target.querySelector('a[href]') || /donat|sponsor|baristore/i.test(target.textContent)) throw Error('Invalid local help');
    } else {
        nav.innerHTML=TABS.map(k=>'<button class="'+(k===(screenName==='home_options'?'options':'featured')?'on':'')+'">'+tabIcon(k)+'<span>'+tabName(k)+'</span></button>').join('');
        if(!target.querySelector('button[onclick*="help"]')) throw Error('Missing help link');
    }
    if(!window.errors.length && target.scrollWidth<=target.clientWidth+1 && target.querySelectorAll('button').length)
        parent.document.body.dataset.passed='yes';
    parent.document.body.append(window.errors.join(' '));
    </script></body></html>"""
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'check.html'
        p.write_text('<!doctype html><body style="margin:0;background:#0a0b0e"><iframe style="border:0" width="430" height="932" srcdoc="'+escape(source)+'"></iframe></body>')
        args=[chrome,'--headless','--disable-gpu','--no-sandbox','--disable-background-networking','--user-data-dir='+td+'/profile','--window-size=480,960','--hide-scrollbars']
        result=subprocess.run(args+['--dump-dom',p.as_uri()],check=True,capture_output=True,text=True,timeout=30)
        print(view,result.stdout.split('</iframe>')[-1][:400])
        if 'data-passed="yes"' not in result.stdout:
            raise RuntimeError(view+' shell check failed')
        subprocess.run(args+['--screenshot='+str((snapshots/(view+'.png')).resolve()),p.as_uri()],check=True,capture_output=True,timeout=30)
