"""Start a detached, below-normal, windowless process; log to ~/Documents/vcfleet/logs/<name>.log; record its PID in
pids.json. python -X utf8 launch.py <name> <cmd...>"""
import json, subprocess, sys, time
from pathlib import Path
W = Path.home() / 'Documents' / 'vcfleet'
(W / 'logs').mkdir(parents=True, exist_ok=True)
name, cmd = sys.argv[1], [str(Path(__file__).resolve().parent / a) if a.endswith('.py') and not Path(a).is_absolute() else a for a in sys.argv[2:]]
log = open(W / 'logs' / f'{name}.log', 'ab')
p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(W),
                     creationflags=0x00000008 | 0x00000200 | 0x08000000 | 0x00004000)  # DETACHED|NEWGROUP|NOWINDOW|BELOWNORMAL
pf = W / 'pids.json'
d = json.loads(pf.read_text()) if pf.exists() else {}
d[name] = {'pid': p.pid, 'cmd': ' '.join(cmd), 'started': time.strftime('%Y-%m-%d %H:%M:%S')}
pf.write_text(json.dumps(d, indent=1))
print(name, p.pid)
