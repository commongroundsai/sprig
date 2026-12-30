"""How a float is shown: the Rust host's way against Python's own, on the bits of thousands of floats."""
import random, struct, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
r = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
values = [0.1, 1 / 3, 1e16, 1e15, 9999999999999998.0, 123456789012345680.0, 1e-5, 0.0001, 0.00012345, 5e-324, 1.7976931348623157e308, -0.0, 0.0, 100.0, 1.5e300, 2.5, 1e22, 9007199254740992.0, 0.30000000000000004, float("inf"), float("-inf"), float("nan")]
values += [struct.unpack("<d", struct.pack("<Q", r.getrandbits(64)))[0] for _ in range(20000)] + [r.random() * 10.0 ** r.randrange(-20, 25) for _ in range(20000)] + [float(r.randrange(10**17)) for _ in range(2000)]
values += [r.choice([1, -1]) * (r.randrange(2**50, 2**52) + r.choice([0.25, 0.75])) for _ in range(4000)]      # ties between two answers
values += [r.choice([1, -1]) * (r.randrange(2**51, 2**53) + 0.5) for _ in range(2000)] + [r.randrange(2**53, 2**62) * 2.0 ** r.randrange(0, 40) for _ in range(4000)]
bits = "\n".join(f"{struct.unpack('<Q', struct.pack('<d', v))[0]:016x}" for v in values) + "\n"
got = subprocess.run([str(ROOT / "target" / "release" / "shown")], input=bits, capture_output=True, text=True, check=True).stdout.split("\n")[:-1]
bad = [(repr(v), g) for v, g in zip(values, got) if repr(v) != g]
for want, g in bad[:5]: print("DIFFERENT: Python", want, "Rust", g)
print(len(values), "floats,", len(bad), "shown differently"); raise SystemExit(1 if bad or len(got) != len(values) else 0)
