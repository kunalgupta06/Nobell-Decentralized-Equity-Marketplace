import ssl, socket

# Test 1: raw bytes to port 27017 (no TLS) — see if server responds
print("=== Test 1: Raw TCP to port 27017 ===")
host = "ac-j40929a-shard-00-00.l22mwhx.mongodb.net"
try:
    with socket.create_connection((host, 27017), timeout=5) as s:
        # Send a MongoDB OP_MSG ping — plain wire protocol (no TLS)
        s.sendall(b"\x3a\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\xdd\x07\x00\x00\x00\x00\x00\x00\x00\x22\x00\x00\x00\x10ping\x00\x01\x00\x00\x00\x00")
        resp = s.recv(256)
        print("Server sent back bytes (plain TCP):", resp[:20].hex())
except Exception as e:
    print("Plain TCP send failed:", e)

# Test 2: TLS with only classical groups, explicit no-PQ config
print("\n=== Test 2: TLS with disabled PQ via code ===")
try:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    # Force only classical key exchange groups
    ctx.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20:DHE+AESGCM")
    # Disable TLS 1.3 (no PQ concern at all)
    ctx.options |= ssl.OP_NO_TLSv1_3
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    with socket.create_connection((host, 27017), timeout=5) as s:
        print("TCP OK")
        with ctx.wrap_socket(s, server_hostname=host) as ss:
            print("TLS 1.2 (no PQ, strict ciphers) OK:", ss.cipher())
except Exception as e:
    print("Test 2 failed:", type(e).__name__, e)

# Test 3: Check if Windows Defender / Firewall is the culprit
print("\n=== Test 3: Check firewall rules ===")
import subprocess
result = subprocess.run(
    ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
    capture_output=True, text=True, timeout=5
)
# Look for any rule mentioning port 27017
lines = [l for l in result.stdout.splitlines() if "27017" in l]
if lines:
    print("Firewall rules for 27017:", lines)
else:
    print("No specific firewall rules for port 27017 found")
