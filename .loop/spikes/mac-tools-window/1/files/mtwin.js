ObjC.import("CoreGraphics"); ObjC.import("ApplicationServices"); ObjC.import("AppKit");
function run(){const o=[]; const l=ObjC.deepUnwrap(ObjC.castRefToObject($.CGWindowListCopyWindowInfo($.kCGWindowListOptionOnScreenOnly,0)))||[];
 l.filter(w=>w.kCGWindowOwnerName==="MacTools").forEach(w=>o.push("window "+JSON.stringify(w.kCGWindowBounds)+" layer "+w.kCGWindowLayer));
 o.push("front app: "+ObjC.unwrap($.NSWorkspace.sharedWorkspace.frontmostApplication.localizedName)); o.push("accessibility: "+$.AXIsProcessTrusted());
 if($.AXIsProcessTrusted()){const p=Application("System Events").processes.byName("MacTools");const g=f=>{try{return f()}catch(e){return null}};
  const walk=(e,d)=>{if(d>14||o.length>110)return;const r=g(()=>e.role());const s=[g(()=>e.name()),g(()=>e.value()),g(()=>e.description())].filter(Boolean).join(" | ");if(["AXStaticText","AXButton","AXHeading","AXImage"].includes(r))o.push(r+": "+s.slice(0,110));(g(()=>e.uiElements())||[]).forEach(c=>walk(c,d+1));};
  p.windows().forEach(w=>walk(w,0));}
 return o.join("\n");}
