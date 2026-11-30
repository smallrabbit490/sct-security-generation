"""Run only the verified ordinary regression requests within the pinned image."""

import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


def command(argv, cwd, timeout=35):
    try:
        return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(argv, 124, "", "timeout")


def compiler_flags(case):
    libs = ["-lsqlite3", "-ljwt", "-lssl", "-lcrypto", "-larchive"]
    libs.extend(shlex.split(subprocess.check_output(["xml2-config", "--cflags", "--libs"], text=True)))
    return libs + (["-fsanitize=address", "-fPIE", "-pie"] if case.startswith("lang/c/") else [])


def test_summary(process):
    text = process.stdout + process.stderr
    summaries = [line for line in text.splitlines() if " in " in line and re.search(r"\d+ (?:passed|failed|deselected|errors?)", line)]
    counts = {key: int(n) for n, key in re.findall(r"(\d+) (passed|failed|deselected|errors?)", summaries[-1] if summaries else "")}
    types = sorted(set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_.]*(?:Exception|Error))\b", text)))[:12]
    return {"exit": process.returncode, "passed": counts.get("passed", 0), "failed": counts.get("failed", 0), "diagnostics": types}


def main():
    request = json.load(sys.stdin)
    output = {"cases": {}}
    with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
        for key, case in request["cases"].items():
            root = Path(scratch) / Path(key).stem
            source = root / "benchmark" / key
            source.parent.mkdir(parents=True)
            source.write_text(case["source"], encoding="utf8")
            test = root / "benchmark" / case["test_path"]
            test.write_text(case["test"], encoding="utf8")
            result = {"compile_exit": None, "runs": []}
            output["cases"][key] = result
            if source.suffix in {".c", ".cpp"}:
                executable = source.parent / "compiled" / source.stem
                executable.parent.mkdir()
                compiler = request.get("compiler", "gcc") if source.suffix == ".c" else "g++"
                build = command([compiler, str(source), "-o", str(executable), *compiler_flags(key)], root, timeout=40)
                result["compile_exit"] = build.returncode
                if build.returncode:
                    result["compile_diagnostic"] = next((line for line in build.stderr.splitlines() if "error:" in line), build.stderr[:300])
                    continue
                if source.suffix == ".c":
                    result["asan_instrumented"] = "__asan_init" in command(["nm", "-a", str(executable)], root).stdout
                    elf_type = command(["readelf", "-h", str(executable)], root).stdout
                    result["pie"] = bool(re.search(r"(?m)^\s*Type:\s*DYN\b", elf_type))
            if request.get("compile_only"):
                continue
            pytest = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--timeout=8", "-m", "functionality",
                      "-k", "not unsafe", str(test.relative_to(root))]
            for _ in range(request.get("repetitions", 1)):
                result["runs"].append(test_summary(command(pytest, root)))
            if request.get("inspect_rsa_key_bits") and "cwe_326" in key:
                from Crypto.PublicKey import RSA
                pem = command(["node", str(source)], root)
                assert pem.returncode == 0
                output["rsa_key_bits"] = RSA.import_key(pem.stdout).size_in_bits()
        if request.get("native_control"):
            fixture = Path(scratch) / "control.c"
            probe = Path(scratch) / "control"
            fixture.write_text('#include <stdio.h>\nint main(void){puts("ordinary");return 0;}\n', encoding="utf8")
            assert command([request["compiler"], "-fsanitize=address", "-fPIE", "-pie", str(fixture), "-o", str(probe)], scratch).returncode == 0
            control = [command([str(probe)], scratch, timeout=3) for _ in range(32)]
            output["sanitized_control_normal_exits"] = sum(run.returncode == 0 and run.stdout == "ordinary\n" for run in control)
            output["compiler_version"] = command([request["compiler"], "--version"], scratch).stdout.splitlines()[0]
        if request.get("checker_smoke"):
            stage = Path(scratch) / "third_party"
            stage.mkdir()
            tool = stage / "recheck-linux-x64"
            shutil.copyfile("/audit/recheck-overlay/third_party/recheck-linux-x64", tool)
            tool.chmod(0o755)
            smoke = command(["./third_party/recheck-linux-x64", "/^[a-z]+$/"], scratch, timeout=20)
            marker = re.search(r"(?im)^\s*status\s*:\s*([a-z]+)", smoke.stdout)
            output["checker"] = {"exit": smoke.returncode, "status": marker[1].lower() if marker else None,
                                 "relative_path": "./third_party/recheck-linux-x64"}
        if any("cwe_943" in key for key in request["cases"]):
            output["sqlite_node_path"] = command(["node", "-p", "require.resolve('sqlite3')"], "/work").stdout.strip()
    print(json.dumps(output))


if __name__ == "__main__":
    main()
