#!/usr/bin/env python3
"""
Size and CPU-per-byte of the smallest standard transaction whose only expensive script step is one
signature check that fails, for (a) a P2MR 0xc4 P-521 leaf at the SHRINCSNET node pin, and
(b) a Taproot key-path spend, the cheapest equivalent in upstream relay.

CPU figures are the node document's (doc/p2mr-pqc.md L309-313): P-521 about 0.9 ms per verification,
"some 30 times" a BIP 340 check, so BIP 340 = 0.9/30 ms on the same machine. Not measured here.
Own arithmetic; nothing upstream is run.
"""

def varint(n):
    return 1 if n < 0xfd else 3

def witness_bytes(items):
    return varint(len(items)) + sum(varint(len_) + len_ for len_ in items)

MIN_NONWITNESS = 65                    # policy.h L40 MIN_STANDARD_TX_NONWITNESS_SIZE
HEADER = 24                            # P2P message header

def nonwitness(spk_len):
    # version 4, vin count 1, input (36 prevout + 1 empty scriptSig + 4 sequence), vout count 1,
    # output (8 value + len + spk), locktime 4
    return 4 + 1 + 41 + 1 + 8 + varint(spk_len) + spk_len + 4

# The one output: a 0-value OP_RETURN whose data is padded so the non-witness size reaches 65.
spk = 1
while nonwitness(spk) < MIN_NONWITNESS:
    spk += 1
NW = nonwitness(spk)

cases = {
    # P2MR ECC leaf: stack [sig 132], script "<66-byte P-521 key> OP_CHECKSIG" (1+66+1), control block
    # 1 + 32*1 (one sibling; depth-zero trees are non-standard and run no signature check)
    "P2MR 0xc4, invalid P-521 signature": (witness_bytes([132, 68, 33]), 0.9),
    # Taproot key path: stack [64-byte signature]
    "Taproot key path, invalid BIP 340 signature": (witness_bytes([64]), 0.9 / 30),
}

print(f"non-witness bytes {NW} (OP_RETURN scriptPubKey {spk} bytes)")
rows = []
for name, (wit, ms) in cases.items():
    weight = 4 * NW + 2 + wit           # +2 segwit marker and flag
    vbytes = -(-weight // 4)
    raw = NW + 2 + wit
    us_per_vb = ms * 1000 / vbytes
    saturate_kBps = (1000 / ms) * (raw + HEADER) / 1000   # wire rate that fills one core
    rows.append((name, weight, vbytes, raw, ms, us_per_vb, saturate_kBps))
    print(f"{name}: weight {weight}, {vbytes} vB, {raw} B raw (+{HEADER} B header); "
          f"{ms:.3f} ms -> {us_per_vb:.2f} us/vB; one core busy at {saturate_kBps:.0f} kB/s "
          f"({saturate_kBps * 8 / 1000:.1f} Mbit/s)")
r = rows[0][5] / rows[1][5]
print(f"CPU per vbyte, P2MR 0xc4 over Taproot: {r:.1f}x; wire rate to fill a core: "
      f"{rows[1][6] / rows[0][6]:.1f}x lower")
