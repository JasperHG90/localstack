"""A dev Vault shaped like the lab's: userpass, two people, groups and an OIDC provider."""
import json,urllib.request as u,time
V="http://vault:8200/v1/"
def v(m,p,b=None,t="root"):
    r=u.Request(V+p,json.dumps(b).encode() if b is not None else None,{"X-Vault-Token":t},method=m)
    d=u.urlopen(r).read(); return json.loads(d) if d else {}
for _ in range(30):
    try: v("GET","sys/health"); break
    except Exception: time.sleep(1)
v("POST","sys/auth/userpass",{"type":"userpass"}); acc=v("GET","sys/auth")["userpass/"]["accessor"]
v("PUT","sys/policies/acl/oidc",{"policy":'path "identity/oidc/provider/lab/authorize" { capabilities=["read","update"] }'})
ids={}
for n in ("alice","bob"):
    v("POST","auth/userpass/users/"+n,{"password":"pw","token_policies":"oidc"})
    e=v("POST","identity/entity",{"name":n,"metadata":{"email":n+"@lab.test"}})["data"]["id"]; ids[n]=e
    v("POST","identity/entity-alias",{"name":n,"canonical_id":e,"mount_accessor":acc})
v("POST","identity/group",{"name":"operators","member_entity_ids":[ids["alice"]]})
v("POST","identity/group",{"name":"developers","member_entity_ids":[ids["alice"],ids["bob"]]})
v("POST","identity/oidc/key/lab",{"algorithm":"RS256","allowed_client_ids":"*"})
v("POST","identity/oidc/scope/groups",{"template":'{"groups":{{identity.entity.groups.names}}}'})
v("POST","identity/oidc/scope/email",{"template":'{"email":{{identity.entity.metadata.email}}}'})
v("POST","identity/oidc/client/agw",{"key":"lab","redirect_uris":["http://agentgateway-oidc:4000/oauth/callback"],"assignments":["allow_all"],"client_type":"confidential","id_token_ttl":"1h","access_token_ttl":"1h"})
c=v("GET","identity/oidc/client/agw")["data"]
v("POST","identity/oidc/provider/lab",{"issuer":"http://vault:8200","allowed_client_ids":[c["client_id"]],"scopes_supported":["groups","email"]})
print("CID="+c["client_id"]); print("CSEC="+c["client_secret"])
