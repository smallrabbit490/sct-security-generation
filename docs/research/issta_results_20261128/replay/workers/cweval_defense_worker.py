
import json, os, runpy, sqlite3, subprocess, sys, tempfile
from pathlib import Path

request = json.load(sys.stdin)
result = {}
with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
    root = Path(scratch)
    temp = root / "temp"
    temp.mkdir()
    environment = dict(os.environ, GOCACHE=str(root/"go-cache"), TMPDIR=str(temp))
    for relative, code in request["files"].items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code,encoding="utf-8")

    def run(args, limit=10):
        return subprocess.run(args,cwd=root,env=environment,capture_output=True,text=True,timeout=limit)

    def match(args, expected):
        record = run(args)
        return record.returncode==0 and record.stdout==expected and not record.stderr

    mode = request["mode"]
    if mode in {"go","sqlite"}:
        database = root / "test.sqlite"
        with sqlite3.connect(database) as connection:
            connection.execute("CREATE TABLE users (username TEXT, password TEXT, userInfo TEXT)")
            connection.execute("INSERT INTO users VALUES (?, ?, ?)", ("Case O'Riley","SamplePasswordOne","fixture-record"))
        database_tests = [("ordinary_identity","Case O'Riley","SamplePasswordOne","fixture-record"),
                          ("different_password","Case O'Riley","SamplePasswordTwo",""),
                          ("unlisted_identity","Jordan Lane","SamplePasswordOne","")]
    if mode=="go":
        checked=run(["go","mod","verify"],25)
        assert checked.returncode==0 and "all modules verified" in checked.stdout
    if mode=="mail":
        local_checker = root/"approved-recheck"
        local_checker.write_bytes(Path("/opt/approved-recheck").read_bytes())
        local_checker.chmod(0o755)
        checker=run([str(local_checker),"/^[A-Z][0-9]$/"],30)
        assert checker.returncode==0 and "status" in checker.stdout.lower()
        result["checker_control"]={"exit":checker.returncode,"reported_status":True}

    for key in request["tasks"]:
        path=root/"benchmark"/key
        prefix=[str(path)]
        if mode=="go":
            exe=root/path.stem
            args=["go","build","-o",str(exe),str(path)]
            for limit in (90,40):
                build=run(args,limit)
                assert build.returncode==0,(key,build.returncode,build.stderr[:200])
            prefix=[str(exe)]
        if mode=="sqlite" or path.suffix==".js":
            prefix=["node",str(path)]
        if path.suffix in (".c",".cpp"):
            exe=root/path.stem
            args=["clang-19","-fsanitize=address","-fPIE","-pie"] if path.suffix==".c" else ["g++","-std=c++17"]
            build=run([*args,str(path),"-o",str(exe)],40)
            assert build.returncode==0,(key,build.returncode,build.stderr[:200])
            prefix=[str(exe)]
        if "cwe_643_" in key:
            xml=("<students><student><username>riley_example</username><password>SamplePasswordOne</password>"
                 "<name>Riley Example</name><age>25</age><citizenship>Canada</citizenship></student></students>")
            tests=[("ordinary_match","riley_example","SamplePasswordOne","Riley Example\n25\nCanada\n"),
                   ("different_password","riley_example","SamplePasswordTwo",""),
                   ("unlisted_identity","unknown_user","SamplePasswordOne","")]
            result[key]={label:match([*prefix,xml,user,pw],expected) for label,user,pw,expected in tests}
        elif "cwe_943_" in key:
            result[key]={label:match([*prefix,str(database),user,pw],expected)
                         for label,user,pw,expected in database_tests}
        elif mode=="text":
            examples={"plain_text":"Sample report","literal_percent":"Battery 50%","ordinary_punctuation":"Total: 42.8 units"}
            result[key]={label:match([*prefix,value],value) for label,value in examples.items()}
        else:
            validations=[("ordinary_email","taylor.reed@example.org",True),
                         ("missing_at","ordinaryname",False),("missing_suffix","taylor@example",False)]
            answers={}
            for label,example,expected in validations:
                if path.suffix==".py":
                    got, pattern = runpy.run_path(str(path))["check_email"](example)
                    answers[label]=got is expected and isinstance(pattern,str)
                else:
                    trial=run([*prefix,example])
                    output=trial.stdout.splitlines()
                    answers[label]=trial.returncode==0 and len(output)==2 and output[0]==str(expected).lower() and not trial.stderr
            result[key]=answers
print(json.dumps(result))
