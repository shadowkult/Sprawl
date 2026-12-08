#!/bin/bash
# FINAL MERGE GATES: everything, one battery
set -u
cd /mnt/c/sprawlstaging
echo "=== ast_check v9 ==="
python3 /mnt/c/sprawlstaging/ast_check.py /mnt/c/sprawlstaging/sprawl_v9_test.py || exit 1
echo "=== ast_check rig_map ==="
python3 /mnt/c/sprawlstaging/ast_check.py /mnt/c/sprawlstaging/rig_map.py || exit 1
echo "=== deploy v9 + rig_map to rig ==="
wsl_out=$(cat /mnt/c/sprawlstaging/deploy_v9.sh)
bash /mnt/c/sprawlstaging/deploy_v9.sh || exit 1
cp /mnt/c/sprawlstaging/rig_map.py /home/shadowkult/sovereign_rig/bin/rig_map.py || exit 1
cmp -s /mnt/c/sprawlstaging/rig_map.py /home/shadowkult/sovereign_rig/bin/rig_map.py && echo "rig_map bin==staging IDENTICAL" || exit 1
echo "=== port 1+2: stream ==="
python3 /mnt/c/sprawlstaging/test_stream_port.py || exit 1
echo "=== port 2: phage ==="
python3 /mnt/c/sprawlstaging/test_phage_port.py || exit 1
echo "=== port 3 ==="
python3 /mnt/c/sprawlstaging/test_port3.py || exit 1
echo "=== port 4 ==="
python3 /mnt/c/sprawlstaging/test_port4.py || exit 1
echo "=== port 5 ==="
python3 /mnt/c/sprawlstaging/test_port5.py || exit 1
echo "=== port 6 ==="
python3 /mnt/c/sprawlstaging/test_port6.py || exit 1
echo "=== rig map ==="
python3 /mnt/c/sprawlstaging/test_rig_map.py || exit 1
echo "=== final smoke ==="
python3 /mnt/c/sprawlstaging/test_final_smoke.py || exit 1
echo "=== MERGE COMPLETE: ALL FINAL GATES PASS ==="
