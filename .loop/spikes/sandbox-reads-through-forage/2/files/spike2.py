import sys
sys.path.insert(0,sys.argv[1])
from app import reqlog
reqlog.record("extract",url="https://example.com/x",status="ok")
n=len(reqlog.tail()); print("enabled",reqlog.ENABLED,"events shown",n); sys.exit(n!=int(sys.argv[2]))
