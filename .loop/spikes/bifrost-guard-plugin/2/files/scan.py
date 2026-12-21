"""Count pattern hits. Prints counts and shapes only, never matched text."""
import json,re,subprocess,sys
from pathlib import Path
P={
"private_key":r"-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----[\s\S]{64,}?-----END[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----",
"vault":r"\bhv[sbr]\.[A-Za-z0-9_-]{24,}",
"github":r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{82})",
"aws":r"\b(?:AKIA|ASIA|ABIA|ACCA)[A-Z2-7]{16}\b",
"google":r"\bAIza[A-Za-z0-9_-]{35}",
"anthropic_openai":r"\bsk-(?:ant|proj|svcacct|admin|or)-[A-Za-z0-9_-]{20,}",
"slack":r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}",
"tailscale":r"\btskey-[a-z]+-[A-Za-z0-9-]{10,}",
"telegram":r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{33}\b",
"jwt":r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
"iban_any":r"\b[A-Z]{2}[0-9]{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b",
"iban_nl":r"\bNL[0-9]{2} ?[A-Z]{4} ?[0-9]{4} ?[0-9]{4} ?[0-9]{2}\b",
"bsn_labeled":r"(?i)\b(?:bsn|burgerservicenummer)\b[^0-9\n]{0,20}[0-9]{9}\b",
"nine_digits":r"\b[0-9]{9}\b",
"email":r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+",
}
CC=[r"\b4\d{3}[- ]?(\d{3,4})[- ]?(\d{3,4})[- ]?(\d{3,5})\b",r"\b5[0-5]\d{2}[- ]?(\d{3,4})[- ]?(\d{3,4})[- ]?(\d{3,5})\b",r"\b6\d{3}[- ]?(\d{3,4})[- ]?(\d{3,4})[- ]?(\d{3,5})\b",r"\b3\d{3}[- ]?(\d{3,4})[- ]?(\d{3,4})[- ]?(\d{3,5})\b",r"\b1\d{3}[- ]?(\d{3,4})[- ]?(\d{3,4})[- ]?(\d{4,5})\b"]
def luhn(s):
    d=[int(c) for c in s if c.isdigit()][::-1]
    return sum(x if i%2==0 else (x*2-9 if x*2>9 else x*2) for i,x in enumerate(d))%10==0
def card(t): return [m[0] for r in CC for m in re.finditer(r,t,re.A) if luhn(m[0])]
def mod97(s):
    s=s.replace(" ","");s=s[4:]+s[:4]
    return int("".join(str(int(c,36)) for c in s))%97==1
def report(name,texts):
    print(f"\n{name}: {len(texts)} texts, {sum(map(len,texts))} chars")
    for k,r in P.items():
        rx=re.compile(r,re.A); h=[m[0] for t in texts for m in rx.finditer(t)]
        n=sum(bool(rx.search(t)) for t in texts)
        extra=f", {sum(map(mod97,h))} pass mod-97" if k.startswith("iban") else ""
        print(f"  {k:17} {len(h):6} hits in {n} texts{extra}")
    h=[c for t in texts for c in card(t)]
    print(f"  {'card+luhn':17} {len(h):6} hits in {sum(bool(card(t)) for t in texts)} texts, {sum(c[0]=='1' for c in h)} start with 1")
rows=[json.loads(l) for l in open("tmp/content-moderation/spans.jsonl")]
report("real user messages",[r["input"] for r in rows if r["input"]])
report("real replies",[r["output"] for r in rows if r["output"]])
files=subprocess.run(["git","ls-files"],capture_output=True,text=True).stdout.split("\n")
T={}
for f in files:
    try: T[f]=Path(f).read_text()
    except Exception: pass
report("tracked files, standing in for tool output",list(T.values()))
for k in ("private_key","vault","github","aws","google","jwt","telegram","slack","tailscale","anthropic_openai","iban_nl"):
    fs=[f for f,t in T.items() if re.search(P[k],t,re.A)]
    if fs: print(k,fs[:8])
import random; random.seed(1)
us=[str(1797421210000000+random.randrange(86400*30*10**6)) for _ in range(100000)]
print("\nmicrosecond timestamps read as a card:",sum(bool(card(u)) for u in us)/len(us))
ms=[str(1797421210000+random.randrange(86400*30*1000)) for _ in range(100000)]
print("millisecond timestamps read as a card:",sum(bool(card(u)) for u in ms)/len(ms))
