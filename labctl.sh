#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/.venv"
LOG_DIR="$ROOT/logs"
PID_DIR="$ROOT/.pids"
mkdir -p "$LOG_DIR" "$PID_DIR"

usage() {
  cat <<EOF
Usage: $0 <command> <lab>
Commands:
  start <lab>      Start lab service in background and save pid
  stop <lab>       Stop lab service
  status <lab>     Show lab status
  logs <lab>       Tail current lab log file
  run <lab>        Run lab in foreground
  start-all        Start all lab services
  stop-all         Stop all lab services
  logs-all         Tail all lab logs with prefixes
  run-all          Start all labs and show all logs in one terminal
  help             Show this message
Examples:
  $0 start 2
  $0 status 5
  $0 logs 3
  $0 run-all
EOF
}

pycmd() {
  local lab=$1
  local script="$ROOT/lab${lab}/main.py"
  if [[ ! -f "$script" ]]; then
    echo "Lab $lab script not found: $script"
    exit 1
  fi
  echo "python $script"
}

lab_port() {
  case "$1" in
    1) echo 8091 ;; 2) echo 8092 ;; 3) echo 8093 ;; 4) echo 8094 ;; 5) echo 8095 ;; 6) echo 8096 ;; 7) echo 8097 ;;
    *) echo "unknown" ;;
  esac
}

pid_file() {
  echo "$PID_DIR/lab$1.pid"
}

log_file() {
  echo "$LOG_DIR/lab$1.log"
}

check_pid() {
  local pid=$1
  if [[ -z "$pid" ]]; then
    return 1
  fi
  if kill -0 "$pid" >/dev/null 2>&1; then
    return 0
  fi
  return 1
}

activate_venv() {
  if [[ -f "$VENV/bin/activate" ]]; then
    # shellcheck source=/dev/null
    source "$VENV/bin/activate"
  else
    echo "Virtualenv not found at $VENV"
    exit 1
  fi
}

logs_all() {
  local logfile_dir="$LOG_DIR"
  python3 - "$logfile_dir" <<'PY'
import glob, os, sys, time
log_dir = sys.argv[1]
paths = sorted(glob.glob(os.path.join(log_dir, 'lab*.log')))
if not paths:
    print('No lab logs found in', log_dir)
    sys.exit(1)
files = []
for path in paths:
    try:
        f = open(path, 'r', encoding='utf-8', errors='replace')
    except Exception as exc:
        print(f'Failed to open {path}: {exc}', file=sys.stderr)
        continue
    f.seek(0, 2)
    files.append((os.path.basename(path), f))
try:
    while True:
        activity = False
        for name, f in files:
            line = f.readline()
            if line:
                sys.stdout.write(f'[{name}] {line}')
                sys.stdout.flush()
                activity = True
        if not activity:
            time.sleep(0.2)
except KeyboardInterrupt:
    pass
PY
}

cmd="$1" || true
case "$cmd" in
  help|'' ) usage; exit 0 ;;
  start)
    lab="$2"
    activate_venv
    pidfile=$(pid_file "$lab")
    if [[ -f "$pidfile" ]]; then
      pid=$(<"$pidfile")
      if check_pid "$pid"; then
        echo "Lab $lab already running with PID $pid"
        exit 0
      fi
      rm -f "$pidfile"
    fi
    logfile=$(log_file "$lab")
    nohup python "$ROOT/lab${lab}/main.py" >"$logfile" 2>&1 &
    echo "$!" >"$pidfile"
    echo "Started lab $lab with PID $! (log: $logfile)"
    ;;
  stop)
    lab="$2"
    pidfile=$(pid_file "$lab")
    if [[ ! -f "$pidfile" ]]; then
      echo "No PID file for lab $lab"
      exit 1
    fi
    pid=$(<"$pidfile")
    if ! check_pid "$pid"; then
      echo "Process $pid is not running"
      rm -f "$pidfile"
      exit 1
    fi
    kill "$pid"
    rm -f "$pidfile"
    echo "Stopped lab $lab"
    ;;
  status)
    lab="$2"
    pidfile=$(pid_file "$lab")
    if [[ -f "$pidfile" ]]; then
      pid=$(<"$pidfile")
      if check_pid "$pid"; then
        echo "Lab $lab is running with PID $pid"
        exit 0
      fi
      echo "Lab $lab pid file exists but process $pid is not running"
      exit 1
    fi
    echo "Lab $lab is not running"
    ;;
  logs)
    lab="$2"
    logfile=$(log_file "$lab")
    if [[ ! -f "$logfile" ]]; then
      echo "No log file for lab $lab"
      exit 1
    fi
    tail -f "$logfile"
    ;;
  run)
    lab="$2"
    activate_venv
    python "$ROOT/lab${lab}/main.py"
    ;;
  start-all)
    for lab in 1 2 3 4 5 6 7; do
      "$0" start "$lab"
    done
    ;;
  stop-all)
    for lab in 1 2 3 4 5 6 7; do
      "$0" stop "$lab" || true
    done
    ;;
  logs-all)
    logs_all
    ;;
  run-all)
    "$0" start-all
    "$0" logs-all
    ;;
  *)
    usage
    exit 1
    ;;
esac
