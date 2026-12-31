function run(){const g=f=>{try{return f()}catch(e){return null}};
 const p=Application("System Events").processes.byName("MacTools");
 const find=(e,d)=>{const k=g(()=>e.uiElements())||[];if(k.length>8)return e;for(const c of k){if(d<8){const f=find(c,d+1);if(f)return f}}return null};
 const box=find(p.windows[0],0); if(!box)return "no list";
 const deep=(e,d)=>{const t=g(()=>e.staticTexts.value())||[];const b=(g(()=>e.buttons.role())||[]).length;let o=t.concat(Array(b).fill("[button]"));if(d<4)(g(()=>e.groups())||[]).forEach(c=>{o=o.concat(deep(c,d+1))});return o};
 box.groups().forEach((s,i)=>console.log("section "+i+": "+JSON.stringify(deep(s,0))));}
