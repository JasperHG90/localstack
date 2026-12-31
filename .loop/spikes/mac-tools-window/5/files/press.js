function run(){const g=f=>{try{return f()}catch(e){return null}};const se=Application("System Events");const P=()=>se.processes.whose({name:"MacTools"})().find(p=>p.windows.length);
 const find=(e,d)=>{const k=g(()=>e.uiElements())||[];if(k.length>8)return e;for(const c of k){if(d<8){const f=find(c,d+1);if(f)return f}}return null};
 const sec=()=>find(P().windows[0],0).groups[0]; const texts=e=>{let o=g(()=>e.staticTexts.value())||[];(g(()=>e.groups())||[]).forEach(c=>o=o.concat(texts(c)));return o};
 const btns=e=>{let o=g(()=>e.buttons())||[];(g(()=>e.groups())||[]).forEach(c=>o=o.concat(btns(c)));return o};
 const row=()=>{const t=texts(sec());return t.slice(t.indexOf("Spotify")).join(" / ")}; const out=["before: "+row()]; const b=btns(sec()); out.push("buttons: "+b.length); if(b.length!==1)return out.join("\n");
 b[0].actions.byName("AXPress").perform(); for(let i=0;i<20;i++){delay(1);if(/allowed/.test(row()))break} out.push("after: "+row()+", buttons "+btns(sec()).length); return out.join("\n")}
