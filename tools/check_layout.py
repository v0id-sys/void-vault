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
    const VIEWS={}, S={setup:{paired:false}}, esc=String;
    """+ js + """
    const root=document.querySelector('.pc');
    root.innerHTML=VIEWS.home_featured();
    if(root.querySelector('.void-app-list,#voidSearch,.void-section') || !root.querySelector('.void-feature .void-primary')) throw Error("Unexpected signer home controls");
    if(root.querySelectorAll('.void-feature button').length!==2 ||
       root.querySelector('.void-feature button').textContent!=="Install NULL" ||
       root.querySelector('.void-play-feature button').textContent!=="Install v0id Play" ||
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
