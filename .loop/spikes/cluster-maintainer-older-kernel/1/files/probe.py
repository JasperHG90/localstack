import ctypes, os, socket, struct
l = ctypes.CDLL(None, use_errno=True)
def connect(fd, raw, n):
    b = ctypes.create_string_buffer(raw, 128)
    r = l.connect(fd, b, n); return "OK" if r == 0 else os.strerror(ctypes.get_errno())
sink = socket.create_server(("127.0.0.1", 0)); port = sink.getsockname()[1]
v4 = struct.pack("=H", 2) + struct.pack("!H4s", port, bytes([127, 0, 0, 1]))
v6 = struct.pack("=H", 10) + struct.pack("!HI16sI", port, 0, bytes(10) + b"\xff\xff" + bytes([127, 0, 0, 1]), 0)
for proto, name in ((0, "tcp"), (262, "mptcp")):
    for fam, raw, sizes in ((socket.AF_INET, v4, (2, 8, 15, 16, 24)), (socket.AF_INET6, v6, (2, 8, 15, 16, 23, 24, 28)), (socket.AF_INET6, v4, (15, 16))):
        for n in sizes:
            s = socket.socket(fam, socket.SOCK_STREAM, proto)
            s.bind(("127.0.0.1", 0) if fam == socket.AF_INET else ("::", 0)); s.listen(1)
            off = connect(s.fileno(), struct.pack("=H", 0), 2 if n < 16 else 16)
            print(name, "v4" if fam == 2 else "v6", "addr", "v4" if raw is v4 else "v6", "len", n, "| disconnect", off, "| connect", connect(s.fileno(), raw, n)); s.close()
