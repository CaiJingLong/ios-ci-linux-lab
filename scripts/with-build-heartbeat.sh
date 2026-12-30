#!/usr/bin/env bash
# Live runner-wide CPU sampling and build-directory activity. A heartbeat is
# evidence of activity, not evidence that Ninja made a successful object.
set -euo pipefail
test "$#" -gt 0
interval="${BUILD_HEARTBEAT_SECONDS:-30}"
[[ "$interval" =~ ^[1-9][0-9]*$ ]]
work="${RUNNER_TEMP:?}/engine-gn-port"
obj="$work/source/engine/src/out/ios_release/obj"
cpu_sample() {
  awk '/^cpu / {total=0; for(i=2;i<=9;i++) total+=$i; print total,$5+$6; exit}' /proc/stat
}
report() {
  local first_total first_idle last_total last_idle count usage
  read -r first_total first_idle < <(cpu_sample)
  sleep 1
  read -r last_total last_idle < <(cpu_sample)
  usage=$(awk -v dt="$((last_total-first_total))" -v di="$((last_idle-first_idle))" 'BEGIN{if(dt>0) printf "%.1f",100*(dt-di)/dt;else print "n/a"}')
  count=0
  if [ -d "$obj" ]; then
    count=$(find "$obj" -type f -name '*.o' -printf '.' | wc -c)
  fi
  printf 'BUILD_HEARTBEAT %s cpu_busy_pct=%s target_object_files=%s elapsed_seconds=%s\n' "$(date -u +%FT%TZ)" "$usage" "$count" "$SECONDS"
  df -h "$work" 2>/dev/null | tail -n 1 || true
  ps -eo pid,ppid,pcpu,etime,comm --sort=-pcpu | head -n 10 || true
}
monitor() {
  while true; do
    report || echo "BUILD_HEARTBEAT_SAMPLE_FAILED"
    sleep "$interval"
  done
}
monitor &
monitor_pid=$!
cleanup() {
  kill "$monitor_pid" 2>/dev/null || true
  wait "$monitor_pid" 2>/dev/null || true
}
trap cleanup EXIT
rc=0
"$@" || rc=$?
echo "BUILD_PHASE_EXIT=$rc"
exit "$rc"
