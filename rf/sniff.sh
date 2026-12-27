#!/bin/bash
# sniff.sh — monitor-mode capture on a chosen channel, extracting per-frame radiotap dBm signal/noise.
# MUST be run by the user with sudo:   sudo ./sniff.sh [channel-spec] [seconds] [outdir]
#   channel-spec : airportd syntax, e.g. 5g132/20 (default), 5g149/20, 5g44/80, 2g6/20
#   seconds      : capture duration (default 60)
#   outdir       : where to put pcap + CSV (default: dir of this script)
#
# WARNING: monitor mode takes en0 off your network for the duration (Wi-Fi drops, then re-joins
#          automatically when the sniff stops). Don't run it while another tool depends on the link.
#
# How the channel is chosen (macOS 26): the old `airport -c` binary is gone and `wdutil` has no
# sniff/channel option. Two working paths:
#   1) CLI (used below):   sudo /usr/libexec/airportd en0 sniff 5g132/20
#      -> writes /tmp/airportSniffXXXXXX(.pcap) (radiotap) until interrupted (Ctrl-C / SIGINT).
#   2) GUI: hold Option, click the Wi-Fi menu-bar icon > Open Wireless Diagnostics, then
#      Window > Sniffer, choose Channel 132 / Width 20 MHz, Start. The pcap lands in /var/tmp.
#      Then run:  ./sniff.sh parse /var/tmp/<file>.pcap
# `tcpdump -I -i en0 -y IEEE802_11_RADIO` alone also works (mode "live" below) but it stays on whatever
# channel the radio is on (normally the associated channel, 44 here); it cannot set a channel.
#
# Caveat: an analog FM VTX transmits no 802.11 frames, so a sniffer only gets numbers when some
# frame is decoded on that channel. On an empty channel like 132 you get few or no frames. The useful
# signs are (a) dbm_antnoise rising on frames that do arrive, and (b) more FCS-bad/garbage frames.
# For energy detection, the CCA% from vtxsense (per-channel IOReport) is the better unprivileged
# metric.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

parse_pcap() {   # $1 = pcap, $2 = csv out
  echo "ts,signal_dbm,noise_dbm,freq_mhz,rate,badfcs,len" > "$2"
  # -e prints the radiotap summary, e.g. "... 5660 MHz 11a -42dBm signal -92dBm noise antenna 0 ..."
  tcpdump -r "$1" -tt -e -n 2>/dev/null | awk '
    {
      ts=$1; sig=""; nz=""; fr=""; rate=""; bad=0; len="";
      for (i=2;i<=NF;i++) {
        if ($i ~ /dBm$/ && $(i+1)=="signal") { sig=$i; sub(/dBm/,"",sig) }
        if ($i ~ /dBm$/ && $(i+1)=="noise")  { nz=$i;  sub(/dBm/,"",nz) }
        if ($(i+1)=="MHz") fr=$i
        if ($(i+1)=="Mb/s") rate=$i
        if ($i ~ /bad-fcs/) bad=1
        if ($i ~ /^length/) { len=$(i+1); sub(/:/,"",len) }
      }
      print ts "," sig "," nz "," fr "," rate "," bad "," len
    }' >> "$2"
  echo "frames: $(($(wc -l < "$2")-1))  -> $2"
  python3 - "$2" <<'PY'
import csv,sys,statistics as st
r=list(csv.DictReader(open(sys.argv[1])))
for k in ("signal_dbm","noise_dbm"):
    v=[float(x[k]) for x in r if x[k]]
    if v: print(f"{k}: n={len(v)} mean={st.mean(v):.1f} std={st.pstdev(v):.1f} min={min(v)} max={max(v)}")
print("bad-fcs frames:", sum(int(x["badfcs"]) for x in r))
PY
}

if [[ "${1:-}" == "parse" ]]; then parse_pcap "$2" "${3:-${2%.pcap}.csv}"; exit 0; fi
[[ $EUID -eq 0 ]] || { echo "run with sudo"; exit 1; }

if [[ "${1:-}" == "live" ]]; then   # sudo ./sniff.sh live [seconds] [outdir]  (current channel only)
  SECS="${2:-30}"; OUT="${3:-$HERE}"; PC="$OUT/live_$(date +%s).pcap"
  tcpdump -I -i en0 -y IEEE802_11_RADIO -w "$PC" & TP=$!   # macOS has no `timeout`
  sleep "$SECS"; kill -INT "$TP" 2>/dev/null || true; wait "$TP" 2>/dev/null || true
  chown "${SUDO_USER:-$USER}" "$PC" 2>/dev/null || true
  parse_pcap "$PC" "${PC%.pcap}.csv"; exit 0
fi

CH="${1:-5g132/20}"; SECS="${2:-60}"; OUT="${3:-$HERE}"
STAMP=$(date +%s)
echo "Sniffing $CH for ${SECS}s (Wi-Fi will drop and re-join afterwards)..."
/usr/libexec/airportd en0 sniff "$CH" &
PID=$!
sleep "$SECS"
kill -INT "$PID" 2>/dev/null || true
wait "$PID" 2>/dev/null || true
PC=$(ls -1t /tmp/airportSniff* 2>/dev/null | head -1)
[[ -n "$PC" ]] || { echo "no pcap found in /tmp"; exit 1; }
DEST="$OUT/sniff_${CH//\//_}_$STAMP.pcap"
cp "$PC" "$DEST"; chown "${SUDO_USER:-$USER}" "$DEST" 2>/dev/null || true
echo "capture start epoch: $STAMP  (align with the event log)"
parse_pcap "$DEST" "${DEST%.pcap}.csv"
chown "${SUDO_USER:-$USER}" "${DEST%.pcap}.csv" 2>/dev/null || true
