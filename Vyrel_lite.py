"""Vyrel: your PC chat assistant. Needs Ollama with llama3.2. Lite version: run "ollama pull llama3.2:1b" once, then python vyrel_lite.py"""
import difflib, json, os, re, secrets, socket, subprocess, sys, threading, urllib.request, webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote_plus

HOST, TOKEN, pending = "127.0.0.1:8765", secrets.token_hex(16), {}
APPS = {"notepad": "notepad", "calculator": "calc", "chrome": "chrome", "paint": "mspaint",
        "explorer": "explorer", "settings": "ms-settings:"}
SITES = {"youtube": "https://www.youtube.com/results?search_query=",
         "google": "https://www.google.com/search?q="}
RULES = ("Turn the message into JSON with keys action, target, query. Fix spelling. action is "
         "app, youtube, google or chat. For app, target is one of: " + ", ".join(APPS) + ". "
         "For youtube or google, query is the search; if the user says anything or something, "
         "invent a specific family friendly one. Use chat for everything else.")


def ollama(messages, wait=300, **extra):
    # keep_alive holds the model in memory so later replies start quickly
    extra["options"] = {"num_ctx": 2048, "num_predict": 700, **extra.get("options", {})}
    body = json.dumps({"model": "llama3.2:1b", "messages": messages,
                       "keep_alive": "30m", **extra}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", body,
                                 {"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=wait)


def warm_up():
    try:
        ollama([], stream=False).close()
    except OSError:
        print("Ollama is not running yet. Start it to chat.")


def app_plan(name):
    return f"open {name}", lambda: os.startfile(APPS[name]) or f"Opened {name}."


def site_plan(site, query):
    url = SITES[site] + quote_plus(query) if query else f"https://www.{site}.com"
    what = f"search {site} for {query}" if query else f"open {site}"
    return what, lambda: webbrowser.open(url) and f"Done: {what}."


def quick_plan(msg):
    """Common commands, understood instantly without asking the model."""
    text = msg.strip().rstrip(".!?")
    m = re.fullmatch(r"(?:open|launch|start) (\w+)", text, re.I)
    if m:
        name = m[1].lower()
        if name in APPS:
            return app_plan(name)
        if name in SITES:
            return site_plan(name, "")
    m = re.fullmatch(r"(?:search|play) (.+) on (youtube|google)", text, re.I)
    if m and m[1].lower() not in ("anything", "something"):
        return site_plan(m[2].lower(), m[1])
    m = re.fullmatch(r"search (youtube|google) for (.+)", text, re.I)
    if m:
        return site_plan(m[1].lower(), m[2])
    return None


def plan_for(msg):
    """Returns (description, function) for a PC action, or None for normal chat."""
    if msg.lower().startswith("run "):
        cmd = msg[4:]
        return f"run this command: {cmd}", lambda: run(cmd)
    quick = quick_plan(msg)
    if quick:
        return quick
    words = msg.lower().split()[:6]
    if not any(difflib.get_close_matches(w, ["open", "search", "play", "launch", "start"], 1, 0.7)
               for w in words):
        return None
    with ollama([{"role": "system", "content": RULES}, {"role": "user", "content": msg}],
                stream=False, format="json", options={"temperature": 0, "num_predict": 80}) as r:
        p = json.loads(json.load(r)["message"]["content"])
    action, target = p.get("action"), str(p.get("target") or "").lower()
    if action == "app" and target in APPS:
        return app_plan(target)
    if action in SITES:
        return site_plan(action, str(p.get("query") or ""))
    return None


def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, errors="replace",
                       timeout=30, stdin=subprocess.DEVNULL)
    return (r.stdout + r.stderr)[-3000:] or "Done."


PAGE = r"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Vyrel</title><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3ClinearGradient id='g' gradientUnits='userSpaceOnUse' x2='40' y2='40'%3E%3Cstop stop-color='%23ffb347'/%3E%3Cstop offset='.5' stop-color='%23ff4ecd'/%3E%3Cstop offset='1' stop-color='%238b5cff'/%3E%3C/linearGradient%3E%3Cpath d='M20 1l16.5 9.5v19L20 39 3.5 29.500v-19z' fill='%23160a1f' stroke='url(%23g)' stroke-width='1.5'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(0 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(60 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(120 20 20)'/%3E%3Ccircle cx='20' cy='20' r='4' fill='white'/%3E%3C/svg%3E">
<style>
:root{--bg:#120916;--side:#1d1027;--card:#2b1836;--ink:#eef0ff;--mut:#9ea3c9;--a:#a45cff}
*{box-sizing:border-box}body{margin:0;display:flex;height:100vh;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,sans-serif}
button,input,select,textarea{font:inherit;color:inherit;background:var(--card);border:1px solid #ffffff1a;border-radius:12px;padding:8px 12px}
button{cursor:pointer;transition:.15s}button:hover{border-color:var(--a)}
aside{width:250px;flex-shrink:0;background:var(--side);display:flex;flex-direction:column;gap:8px;padding:12px;transition:margin .2s}
body.closed aside{margin-left:-250px}
.brand{display:flex;gap:10px;align-items:center;font-size:22px;font-weight:700}
#list{flex:1;overflow:auto}
.chat{display:flex;margin:4px 0}.chat button{background:none;border-color:transparent}
.chat button:first-child{flex:1;text-align:left;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.chat.on{background:var(--card);border-radius:12px}
section{flex:1;display:flex;flex-direction:column;min-width:0}
header{padding:10px}#msgs{flex:1;overflow:auto;padding:0 max(16px,calc(50% - 380px))}
.m{margin:14px 0;white-space:pre-wrap;overflow-wrap:anywhere}.new{animation:up .2s ease}
.user{background:var(--a);color:#fff;padding:10px 15px;border-radius:18px 18px 4px 18px;width:fit-content;max-width:85%;margin-left:auto}
.m:empty:after{content:"● ● ●";color:var(--mut);animation:pulse .8s infinite alternate}
.ask{display:flex;gap:8px;margin-top:8px}
.copy{display:block;font-size:12px;padding:2px 8px;margin-top:4px;color:var(--mut)}
@keyframes up{from{opacity:0;transform:translateY(8px)}}@keyframes pulse{to{opacity:.2}}
form{display:flex;gap:8px;margin:12px max(12px,calc(50% - 380px));background:var(--side);padding:8px;border-radius:20px}
#text{flex:1;min-width:0}#go{background:var(--a);color:#fff}
dialog{background:var(--side);color:var(--ink);border:1px solid #ffffff22;border-radius:20px;width:min(440px,94%);animation:up .2s}
dialog::backdrop{background:#0009}label{display:block;margin:8px 0;color:var(--mut)}
label>*{display:block;width:100%}

:root{--c:#ff4ecd;--p:#8b5cff;--logo:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3ClinearGradient id='g' gradientUnits='userSpaceOnUse' x2='40' y2='40'%3E%3Cstop stop-color='%23ffb347'/%3E%3Cstop offset='.5' stop-color='%23ff4ecd'/%3E%3Cstop offset='1' stop-color='%238b5cff'/%3E%3C/linearGradient%3E%3Cpath d='M20 1l16.5 9.5v19L20 39 3.5 29.500v-19z' fill='%23160a1f' stroke='url(%23g)' stroke-width='1.5'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(0 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(60 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(120 20 20)'/%3E%3Ccircle cx='20' cy='20' r='4' fill='white'/%3E%3C/svg%3E")}
body{background:#0d0612;isolation:isolate;overflow:hidden}
body:before{content:"";position:fixed;inset:-30%;z-index:-2;background:radial-gradient(circle at 25% 30%,#ff4ecd38,transparent 32%),radial-gradient(circle at 75% 25%,#8b5cff42,transparent 32%),radial-gradient(circle at 55% 80%,#ff9d3c30,transparent 30%);animation:drift 16s ease-in-out infinite alternate}
body:after{content:"";position:fixed;inset:0;z-index:-1;background:linear-gradient(#ffffff09 1px,transparent 1px) 0 0/40px 40px,linear-gradient(90deg,#ffffff09 1px,transparent 1px) 0 0/40px 40px;animation:grid 6s linear infinite}
@keyframes drift{to{transform:translate(8%,6%) rotate(18deg);filter:hue-rotate(70deg)}}
@keyframes grid{to{background-position:0 40px,40px 0}}
@keyframes flow{to{background-position:200% 0}}
@keyframes glow{50%{box-shadow:0 0 22px var(--p);text-shadow:0 0 12px var(--c);border-color:var(--c)}}
aside,form{background:#1a0d22cc;backdrop-filter:blur(16px);border:1px solid #ff4ecd2e}
aside{transition:margin .35s cubic-bezier(.2,.9,.3,1.15),opacity .25s}body.closed aside{opacity:0}
.brand{letter-spacing:3px;text-shadow:0 0 14px var(--c)}
.chat{transition:transform .2s}.chat:hover{transform:translateX(5px)}
.chat.on{box-shadow:inset 3px 0 var(--c)}.chat.live{border-radius:12px;box-shadow:0 0 8px var(--c);animation:glow 1.2s infinite}
button:hover{box-shadow:0 0 14px #ff4ecd66}
#go,.user,#new{background:linear-gradient(90deg,#b8246f,#7c3cff,#b8246f);background-size:200% 0;animation:flow 5s linear infinite}
#go,#add{width:44px;height:44px;flex:none;border-radius:50%;font-size:20px;padding:0}
form:focus-within{box-shadow:0 0 24px #ff4ecd40}#text{background:none;border:0;outline:0}
.assistant{position:relative;padding-left:44px;min-height:32px}
.assistant:before{content:"";position:absolute;left:0;top:0;width:32px;height:32px;background:var(--logo)}
.assistant strong{background:#ff4ecd24;color:#ffc2ec;padding:0 4px;border-radius:5px}
.m code{background:#ffffff18;border-radius:5px;padding:1px 5px}.m pre{background:#0a040d;border:1px solid #ff4ecd33;border-radius:12px;padding:12px;overflow:auto;margin:6px 0}.m pre code{background:none;padding:0}
.m img{display:block;max-width:240px;width:100%;border-radius:12px;margin-bottom:6px}
#prev{position:fixed;bottom:84px;left:50%;transform:translateX(-50%)}#prev img{height:64px;vertical-align:middle;border-radius:8px}
.hero{text-align:center;margin-top:18vh;animation:up .4s}.hero img{width:96px;filter:drop-shadow(0 0 24px var(--c))}
/* selected chat */
.chat{position:relative;border:1px solid transparent;border-radius:12px;align-items:center}
.chat button,.chat button:hover{box-shadow:none;border-color:transparent;background:none;transform:none}
.chat.on{border:1px solid transparent;box-shadow:0 0 16px #ff4ecd66;background:linear-gradient(#2a1236,#2a1236) padding-box,linear-gradient(90deg,#ffb347,#ff4ecd,#8b5cff,#ffb347) border-box;background-size:200% 0;animation:flow 3s linear infinite}
.chat.on:after{content:"";position:absolute;right:46px;width:8px;height:8px;border-radius:50%;background:#ffb347;box-shadow:0 0 10px 3px #ff9d3c;animation:pulse .9s infinite alternate}
.chat.on button:first-child{padding-right:28px;font-weight:600}
.chat.live{animation:flow 1s linear infinite,glow 1.2s infinite}
.cb{border:1px solid #ff4ecd44;border-radius:12px;overflow:hidden;margin:8px 0;background:#0a040d;white-space:normal}
.cb>div{display:flex;justify-content:space-between;align-items:center;padding:4px 12px;background:#2b1836;font-size:12px}.cc{font-size:12px;padding:2px 8px}
.cb pre{margin:0!important;border:0!important;white-space:pre;overflow-wrap:normal}
.k{color:#ff7ad9}.s{color:#9ef08a}.n{color:#ffb347}.c{color:#8b86a8;font-style:italic}
@media(max-width:600px){aside{position:fixed;z-index:2;height:100%}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media(max-width:600px){body{height:100dvh}input,select,textarea{font-size:16px}
aside{width:min(280px,85vw);height:100dvh;padding-bottom:calc(12px + env(safe-area-inset-bottom))}body.closed aside{margin-left:calc(-1 * min(280px,85vw))}
aside{background:#1d1027}header{padding:calc(8px + env(safe-area-inset-top)) 8px 4px}#msgs{padding:0 12px}
form{margin:8px 8px calc(8px + env(safe-area-inset-bottom));gap:6px}.assistant{padding-left:38px}.chat button{min-height:44px}}
</style>
<aside>
 <div class="brand"><img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'%3E%3ClinearGradient id='g' gradientUnits='userSpaceOnUse' x2='40' y2='40'%3E%3Cstop stop-color='%23ffb347'/%3E%3Cstop offset='.5' stop-color='%23ff4ecd'/%3E%3Cstop offset='1' stop-color='%238b5cff'/%3E%3C/linearGradient%3E%3Cpath d='M20 1l16.5 9.5v19L20 39 3.5 29.500v-19z' fill='%23160a1f' stroke='url(%23g)' stroke-width='1.5'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(0 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(60 20 20)'/%3E%3Cellipse cx='20' cy='20' rx='14' ry='5.5' fill='none' stroke='url(%23g)' stroke-width='1.8' transform='rotate(120 20 20)'/%3E%3Ccircle cx='20' cy='20' r='4' fill='white'/%3E%3C/svg%3E" width="36" height="36" alt="Vyrel logo">Vyrel</div>
 <button id="new">+ New chat</button><div id="list"></div>
 <button id="profile"></button>
</aside>
<section>
 <header><button id="menu" aria-label="Show or hide chats">☰</button></header>
 <div id="msgs"></div>
 <div id="prev" hidden></div><form id="f"><input id="file" type="file" accept="image/*" hidden><button type="button" id="add" aria-label="Add image">+</button><input id="text" placeholder="Message Vyrel" autocomplete="off" autofocus><button id="go" aria-label="Send">➤</button></form>
</section>
<dialog id="box">
 <h3>Profile and settings</h3>
 <label>Your name<input id="user"></label>
 <label>What Vyrel should remember about you<textarea id="about" rows="3"></textarea></label>
 <label>Personality<select id="mood"><option>friendly</option><option>professional</option><option>funny</option><option>calm teacher</option></select></label>
 <label>Reply mode<select id="mode"><option>smart</option><option>fast</option></select></label>
 <label>Language<select id="lang"><option>english</option><option>hindi</option></select></label>
 <label>Voice replies<select id="speak"><option>on</option><option>off</option></select></label>
 <label>Voice gender<select id="gender"><option>any</option><option>female</option><option>male</option></select></label>
 <label>Voice<select id="voice"></select></label>
 <label>Speed<input id="rate" type="range" min="0.6" max="1.6" step="0.1"></label>
 <button id="save">Save</button> <button id="close">Cancel</button>
</dialog>
<script>
const $=id=>document.getElementById(id);
// copying also works on a phone over plain http
const copy=async t=>{if(navigator.clipboard)return navigator.clipboard.writeText(t);const a=document.createElement("textarea");a.value=t;document.body.append(a);a.select();const ok=document.execCommand("copy");a.remove();if(!ok)throw Error()};
const load=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))||d}catch{return d}};
let cfg=Object.assign({user:"You",about:"",mood:"friendly",speak:"on",gender:"any",voice:"",rate:1,mode:"smart",lang:"english"},load("nova-cfg",{}));
let chats=load("nova-chats",[]),cur=chats[0],ctl=null;
const save=()=>{try{localStorage.setItem("nova-cfg",JSON.stringify(cfg));try{localStorage.setItem("nova-chats",JSON.stringify(chats))}catch{localStorage.setItem("nova-chats",JSON.stringify(chats,(k,v)=>k==="img"?undefined:v))}}catch{}};
chats.forEach(c=>delete c.live);
const el=(tag,text,cls)=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e};
const post=(url,data,signal)=>fetch(url,{method:"POST",headers:{"X-Token":"TOKEN"},body:JSON.stringify(data),signal});
const esc=t=>t.replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const KW=/^(def|class|return|if|elif|else|for|while|in|import|from|as|try|except|finally|with|lambda|pass|break|continue|and|or|not|is|None|True|False|function|const|let|var|new|async|await|catch|throw|switch|case|null|true|false|this|export|default|public|private|static|void|int|float|char|bool|string|include|using|SELECT|FROM|WHERE)$/;
const paintCode=(c,lang)=>c.split(/(\/\*[\s\S]*?\*\/|(?<!:)\/\/.*|<!--[\s\S]*?-->|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|#.*|\b\d+(?:\.\d+)?\b|\b[A-Za-z_]\w*\b)/).map((t,i)=>{if(!(i%2))return esc(t);
 let k=/^["'`]/.test(t)?"s":/^(\/\/|\/\*|<!--)/.test(t)?"c":t[0]==="#"?(/^(py|python|sh|bash|yaml|)$/i.test(lang)?"c":""):/^\d/.test(t)?"n":KW.test(t)?"k":"";
 return k?'<span class="'+k+'">'+esc(t)+"</span>":esc(t)}).join("");
const block=p=>{const h=p.match(/^([\w+#-]*)\n/),lang=h?h[1]:"",code=h?p.slice(h[0].length):p;return '<div class="cb"><div>'+esc(lang||"code")+'<button type="button" class="cc">Copy code</button></div><pre><code>'+paintCode(code,lang)+"</code></pre></div>"};
const md=t=>t.split("```").map((p,i)=>i%2?block(p):esc(p).replace(/`([^`\n]+)`/g,"<code>$1</code>").replace(/\*\*(.+?)\*\*/g,"<strong>$1</strong>").replace(/\*(\S[^*\n]*?)\*/g,"<em>$1</em>").replace(/^#{1,6} (.+)$/gm,"<strong>$1</strong>").replace(/^\s*[*-] /gm,"• ")).join("");
const show=(d,m)=>{if(m.role==="assistant"&&!m.raw)d.innerHTML=md(m.content);else d.textContent=m.content};
let pic="";
const clearPic=()=>{pic="";$("prev").hidden=true;$("file").value=""};
$("msgs").addEventListener("click",e=>{const b=e.target.closest(".cc");if(b)copy(b.closest(".cb").querySelector("code").textContent).then(()=>b.textContent="Copied ✓")});
$("add").onclick=()=>$("file").click();
$("file").onchange=async()=>{const f=$("file").files[0];if(!f)return;
 try{const im=await createImageBitmap(f),k=Math.min(1,512/Math.max(im.width,im.height)),c=document.createElement("canvas");
 c.width=im.width*k;c.height=im.height*k;const x=c.getContext("2d");x.fillStyle="#fff";x.fillRect(0,0,c.width,c.height);x.drawImage(im,0,0,c.width,c.height);
 pic=c.toDataURL("image/jpeg",.8);const v=new Image(),r=el("button","✕");v.src=pic;r.onclick=clearPic;$("prev").replaceChildren(v,r);$("prev").hidden=false}
 catch{alert("I couldn't read that image.")}};
const down=()=>{$("msgs").scrollTop=1e9};
function stop(){if(ctl)ctl.abort();speechSynthesis.cancel()}
function newChat(){
 clearPic();cur=chats.find(c=>!c.msgs.length);
 if(!cur){cur={title:"New chat",msgs:[]};chats.unshift(cur)}
 draw();$("text").focus();
}
function draw(){
 $("profile").textContent="👤 "+cfg.user+" · Settings";
 $("list").replaceChildren(...chats.map(c=>{
  const row=el("div","","chat"+(c===cur?" on":"")+(c.live?" live":"")),open=el("button",c.title),del=el("button","✕");
  open.onclick=()=>{clearPic();cur=c;draw()};
  del.onclick=()=>{if(del.textContent==="✕"){del.textContent="Delete?";return}if(c.live)stop();chats=chats.filter(x=>x!==c);if(cur===c)cur=chats[0];if(!cur)newChat();else draw();save()};
  row.append(open,del);return row}));
 $("msgs").replaceChildren(...cur.msgs.map(bubble));
 if(!cur.msgs.length){const h=el("div","","hero"),v=new Image();v.src=document.querySelector("link[rel=icon]").href;h.append(v,el("h2","Hi "+cfg.user+", what shall we do?"));$("msgs").append(h)}
 down();
}
function bubble(m){
 const d=el("div","","m "+m.role+(m.seen?"":" new"));m.node=d;m.seen=1;show(d,m);
 if(m.img){const v=new Image();v.src=m.img;d.prepend(v)}
 if(m.ask){
  const row=el("div","","ask"),yes=el("button","Allow"),no=el("button","Deny");
  const answer=async ok=>{const id=m.ask;delete m.ask;row.remove();
   m.raw=ok;try{m.content=ok?await(await post("/allow",{id})).text():"Okay, I won't."}catch{m.content="Vyrel is not running."}
   save();draw()};
  yes.onclick=()=>answer(true);no.onclick=()=>answer(false);row.append(yes,no);d.append(row)}
 else if(m.role==="assistant"&&m.content){
  const b=el("button","Copy","copy");
  b.onclick=()=>copy(m.content).then(()=>b.textContent="Copied");
  d.append(b)}
 return d;
}
function busy(b){$("go").textContent=b?"■":"➤";$("go").ariaLabel=b?"Stop":"Send"}
$("f").onsubmit=async e=>{
 e.preventDefault();if(ctl)return;
 const img=pic,text=$("text").value.trim()||(img?"Describe this image.":"");if(!text)return;clearPic();
 $("text").value="";speechSynthesis.cancel();
 const chat=cur;chat.msgs.forEach(m=>delete m.ask);
 if(!chat.msgs.length)chat.title=text.slice(0,30);
 if(/^remember /i.test(text))cfg.about+=text.slice(9)+". ";
 chat.msgs.push({role:"user",content:text,img:img||undefined});chat.live=true;
 const seen=chat.msgs.slice(-4).reverse().find(x=>x.img);
 const history=chat.msgs.slice(-6).map(m=>({role:m.role,content:m.content}));
 const m={role:"assistant",content:""};chat.msgs.push(m);
 const mine=ctl=new AbortController();draw();m.node.replaceChildren();busy(true);
 let frame=0;
 const paint=()=>{frame=0;const box=$("msgs"),low=box.scrollHeight-box.scrollTop-box.clientHeight<80;show(m.node,m);if(low)down()};
 try{
  const r=await post("/chat",{history,img:seen?seen.img.split(",")[1]:"",fresh:!!img,mode:cfg.mode,lang:cfg.lang,user:cfg.user,about:cfg.about,mood:cfg.mood},mine.signal);
  const ask=r.headers.get("X-Ask"),reader=r.body.getReader(),dec=new TextDecoder();
  for(;;){const{done,value}=await reader.read();if(done)break;
   m.content+=dec.decode(value,{stream:true});
   if(!frame)frame=requestAnimationFrame(paint)}
  if(ask)m.ask=ask;else say(m.content);
 }catch(err){m.content+=err.name==="AbortError"?" (stopped)":"I can't reach Vyrel. Restart it and refresh."}
 cancelAnimationFrame(frame);delete chat.live;
 if(ctl===mine){ctl=null;busy(false)}
 save();draw();
};
$("text").onkeydown=e=>{if(e.key==="Enter"&&ctl)e.preventDefault()};
$("go").onclick=e=>{if(ctl){e.preventDefault();stop()}};
document.onkeydown=e=>{if(e.key==="Escape")stop()};
const FEMALE=/female|swara|kalpana|हिन्दी|zira|heera|neerja|aria|jenny|sonia|susan|hazel|samantha/i,MALE=/\bmale|madhur|hemant|david|mark|ravi|prabhat|guy|ryan|george|daniel/i;
function say(t){
 if(cfg.speak!=="on")return;
 const code=cfg.lang==="hindi"?"hi":"en",all=speechSynthesis.getVoices().filter(v=>v.lang.startsWith(code));
 const fit=all.filter(v=>cfg.gender==="any"||(cfg.gender==="female"?FEMALE:MALE).test(v.name));
 const u=new SpeechSynthesisUtterance(t.replace(/```[\s\S]*?```/g," ").replace(/[*#`]|\p{Extended_Pictographic}/gu,"").slice(0,600));
 u.voice=all.find(v=>v.name===cfg.voice)||fit.find(v=>/natural/i.test(v.name))||fit[0]||null;
 u.lang=u.voice?u.voice.lang:code+"-IN";u.rate=+cfg.rate;speechSynthesis.speak(u);
}
const KEYS=["lang","mode","user","about","mood","speak","gender","voice","rate"];
$("profile").onclick=()=>{
 $("voice").replaceChildren(new Option("Automatic",""),...speechSynthesis.getVoices().filter(v=>/^(en|hi)/.test(v.lang)).map(v=>new Option(v.name,v.name)));
 KEYS.forEach(k=>$(k).value=cfg[k]);$("box").showModal()};
$("save").onclick=()=>{KEYS.forEach(k=>cfg[k]=$(k).value);cfg.user=cfg.user||"You";save();draw();$("box").close()};
$("close").onclick=()=>$("box").close();
$("new").onclick=newChat;
$("menu").onclick=()=>document.body.classList.toggle("closed");
if(innerWidth<600)document.body.classList.add("closed");
// on phones, close the side panel after picking a chat
document.querySelector("aside").addEventListener("click",e=>{const b=e.target.closest("button");if(innerWidth<600&&b&&b.textContent!=="✕"&&b.textContent!=="Delete?")document.body.classList.add("closed")});
if(cur)draw();else newChat();
</script>
<style>
header{display:flex;justify-content:space-between;align-items:center}
.cards{display:grid;grid-template-columns:1fr 1fr;gap:10px;max-width:520px;margin:18px auto}
.cards button{text-align:left;padding:14px;border-radius:14px}
/* calm, realistic look */
body{background:#111214}
body:before{background:radial-gradient(circle at 20% 15%,#8b5cff1f,transparent 40%),radial-gradient(circle at 85% 85%,#ff9d3c14,transparent 40%);animation:drift 30s ease-in-out infinite alternate}
body:after{display:none}
aside,form,dialog{background:#1a1b1f;border:1px solid #ffffff14;backdrop-filter:none;box-shadow:0 8px 24px #0004}
aside{border-width:0 1px 0 0}
button,input,select,textarea{background:#232428}
button:hover{background:#2c2d33;border-color:#ffffff2e;box-shadow:none}
.brand{letter-spacing:0;text-shadow:none}
.chat:hover{transform:none}
.chat.on{background:#2c2d33;border-color:#ffffff1f;box-shadow:none;animation:none}
.chat.on:after{display:none}
.chat.live{border-color:#a45cff;animation:glow 1.6s infinite}
@keyframes glow{50%{box-shadow:0 0 10px #a45cff99}}
@keyframes up{from{opacity:0;transform:translateY(6px)}}
#go,#new,.user{background:#6d4fd1;animation:none;box-shadow:none}
#go:hover,#new:hover{background:#7d60df}
form:focus-within{box-shadow:0 0 0 2px #8b5cff66}#text{background:none}
.assistant strong{background:none;color:#fff;padding:0}
.cb{box-shadow:none;border-color:#ffffff1f;background:#0c0d0f}.cb>div{background:#232428}
.hero h2{color:#eee;font-weight:600}.hero img{filter:none;width:72px}
/* light on the PC: nothing repaints all the time */
body:before{animation:none;inset:0}.new,.cards button{animation:none}
.chat.live{animation:none;box-shadow:0 0 8px #a45cff}
.hero h2{animation:none}*{transition:none!important}
/* lite */
*{animation:none!important;transition:none!important}body:before,body:after{display:none}
aside,form,dialog,.cb{box-shadow:none!important}label:has(#mode){display:none}
</style>
<script>
(()=>{
const box=document.getElementById("msgs"),input=document.getElementById("text");
const IDEAS=["🚀 Give me a wild project idea","💻 Write a Python snake game","🎵 Play lofi on youtube","🧠 Quiz me on something fun"];
const cards=()=>{const h=box.querySelector(".hero");if(!h||h.querySelector(".cards"))return;const w=document.createElement("div");w.className="cards";
 IDEAS.forEach((t,i)=>{const b=document.createElement("button");b.textContent=t;b.style.animationDelay=i*.1+"s";
  b.onclick=()=>{if(ctl)return;input.value=t.slice(t.indexOf(" ")+1);document.getElementById("f").requestSubmit()};w.append(b)});h.append(w)};
new MutationObserver(cards).observe(box,{childList:true});cards();
// colour themes
let hue=0;try{hue=+localStorage.getItem("vyrel-hue")||0}catch{}
const theme=document.createElement("button"),paint=()=>document.documentElement.style.filter=hue?"hue-rotate("+hue+"deg)":"";
theme.textContent="🎨 Theme";theme.onclick=()=>{hue=(hue+70)%350;paint();try{localStorage.setItem("vyrel-hue",hue)}catch{}};
hue=0;
})();
</script>
"""
PHONE = "phone" in sys.argv[1:]
KEY, LAN = secrets.token_hex(6), ""


class Handler(BaseHTTPRequestHandler):
    def head(self, kind="text/plain", ask=None):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        if ask:
            self.send_header("X-Ask", ask)
        self.end_headers()

    def out(self, text):
        self.wfile.write(text.encode())
        self.wfile.flush()

    def log_message(self, *args):
        pass  # keeps the window clean

    def local(self):
        return self.client_address[0] == "127.0.0.1"

    def allowed_host(self):
        return self.headers.get("Host") in ([HOST, LAN] if PHONE else [HOST])

    def do_GET(self):
        if not self.allowed_host() or self.path != ("/" if self.local() else "/?key=" + KEY):
            return self.send_error(404)
        self.head("text/html")
        self.out(PAGE.replace('"TOKEN"', f'"{TOKEN}"'))

    def do_POST(self):
        if not self.allowed_host() or self.headers.get("X-Token") != TOKEN:
            return self.send_error(403)
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            if self.path == "/allow" and self.local():  # only runs what you were asked about, once
                action = pending.pop(data["id"], None)
                result = action() if action else "That request expired. Please ask again."
                self.head()
                return self.out(result or "I could not do that.")
            self.chat(data)
        except (BrokenPipeError, ConnectionError):
            pass  # you pressed Stop
        except Exception as e:
            self.head()
            why = str(e)
            if "timed out" in why:
                why = "the model took too long. Close other heavy apps and try again."
            elif "404" in why:
                why = "a model is missing. Run: ollama pull llama3.2:1b (for images: ollama pull moondream)"
            self.out(f"Something went wrong: {why}")

    def chat(self, data):
        history = data["history"]
        msg = history[-1]["content"]
        if msg.lower().strip(" ?") in ("time", "what time is it"):
            self.head()
            return self.out(datetime.now().strftime("It is %I:%M %p"))
        # phones can chat, but never control this PC
        plan = None if data.get("fresh") or not self.local() else plan_for(msg)
        if plan:
            key = secrets.token_hex(8)
            pending[key] = plan[1]
            self.head(ask=key)
            return self.out(f"May I {plan[0]}?")
        system = (f"You are Vyrel, a {data['mood']} assistant. The user is {data['user']}. "
                  f"About them: {data['about']} Keep replies short unless asked for detail. "
                  "Use **bold** for key words. Add one or two emojis. "
                  "Put code in ``` blocks with the language name.")
        if data.get("lang") == "hindi":
            system += " Reply in professional Hindi (Devanagari script). Keep code in English."
        else:
            system += " Reply in English."
        if not self.local():
            system += " You cannot open apps or run commands from this device."
        extra = {}
        if data.get("mode") == "fast":
            extra["model"] = "llama3.2:1b"
        if data.get("lang") == "hindi":  # gemma3 writes better Hindi
            extra["model"] = "gemma3"
        messages, wait = [{"role": "system", "content": system}] + history, 300
        if data.get("lang") == "hindi" and not data.get("img"):
            extra["keep_alive"] = "2m"  # free the big model soon
        if data.get("img"):  # a small vision model; free memory for it first
            for name in ("llama3.2", "llama3.2:1b", "gemma3"):
                try:
                    ollama([], model=name, keep_alive=0, stream=False).close()
                except OSError:
                    pass  # that model is not installed
            messages = [{"role": "user", "content": msg, "images": [data["img"]]}]
            extra, wait = {"model": "moondream", "keep_alive": "1m", "options": {"num_predict": 300}}, 900
        with ollama(messages, wait, stream=True, **extra) as r:
            self.head()
            for line in r:
                self.out(json.loads(line).get("message", {}).get("content", ""))


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0" if PHONE else "127.0.0.1", 8765), Handler)
    threading.Thread(target=warm_up, daemon=True).start()
    webbrowser.open("http://" + HOST)
    print("Vyrel is running. Close this window to stop it.")
    if PHONE:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            LAN = probe.getsockname()[0] + ":8765"
        print(f"On your phone (same Wi-Fi) open: http://{LAN}/?key={KEY}")
    server.serve_forever()
