import json, time, jwt
from cryptography.hazmat.primitives.asymmetric import rsa
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key())); jwk.update(kid="k1", alg="RS256", use="sig")
json.dump({"keys": [jwk]}, open("/spike/jwks.json", "w"))
def tok(who, aud="agentgateway", ttl=3600):
    now = int(time.time())
    return jwt.encode({"iss": "https://vault.example/lab", "aud": aud, "sub": who, "gateway_caller": who, "iat": now - 7200, "exp": now + ttl}, key, "RS256", {"kid": "k1"})
json.dump({"alice": tok("alice"), "bob": tok("bob"), "carol": tok("carol"), "wrong-aud": tok("alice", "openviking"), "expired": tok("alice", ttl=-3600)}, open("/spike/tokens.json", "w"))
