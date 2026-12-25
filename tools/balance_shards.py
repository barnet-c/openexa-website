"""Spread the verify_v9 checks over the browser machines of .github/workflows/checks.yml by the time each one takes there.

    python tools/balance_shards.py [--machines 17] LOG [LOG ...]

LOG is a saved run: `gh run view <run id> --log > run.txt`. A check counts with its longest passing time in the logs, and
the longest check left goes to the machine with the least to do. Prints the matrix to paste under `include:`; then
`python tools/verify_v9.py --shards .github/workflows/checks.yml` proves that every check is in it exactly once."""
import re, sys

def main(argv):
    machines = 17
    if "--machines" in argv: i = argv.index("--machines"); machines = int(argv[i + 1]); del argv[i:i + 2]
    if not argv: print(__doc__); return 2
    took = {}
    for path in argv:
        for line in open(path, encoding="utf-8", errors="replace"):
            m = re.search(r"\bPASS (\w+) \((\d+)s\)", line)
            if m and line.startswith("verify_v9"): took[m[1]] = max(took.get(m[1], 0), int(m[2]))
    shards = [[0, []] for _ in range(machines)]
    for name, s in sorted(took.items(), key=lambda t: (-t[1], t[0])):
        least = min(shards, key=lambda x: x[0]); least[0] += s; least[1].append(name)
    for s, names in sorted(shards, key=lambda x: -x[0]):
        print(f"          - shard: {names[0].replace('_', '-')}\n            only: {','.join(names)}")
    print(f"{len(took)} checks, {sum(took.values())} s, longest machine {max(s for s, _ in shards)} s", file=sys.stderr)

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
