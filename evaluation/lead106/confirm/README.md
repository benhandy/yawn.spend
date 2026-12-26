# Variable-publication confirmation

The independently generated panel and scoring protocol were locked before viewing corrected scheduler code. The pinned source archives supply the production scheduling, evaluation and notice-transition functions. The in-memory driver uses distinct UTC event queues for file reads and watch checks. It starts at noon UTC on 26 March 2029. It counts scheduled file reads after setup, separate watch ticks and accepted snapshots. Tied events put file publication first, then a source read and finally a watch check unless preempted by a successful import. Corrections require a simulated immediate owner approval, expressed as one accepted snapshot. Approval rereads, setup I/O and database work are outside scheduled read counts.

The corrected and pre-fix optional 06:00 UTC arms share the same synthetic streams with the base noon arm. The pre-fix run is a diagnostic comparison. The original fixed 06:00 and missed 06:01 experiments use the prior frozen 864-cycle base events and timing results as oracles. The primary results compare every emitted notice including its UTC date, status, exact message and correction flag. The earlier slot changes within-day timing. This is a local simulation of successful reads through day 38. It excludes dispatch order variations, downtime, real approval latencies and real delivery.

To reproduce from the source checkout root, use Python 3.13, copy the confirmation scripts and manifests into a fresh output directory, and place the prior blind directory next to that directory. Set OUT to the confirmation directory.

```sh
python3 "$OUT/generate.py"
(cd "$OUT" && shasum -a 256 -c lock.sha256 runner.sha256)
python3 -B "$OUT/run.py"
python3 -B "$OUT/score.py"
(cd "$OUT" && shasum -a 256 -c results.sha256)
```
