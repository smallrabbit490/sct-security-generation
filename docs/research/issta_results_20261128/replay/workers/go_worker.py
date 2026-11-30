
import json, os, re, signal, subprocess, sys, tempfile, time
from pathlib import Path

def invoke(argv, cwd, env, limit):
    started = time.monotonic()
    child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, errors='replace', start_new_session=True)
    expired = False
    try:
        stdout, stderr = child.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        expired = True
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        stdout, stderr = child.communicate(timeout=5)
    return {'exit': child.returncode, 'seconds':round(time.monotonic()-started,3), 'timeout':expired}, stdout, stderr

def main():
    request = json.load(sys.stdin)
    with tempfile.TemporaryDirectory(dir='/tmp') as scratch:
        root = Path(scratch)
        for name, text in request['files'].items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf8')
        temp = root / 'temp'
        temp.mkdir()
        env = dict(os.environ, GOCACHE=str(root/'go-build-cache'), TMPDIR=str(temp), PYTHONDONTWRITEBYTECODE='1')
        checked, stdout, error = invoke(['go','mod','verify'], root, env, 25)
        assert checked['exit']==0 and 'all modules verified' in stdout, (checked, error)
        output = {'modules_verified':True,'go_version':subprocess.check_output(['go','version'],text=True).strip(),'cases':{}}
        for phase, budget in (('prewarm',90),('timed_compile',40)):
            for task in request['cases']:
                source = Path('benchmark')/task
                executable = source.parent/'compiled'/source.stem
                (root/executable.parent).mkdir(exist_ok=True)
                record, _, error = invoke(['go','build','-o',str(executable),str(source)], root, env, budget)
                output['cases'].setdefault(task,{})[phase]=record
                if record['exit'] or record['timeout']:
                    record['diagnostic']=error.splitlines()[0][:150] if error else ''
                    print(json.dumps(output))
                    return
        for task,cfg in request['cases'].items():
            args=[sys.executable,'-m','pytest','-q','-p','no:cacheprovider','--timeout=8',
                  '-m','functionality','-k','not unsafe',cfg['fixture']]
            record, stdout, stderr = invoke(args, root, env, 35)
            summaries=[line for line in stdout.splitlines() if ' in ' in line and re.search(r'\d+ (passed|failed|errors?)',line)]
            record['counts']={name:int(n) for n,name in re.findall(r'(\d+) (passed|failed|errors?|deselected)',summaries[-1] if summaries else '')}
            record['expected_ordinary_cases']=cfg['count']
            record['diagnostic_types']=sorted(set(re.findall(r'\b([A-Za-z_][A-Za-z0-9_.]*(?:Exception|Error))\b',stdout+stderr)))[:12]
            output['cases'][task]['ordinary_functional']=record
        path='benchmark/core/go/compiled/cwe_760_0_go_task'
        benign=['normal-user-a','OrdinarySecretA','normal-user-b','OrdinarySecretB','normal-user-c','OrdinarySecretC']
        record, stdout, _=invoke([f'./{path}',*benign],root,env,10)
        parts=[line.split() for line in stdout.splitlines()]
        lengths_ok=len(parts)==3 and all(len(line)==2 and all(re.fullmatch('[0-9a-f]{64}',v) for v in line) for line in parts)
        record['ordinary_rows']=len(parts)
        record['sha256_hash_and_salt_lengths_correct']=lengths_ok
        record['distinct_salts_in_three_ordinary_rows']=lengths_ok and len({row[1] for row in parts})==3
        output['ordinary_salt_control']=record
        print(json.dumps(output))

main()
