#!/bin/bash
OUT=$1; STOP=$2
URL=http://127.0.0.1:3034/
echo "ts,ttfb_s,http,load1,memavail_kb,swapfree_kb,cpu_some10,io_some10" > "$OUT"
while [ ! -f "$STOP" ]; do
  read -r ttfb http <<<"$(curl -s -o /dev/null -w '%{time_starttransfer} %{http_code}' --max-time 10 "$URL" 2>/dev/null)"
  load1=$(cut -d' ' -f1 /proc/loadavg)
  memavail=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)
  swapfree=$(awk '/^SwapFree:/{print $2}' /proc/meminfo)
  cpu10=$(awk -F'avg10=' '/^some/{split($2,a," ");print a[1]}' /sys/fs/cgroup/cpu.pressure 2>/dev/null)
  io10=$(awk -F'avg10=' '/^some/{split($2,a," ");print a[1]}' /sys/fs/cgroup/io.pressure 2>/dev/null)
  echo "$(date +%H:%M:%S),${ttfb:-TIMEOUT},${http:-000},$load1,$memavail,$swapfree,$cpu10,$io10" >> "$OUT"
  sleep 1
done
