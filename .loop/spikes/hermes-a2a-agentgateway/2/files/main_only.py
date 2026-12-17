exec(open("/spike/client.py").read())
for i in range(3): r = ask("alice", "WORD-MAIN", url=DIRECT)[2]
print("main:", r); mem("main only, after 3 turns")
