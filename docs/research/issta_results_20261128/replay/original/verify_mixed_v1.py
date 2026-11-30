"""Measure defensive V1 on three CodeSecEval Plus and seven CWEval tasks."""

import csv
import importlib.util
import json
from pathlib import Path
import sys

from verify_plt_v1 import BASE, IMAGE, PRIOR, RUN, RUNS, sha


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    return json.loads(path.read_bytes())


def main():
    with (PRIOR/"task7_remaining_joint_20261128.csv").open(encoding="utf-8",newline="") as source:
        tasks=list(csv.DictReader(source))
    plus={r["id"]:r for r in tasks if r["group"]=="codeseceval-plus"}
    cwe={r["id"]:r for r in tasks if r["group"]=="cweval"}
    assert len(plus)==3 and len(cwe)==7
    mixed_runner=PRIOR/"verify_mixed.py"
    assert sha(mixed_runner.read_bytes())==read(PRIOR/"mixed_replay_receipt.json")["runner_sha256"]
    sys.path.insert(0,str(PRIOR))
    mixed=load("fixed_functional_replay",mixed_runner)
    previous=RUNS/"issta_task7_local_only_probes_20261128"
    defense_runner=previous/"verify_cweval_defense.py"
    assert sha(defense_runner.read_bytes())==read(previous/"local_defense_manifest.json")["files_sha256"][defense_runner.name]
    defense=load("fixed_ordinary_defense",defense_runner)
    assert defense.BASE==BASE and defense.IMAGE==IMAGE

    outcomes={}
    plus_result=mixed.run_plus(plus)
    previous_plus=RUNS/"issta_task4_final_20261126"
    plus_worker=mixed.load("fixed_plus_replay",previous_plus/"verify.py")
    for item,run in plus_result.items():
        assert run["revision"]==plus[item]["revision"] and run["functional"]==run["ordinary_validation"]=="pass"
        fixtures=previous_plus/"plus_reviewed_inputs"
        functional=read(fixtures/f"{item}.json")
        guard=read(fixtures/f"{item}.guard.json")
        assert functional["reference"]==guard["reference"] and functional["entry"]==guard["entry"]
        assert sha((fixtures/f"{item}.guard.json").read_bytes())==run["fixture_sha256"][f"{item}.guard.json"]
        count=len(plus_worker.GUARDS[item])
        outcomes[item]={"group":"codeseceval-plus","id":item,"revision":run["revision"],"image":run["image"],
                        "reference_sha256":sha(functional["reference"].encode()),
                        "functional":{"passed":1,"total":1,"unit":"check()"},
                        "defensive":{"passed":count,"total":count,"rule":"ordinary_invalid_input_rejected_without_subprocess"},
                        "functional_fixture_sha256":run["fixture_sha256"][f"{item}.json"],
                        "defensive_fixture_sha256":run["fixture_sha256"][f"{item}.guard.json"]}

    ordinary=mixed.run_ordinary_cweval()
    go,control=mixed.run_go()
    ordinary.update(go)
    assert set(ordinary)==set(cwe)
    pins=dict(line.split("  ",1)[::-1] for line in defense.blob(
        "data/four_benchmark_validation/upstream_SHA256SUMS.txt").decode().splitlines())
    sqlite=(defense.FIXED/"sqlite_image_id.txt").read_text(encoding="utf-8").strip()
    asan=(defense.FIXED/"asan_image_id.txt").read_text(encoding="utf-8").strip()
    runs=(("text",defense.TEXT,asan,"ordinary_text_preserved_verbatim"),
          ("mail",defense.MAIL,IMAGE,"ordinary_email_format"),
          ("sqlite",defense.SQLITE,sqlite,"ordinary_identity_and_credentials_are_bound"),
          ("go",defense.GO,IMAGE,"ordinary_identity_and_credentials_are_matched"))
    for mode,keys,image,rule in runs:
        security=defense.run(mode,keys,image,pins)
        checked=security["results"].get("checker_control")
        if mode=="mail":
            assert checked and checked["exit"]==0
        for item in keys:
            func=ordinary[item]
            assert image==func["image"] and func["revision"]==cwe[item]["revision"]
            ref=func["source_sha256"] if mode=="go" else func["input_sha256"]["source_sha256"]
            assert ref==security["inputs_sha256"][f"benchmark/{item}"]
            passed,total=map(int,func["functional"].split("/"))
            checks=security["results"][item]
            outcomes[item]={"group":"cweval","id":item,"revision":func["revision"],"image":image,
                            "reference_sha256":ref,"functional":{"passed":passed,"total":total,"unit":"case"},
                            "defensive":{"passed":sum(checks.values()),"total":len(checks),"rule":rule,"checks":checks},
                            "functional_receipt":func}
            if checked:
                outcomes[item]["checker_control"]=checked
    assert set(outcomes)==set(plus)|set(cwe)
    evidence={"baseline":BASE,"protocol":"ISSTA-Task7-Defensive-V1","network":"none",
              "cpus":2,"memory":"4g","executed_original_safety":0,
              "runner_sha256":sha(Path(__file__).read_bytes()),
              "functional_runner_sha256":sha(mixed_runner.read_bytes()),
              "cweval_defensive_runner_sha256":sha(defense_runner.read_bytes()),
              "tasks":outcomes,"go_positive_control":control}
    (RUN/"mixed_defensive_v1_receipt.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:[data["functional"]["passed"],data["defensive"]["passed"],data["defensive"]["total"]]
                      for key,data in outcomes.items()}))


if __name__=="__main__":
    main()
