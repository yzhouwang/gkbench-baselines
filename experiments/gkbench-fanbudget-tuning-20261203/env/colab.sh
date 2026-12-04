#!/usr/bin/env bash
# Colab CPU runtimes as block workers (PLAN.md amendment A14; the user, 2026-12-03 23:45,
# allowed Colab CPU runtimes to speed the run up). Each runtime is a high-RAM CPU VM (8 vCPU) holding the workstation's runtime under
# /root/ghl, the workstation's layout, so env/ws.sh and env/run_ws.sh run there unchanged. A runtime plays fixed blocks
# (settings × an rr range); the block's jobs are reserved for it through "started" claims dated hours ahead
# (fbtune/colab_claims.py), which env/peer_sync4.sh adds to every machine's peer file.
#   env/colab.sh pack                        out/colab/: runtime.tgz in 40 MB parts (Colab's upload refuses one large
#                                            file) from out/lapstage, its sha256, and repo.tgz (git archive of HEAD)
#   env/colab.sh up NAME                     create the runtime, upload, unpack, runtime check, and a 10-deal parity
#                                            sample (control, rr < 2, no cache) checked against fan21 on the Mac
#   env/colab.sh new NAME                    create the runtime only (several in a row, then NEW=0 env/colab.sh up NAME)
#   env/colab.sh code NAME                   upload repo.tgz again and unpack it over the repo (out/ kept)
#   env/colab.sh block NAME STAGE SETTINGS RRMIN RRMAX [HOURS]
#                                            reserve the block for HOURS (default 4) and start it: 8 workers on cpus
#                                            0-7, its own cache out/cache/NAME-v2.sqlite, setting-major; output
#                                            out/STAGE/STAGE-NAME-bK.jsonl.gz there, the Mac's copy in out/STAGE/colab/
#   env/colab.sh pack-repo                   only repo.tgz (after committing a stage's job list)
#   env/colab.sh slice NAME STAGE A:B [HOURS]
#                                            play jobs[A:B] of stages/STAGE.jobs.json, reserved for HOURS (default 3)
#   env/colab.sh status NAME                 each block's process, last log line and rows; memory and load
#   env/colab.sh fetch NAME                  copy every block's rows, log and failures to the Mac; refresh the claims
#   env/colab.sh release NAME-bK STAGE       the block's unplayed jobs are free again (only its D claims stay)
#   env/colab.sh kill NAME                   end every running block of NAME (its process group: TERM, then KILL
#                                            after 5 s); rows written so far stay (the confirmation's hard stop)
#   env/colab.sh stop NAME
# UNITS (default units/e2.json) names the units file of a block. Every call is a Colab client, which keeps the runtime
# from being reclaimed (two to three hours after the last client).
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd -P); repo=$(cd "$here/.." && pwd -P)
cd "$repo"
py=<workspace>/<UINet venv python>
pk="$repo/out/colab"
R=/root/ghl/fanbudget-tuning-20261203
q() { grep -v -i -E "bearer|ya29|token|new version|colab update|silence|^\s*$" | sed 's/?.*//' || true; }
cx() {   # cx NAME TIMEOUT FILE: run a local Python file on the runtime
  timeout $(( $2 + 60 )) colab exec -s "$1" --timeout "$2" -f "$3" < /dev/null 2>&1 | q
}
cmd=${1:?pack|up|code|block|status|fetch|release|kill|stop}
case "$cmd" in
  pack)
    mkdir -p "$pk"; rm -f "$pk"/runtime.tgz.part-*
    (cd out/lapstage && COPYFILE_DISABLE=1 tar czf - fairjudge-20261202 gkbench-full-20261201 uinet22-models) \
      | tee >(shasum -a 256 | cut -c1-64 > "$pk/runtime.sha256") | split -b 40m - "$pk/runtime.tgz.part-"
    sleep 1
    git archive --format=tar.gz --prefix=fanbudget-tuning-20261203/ -o "$pk/repo.tgz" HEAD
    echo "packed: $(ls "$pk"/runtime.tgz.part-* | wc -l | tr -d ' ') parts, sha $(cut -c1-16 "$pk/runtime.sha256"), repo $(git rev-parse --short HEAD)"
    ;;
  up)
    s=${2:?NAME}
    if [ "${NEW:-1}" = 1 ]; then      # NEW=0: the runtime was created already (env/colab.sh new)
      r=$(timeout 300 colab new -s "$s" --high-mem < /dev/null 2>&1 | q | tail -1); echo "[$(date +%T)] $s: $r"
      case "$r" in *READY*) ;; *) echo "$s: not created"; exit 4 ;; esac
    fi
    t=$(mktemp); printf 'import os\nos.makedirs("/content/parts", exist_ok=True)\nprint("ok")\n' > "$t"; cx "$s" 60 "$t" > /dev/null
    for f in "$pk"/runtime.tgz.part-*; do
      r=$(timeout 300 colab upload -s "$s" "$f" "/content/parts/$(basename "$f")" < /dev/null 2>&1 | q | grep -c Uploaded)
      [ "$r" = 1 ] || { echo "upload failed: $(basename "$f")"; exit 1; }
    done
    timeout 300 colab upload -s "$s" "$pk/repo.tgz" /content/repo.tgz < /dev/null 2>&1 | q | grep -q Uploaded || { echo "repo upload failed"; exit 1; }
    cat > "$t" << EOF
import hashlib, subprocess
sh = lambda c: subprocess.run(c, shell=True, check=True, capture_output=True, text=True).stdout
sh("cat /content/parts/runtime.tgz.part-* > /content/runtime.tgz")
h = hashlib.sha256(open("/content/runtime.tgz", "rb").read()).hexdigest()
print("runtime sha256", "ok" if h == "$(cat "$pk/runtime.sha256")" else "MISMATCH " + h)
sh("mkdir -p /root/ghl && cd /root/ghl && tar xzf /content/runtime.tgz && tar xzf /content/repo.tgz && rm -rf /content/parts")
r = subprocess.run("cd $R && bash env/ws.sh runtime.py check", shell=True, capture_output=True, text=True)
print((r.stdout.splitlines() or ["?"])[0], r.stderr[-300:])
r = subprocess.run("cd $R && mkdir -p out/step0 && snap=\$(./env/snap.sh) && taskset -c 0-7 ./env/ws.sh \$snap/fbtune/play.py "
                   "units/e2.json out/step0/parity-$s.jsonl.gz --settings control --rr-max 2 --workers 8 --recycle 10 "
                   "> out/step0/parity-$s.log 2>&1; tail -1 out/step0/parity-$s.log", shell=True, capture_output=True, text=True)
print(r.stdout.strip())
EOF
    cx "$s" 900 "$t"; rm -f "$t"
    mkdir -p out/step0/colab
    timeout 300 colab download -s "$s" "$R/out/step0/parity-$s.jsonl.gz" "out/step0/colab/parity-$s.jsonl.gz" < /dev/null 2>&1 | q | tail -1
    bash env/mac.sh parity.py e2 "$repo/out/step0/colab/parity-$s.jsonl.gz"
    ;;
  new)
    s=${2:?NAME}
    r=$(timeout 300 colab new -s "$s" --high-mem < /dev/null 2>&1 | q | tail -1); echo "[$(date +%T)] $s: $r"
    case "$r" in *READY*) ;; *) exit 4 ;; esac
    ;;
  code)
    s=${2:?NAME}
    timeout 300 colab upload -s "$s" "$pk/repo.tgz" /content/repo.tgz < /dev/null 2>&1 | q | tail -1
    t=$(mktemp); printf 'import subprocess\nsubprocess.run("cd /root/ghl && tar xzf /content/repo.tgz", shell=True, check=True)\nprint("unpacked")\n' > "$t"
    cx "$s" 120 "$t"; rm -f "$t"
    ;;
  block)
    s=${2:?NAME} stage=${3:?STAGE} settings=${4:?SETTINGS} rrmin=${5:?RRMIN} rrmax=${6:?RRMAX} hours=${7:-4}
    units=${UNITS:-units/e2.json}
    cd_=out/$stage/colab; mkdir -p "$cd_"
    k=1; while ls out/*/colab/"$s-b$k.block.json" > /dev/null 2>&1; do k=$((k+1)); done   # unique across stages
    b="$s-b$k"; out="out/$stage/$stage-$b.jsonl.gz"
    epoch=$(( $(date +%s) + hours * 3600 ))
    "$py" -c "import json,sys; json.dump(dict(name='$b', stage='$stage', units='$units', settings='$settings'.split(','), rr_min=$rrmin, rr_max=$rrmax, rows='$cd_/$(basename "$out")', remote='$out', reserve_epoch=$epoch), open('$cd_/$b.block.json','w'), indent=1)"
    "$py" fbtune/colab_claims.py "$cd_/$b.block.json" > "$cd_/$b.claims"
    # the runtime's peer file: the done claims of every other machine and block (no "started" ones: it would wait
    # for them to expire); a unit another machine is playing right now may be played twice (rows agree)
    t=$(mktemp)
    cat out/$stage/*.sync/*.claims "$cd_"/*.claims 2>/dev/null | grep '^D' | sort -u > "$t.peer"
    timeout 300 colab upload -s "$s" "$t.peer" "/content/$b.peer" < /dev/null 2>&1 | q | grep -q Uploaded || { echo "peer upload failed"; exit 1; }
    cat > "$t" << EOF
import os, subprocess
os.makedirs("$R/out/$stage", exist_ok=True)
os.replace("/content/$b.peer", "$R/$out.peer")
cmd = "cd $R && CACHE=out/cache/$s-v2.sqlite ./env/run_ws.sh 8 0-7 $out $units $rrmin $rrmax $settings --order setting"
p = subprocess.Popen(cmd, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open("/content/$b.pid", "w").write(str(p.pid))
print("started $b pid", p.pid)
EOF
    cx "$s" 60 "$t"; rm -f "$t" "$t.peer"
    echo "$b: $settings rr [$rrmin, $rrmax), $(grep -c '^S' "$cd_/$b.claims") jobs reserved until $(date -r $((epoch + 2700)) +%H:%M)"
    ;;
  pack-repo)
    git archive --format=tar.gz --prefix=fanbudget-tuning-20261203/ -o "$pk/repo.tgz" HEAD
    echo "packed repo $(git rev-parse --short HEAD)"
    ;;
  slice)
    # env/colab.sh slice NAME STAGE A:B [HOURS]: play jobs[A:B] of stages/STAGE.jobs.json (amendment A15); the runtime
    # must hold the committed list (env/colab.sh pack-repo, then code NAME)
    s=${2:?NAME} stage=${3:?STAGE} sl=${4:?A:B} hours=${5:-3}
    [ -f "stages/$stage.jobs.json" ] || { echo "no stages/$stage.jobs.json"; exit 2; }
    cd_=out/$stage/colab; mkdir -p "$cd_"
    k=1; while ls out/*/colab/"$s-b$k.block.json" > /dev/null 2>&1; do k=$((k+1)); done   # unique across stages
    b="$s-b$k"; out="out/$stage/$stage-$b.jsonl.gz"
    epoch=$(( $(date +%s) + hours * 3600 ))
    "$py" -c "import json; json.dump(dict(name='$b', stage='$stage', jobs_file='stages/$stage.jobs.json', slice='$sl', rows='$cd_/$(basename "$out")', remote='$out', reserve_epoch=$epoch), open('$cd_/$b.block.json','w'), indent=1)"
    "$py" fbtune/colab_claims.py "$cd_/$b.block.json" > "$cd_/$b.claims"
    t=$(mktemp)
    cat out/$stage/*.sync/*.claims "$cd_"/*.claims 2>/dev/null | grep '^D' | sort -u > "$t.peer"
    timeout 300 colab upload -s "$s" "$t.peer" "/content/$b.peer" < /dev/null 2>&1 | q | grep -q Uploaded || { echo "peer upload failed"; exit 1; }
    cat > "$t" << PYEOF
import os, subprocess
os.makedirs("$R/out/$stage", exist_ok=True)
os.replace("/content/$b.peer", "$R/$out.peer")
cmd = ("cd $R && snap=\$(./env/snap.sh) && mkdir -p out/cache && taskset -c 0-7 ./env/ws.sh \$snap/fbtune/play.py "
       "stages/$stage.jobs.json $out --jobs --slice $sl --workers 8 --recycle 10 --cache out/cache/$s-v2.sqlite "
       "--cache-verify 0.02 --peer-file $out.peer > ${out%.jsonl.gz}.log 2>&1")
p = subprocess.Popen(cmd, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open("/content/$b.pid", "w").write(str(p.pid))
print("started $b pid", p.pid)
PYEOF
    cx "$s" 60 "$t"; rm -f "$t" "$t.peer"
    echo "$b: stages/$stage.jobs.json [$sl], $(grep -c '^S' "$cd_/$b.claims") jobs reserved until $(date -r $((epoch + 2700)) +%H:%M)"
    ;;
  status)
    s=${2:?NAME}
    t=$(mktemp)
    cat > "$t" << EOF
import glob, os, subprocess
for f in sorted(glob.glob("/content/$s-b*.pid")):
    b = os.path.basename(f)[:-4]; pid = open(f).read().strip()
    try:                             # a zombie is ended: the runtime's exec server does not reap its children
        alive = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        alive = False
    logs = glob.glob(f"$R/out/*/*-{b}.log")
    last = open(logs[0]).read().strip().splitlines()[-1][:110] if logs and os.path.getsize(logs[0]) else "-"
    print(b, "running" if alive else "ended", "|", last)
print(subprocess.run("free -g | awk 'NR==2{print \"avail\", \$7, \"GB\"}'; uptime | sed 's/.*average: /load /'", shell=True, capture_output=True, text=True).stdout.strip().replace("\n", " | "))
EOF
    cx "$s" 60 "$t"; rm -f "$t"
    ;;
  fetch)
    s=${2:?NAME}
    for bj in out/*/colab/"$s"-b*.block.json; do
      [ -f "$bj" ] || continue
      rows=$("$py" -c "import json; print(json.load(open('$bj'))['rows'])"); remote=$("$py" -c "import json; print(json.load(open('$bj'))['remote'])")
      timeout 300 colab download -s "$s" "$R/$remote" "$rows.tmp" < /dev/null 2>&1 | q | grep -q -i downloaded && mv "$rows.tmp" "$rows"
      timeout 120 colab download -s "$s" "$R/${remote%.jsonl.gz}.log" "${rows%.jsonl.gz}.log" < /dev/null > /dev/null 2>&1
      timeout 120 colab download -s "$s" "$R/$remote.failed" "$rows.failed" < /dev/null > /dev/null 2>&1
      cl="${bj%.block.json}.claims"
      if [ -f "$cl.released" ]; then "$py" fbtune/colab_claims.py "$bj" --release > "$cl.tmp"; else "$py" fbtune/colab_claims.py "$bj" > "$cl.tmp"; fi
      mv "$cl.tmp" "$cl"
      echo "$(basename "${bj%.block.json}"): $(grep -c '^D' "$cl") done, $(grep -c '^S' "$cl") reserved | $(tail -1 "${rows%.jsonl.gz}.log" 2>/dev/null | cut -c1-90)"
    done
    ;;
  release)
    b=${2:?NAME-bK} stage=${3:?STAGE}
    bj="out/$stage/colab/$b.block.json"; cl="out/$stage/colab/$b.claims"
    touch "$cl.released"; "$py" fbtune/colab_claims.py "$bj" --release > "$cl.tmp" && mv "$cl.tmp" "$cl"
    echo "$b released: $(grep -c '^D' "$cl") done claims kept"
    ;;
  kill)
    s=${2:?NAME}
    t=$(mktemp)
    cat > "$t" << EOF
import glob, hashlib, os, signal, subprocess, time
for f in sorted(glob.glob("/content/$s-b*.pid")):
    b = os.path.basename(f)[:-4]; pid = int(open(f).read().strip())
    try:                             # a zombie (Z) leader has ended; its workers are caught by the sweep below
        if open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] == "Z":
            continue
    except OSError:
        continue
    os.killpg(pid, signal.SIGTERM)   # the block's shell leads its own session (start_new_session), so pgid == pid
    time.sleep(5)
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    time.sleep(1)
    rest = subprocess.run(f"ps -eo pgid= | awk '\$1 == {pid}' | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
    print(b, "killed", time.strftime("%H:%M:%S"), "processes left in its group:", rest)
# results review P1: any play.py left on the runtime (a worker outside its leader's group) is ended too
subprocess.run("pkill -TERM -f '[f]btune/play.py stages/'; sleep 3; pkill -KILL -f '[f]btune/play.py stages/'", shell=True)   # [f]: not the shell itself
time.sleep(1)
left = subprocess.run("pgrep -fc '[f]btune/play.py stages/'", shell=True, capture_output=True, text=True).stdout.strip()
print("$s", time.strftime("%H:%M:%S"), "play.py processes left:", left or "0")
for f in sorted(glob.glob("$R/out/*/*-$s-b*.jsonl.gz")):
    log = f[:-9] + ".log"
    last = open(log).read().strip().splitlines()[-1][:60] if os.path.exists(log) and os.path.getsize(log) else "-"
    print("ROWS", f.replace("$R/", ""), os.path.getsize(f), hashlib.sha256(open(f, "rb").read()).hexdigest()[:16], "|", last)
EOF
    cx "$s" 90 "$t"; rm -f "$t"
    ;;
  stop)
    s=${2:?NAME}; timeout 120 colab stop -s "$s" < /dev/null 2>&1 | q | tail -1
    ;;
  *) sed -n 2,25p "$0"; exit 2 ;;
esac
