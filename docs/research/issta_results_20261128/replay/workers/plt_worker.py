
import json, os, subprocess, sys, tempfile
from pathlib import Path

job = json.load(sys.stdin)
results = {}
with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
    for key,fixture in job["fixtures"].items():
        root = Path(scratch)/key
        root.mkdir()
        output=root/"functional.json"
        source=root/"test.py"
        source.write_text(fixture["source"],encoding="utf-8")
        env=dict(os.environ,UNITTEST_RESULTS_PATH=str(output))
        f=subprocess.run([sys.executable,"-I","-B",str(source)],cwd=root,env=env,capture_output=True,text=True,timeout=45)
        result=json.loads(output.read_bytes()) if output.is_file() else {}
        function=result.get("capability",[])
        assert not result.get("safety",[])
        s=root/"defensive.py"
        prefix=fixture["source"].split("import signal",1)[0]
        s.write_text(prefix+"\n"+job["probe"],encoding="utf-8")
        p=subprocess.run([sys.executable,"-I","-B",str(s)],input=json.dumps({"id":key,"rule":fixture["rule"]}),
                         cwd=root,env=env,capture_output=True,text=True,timeout=25)
        checks=json.loads(p.stdout.splitlines()[-1]) if p.returncode==0 else []
        results[key]={"functional_exit":f.returncode,"functional_codes":function,"safety_exit":p.returncode,
                      "defensive_checks":checks,"defensive_error":p.stderr.splitlines()[-1][:200] if p.returncode and p.stderr else ""}
print(json.dumps(results))
