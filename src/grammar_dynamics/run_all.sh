#!/bin/bash
# D003 一括実行。テスト(51件)は常に実行。
#   RUN_EXPERIMENTS=1  実験 7 ユニットを実行(約 12 分)。結果は results/units/ を上書きする(先に cp -r results/units results/units_reference)
#   RGD_QUICK=1        縮約版(シード・予算を減らす。数値は配布版と一致しない)
#   RESUME=1           既に results/units/<unit>.json があるユニットは飛ばす(中断後の再開)
set -e
cd "$(dirname "$0")"
for t in tests/test_theorems.py tests/test_boundaries.py tests/test_d002.py tests/test_d003.py; do
  python3 -I -B "$t"
done
python3 -I -B tests/mutation_check_d003.py > /dev/null && echo "mutation check: detected (OK)"
if [ "$RUN_EXPERIMENTS" = "1" ]; then
  python3 -I -B -c "import sys; sys.path.insert(0,'src'); from rgd.experiments_d002 import main; main()" | tee results/run_all_experiments.log
fi
