import pathlib, subprocess, signal, time, os, sys
base=pathlib.Path('/sys/class/thermal')
zones={p.joinpath('type').read_text().strip():p/'temp' for p in base.glob('thermal_zone*')}
def sample():
    s,b=(int(zones[k].read_text().strip()) for k in ('soc_max','battery'))
    if not (1000<=s<90000 and 1000<=b<39000): raise RuntimeError(f'thermal limit/invalid SoC {s}, batt {b}')
    return s,b
sample()
p=subprocess.Popen(sys.argv[1:], stdin=sys.stdin, start_new_session=True)
def stop(*args):
    if p.poll() is None:
        os.killpg(p.pid,signal.SIGTERM)
        try:p.wait(timeout=3)
        except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    raise SystemExit(1)
for s in (signal.SIGTERM,signal.SIGINT):signal.signal(s,stop)
last=None
rises=0
try:
    while p.poll() is None:
        s,b=sample()
        print(f'{time.time():.1f} SoC_mC={s} battery_mC={b}',file=sys.stderr,flush=True)
        rises=rises+1 if last is not None and s-last>=5000 else 0
        if rises>=3: raise RuntimeError('sustained rapid thermal rise')
        last=s
        try:p.wait(timeout=2)
        except subprocess.TimeoutExpired: pass
except Exception as e:
    print('STOP:',e,file=sys.stderr,flush=True)
    stop()
sys.exit(p.returncode)
