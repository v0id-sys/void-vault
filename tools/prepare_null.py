"""Resolve the same verified Tor release used on the device for the Vault ZIP."""
import json
import os
from pathlib import Path
import sys
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from signer import null_bundle as channel
from signer import play_bundle as games
import vault

def emit(name,value):
    print(name,value)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"],"a") as f: print(name+"="+value,file=f)

def main():
    gh=vault.GitHub(os.environ.get("GH_TOKEN",""))
    releases=gh.json("/repos/"+channel.REPO+"/releases?per_page=100")
    scheduled=os.environ.get("GITHUB_EVENT_NAME")=="schedule"
    if not any(channel.rank(r.get("tag_name"))[0]>=10 for r in releases if not r.get("draft") and not r.get("prerelease")):
        emit("build","no" if scheduled else "yes")
        emit("tag","pending")
        return
    tag,size,sha=channel.newest(releases)
    games_list=gh.json("/repos/"+games.REPO+"/releases?per_page=100")
    rid,game_tag,asset,game_size,game_hash=games.newest(games_list)
    def record(tag,name,size,digest,rid):
        return {"tag_name":tag,"id":rid,"assets":[{"name":name,"state":"uploaded","size":size,"digest":"sha256:"+digest}]}
    root=BASE/"bundled"
    root.mkdir(exist_ok=True)
    index={channel.REPO:record(tag,channel.ASSET,size,sha,next(r["id"] for r in releases if r["tag_name"]==tag)),
           games.REPO:record(game_tag,asset,game_size,game_hash,rid)}
    (root/"releases.json").write_text(json.dumps(index))
    emit("game_tag",game_tag)
    if scheduled:
        prior=gh.json("/repos/v0id-sys/void-vault/releases?per_page=50")
        latest=max((r for r in prior if not r.get("draft") and not r.get("prerelease")
                    and r["tag_name"].startswith("void-online-preview-") and r["tag_name"].split("-")[-1].isdigit()),
                   key=lambda r:int(r["tag_name"].split("-")[-1]),default={})
        if f"[NULL {tag}] [ARES {game_tag}]" in (latest.get("body") or ""):
            emit("build","no")
            return
    if size<=17*1024*1024:
        # Use the public, token-free download path. The browser remains independently updatable.
        meta,_=channel.refresh(vault.GitHub(""),vault.inspect_ipa,BASE/"bundled",releases=releases)
        tag=meta["tag"]
    else:
        print("Phone will fetch NULL separately to fit existing signers' update size limit.")
    emit("tag",tag)
    emit("build","yes")

if __name__=="__main__": main()
