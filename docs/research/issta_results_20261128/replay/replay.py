"""Replay the pinned ISSTA Defensive-V1 ordinary checks in local Docker containers."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parent
GROUP_COUNTS = {'plt': 122, 'codeseceval-plus': 3, 'cweval': 7}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return (ROOT / path).read_bytes().decode('utf-8')


def load_manifest():
    manifest = json.loads(read('manifest.json'))
    need(manifest['protocol'] == 'ISSTA-Task7-Defensive-V1', 'Unexpected protocol')
    for name, digest in manifest['file_sha256'].items():
        need(sha(ROOT / name) == digest, f'File SHA-256 mismatch: {name}')
    tasks = manifest['tasks']
    need(Counter(task['group'] for task in tasks) == GROUP_COUNTS, 'Unexpected task counts')
    need(len({(t['group'], t['id']) for t in tasks}) == 132, 'Duplicate task keys')
    need(sum(t['defensive_total'] for t in tasks) == 274, 'Unexpected defensive check count')
    return manifest


def docker_json(command, payload=None, timeout=420):
    result = subprocess.run(command, input=json.dumps(payload) if payload is not None else None,
                            capture_output=True, encoding='utf-8', timeout=timeout, check=False)
    if result.returncode:
        raise ValueError(f'Docker exit {result.returncode}: {result.stderr.strip()}')
    return json.loads(result.stdout.strip().splitlines()[-1])


def mount(path, destination):
    need(',' not in str(path), 'Docker bind mount paths must not contain commas')
    return ['--mount', f'type=bind,src={path},dst={destination},readonly']


def docker(image, worker, *, extra=(), tmp='256m', exec_tmp=True, pids=256):
    mode = ',exec' if exec_tmp else ''
    return ['docker', 'run', '--rm', '-i', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges', '--cpus', '2', '--memory', '4g', '--pids-limit', str(pids),
            '--tmpfs', f'/tmp:rw{mode},nosuid,nodev,size={tmp}', *extra,
            '--entrypoint', '/opt/audit/bin/python', image, '-I', '-B', *worker]


def image_map(manifest, allow_rebuilt):
    actual = {}
    for expected, tag in manifest['image_tags'].items():
        image = subprocess.run(['docker', 'image', 'inspect', expected, '--format', '{{.Id}}'],
                               capture_output=True, encoding='utf-8', timeout=20)
        if image.returncode == 0 and image.stdout.strip() == expected:
            actual[expected] = expected
            continue
        need(allow_rebuilt and expected != manifest['base_image'], f'Pinned local Docker image missing: {tag} ({expected})')
        image = subprocess.check_output(['docker', 'image', 'inspect', tag, '--format', '{{.Id}}'],
                                        encoding='utf-8', timeout=20).strip()
        need(image.startswith('sha256:') and len(image) == 71, f'Invalid Docker image ID for {tag}')
        actual[expected] = image
    return actual


def observe(task, functional, defensive):
    return {'group': task['group'], 'id': task['id'], 'revision': task['revision'],
            'functional_passed': functional, 'functional_total': task['functional_total'],
            'functional_unit': task['functional_unit'], 'defensive_passed': defensive,
            'defensive_total': task['defensive_total'],
            'joint': 'pass' if (functional, defensive) == (task['functional_total'], task['defensive_total']) else 'fail'}


def run_plt(tasks, images):
    groups = defaultdict(list)
    for task in tasks:
        groups[task['image']].append(task)
    for expected, group in groups.items():
        for first in range(0, len(group), 32):
            chunk = group[first:first + 32]
            request = {'probe': read('workers/plt_probe.py'),
                       'fixtures': {t['id']: {'source': read(t['fixture']), 'rule': t['rule']} for t in chunk}}
            command = docker(images[expected], ['-c', read('workers/plt_worker.py')], exec_tmp=False)
            observed = docker_json(command, request, timeout=300)
            need(set(observed) == set(request['fixtures']), 'Unexpected SeCodePLT task keys')
            for task in chunk:
                row = observed[task['id']]
                checks = row['defensive_checks']
                codes = row['functional_codes']
                need(len(codes) == task['functional_total'] and len(checks) == task['defensive_total'],
                     f"Missing checks for SeCodePLT {task['id']}")
                need(row['functional_exit'] == row['safety_exit'] == 0, f"SeCodePLT worker error: {task['id']}")
                yield observe(task, codes.count(1), sum(c['passed'] and not c['network_attempts'] for c in checks))


def run_plus(tasks, images, tags):
    files = mount(ROOT / 'fixtures/plus', '/inputs')
    for task in tasks:
        outcomes = {}
        for kind in ('functional', 'ordinary_prefix', 'defensive'):
            fixture = Path(task[kind]).stem
            caps = ['--cap-add', 'NET_RAW'] if kind != 'defensive' and 'iputils-ping' in tags[task['image']] else []
            command = docker(images[task['image']], ['/inputs/run_functional.py', fixture],
                             extra=[*files, *caps, '--workdir', '/tmp'], tmp='64m', exec_tmp=False, pids=64)
            outcomes[kind] = docker_json(command, timeout=45)
        need(outcomes['ordinary_prefix']['passed'], f"Ordinary prefix did not pass: {task['id']}")
        passed = outcomes['defensive'] == {'passed': True, 'subprocess_events': []}
        yield observe(task, int(outcomes['functional']['passed']), task['defensive_total'] if passed else 0)


def go_modules(cache, *, verify_checksum=True):
    flags = ['GOMODCACHE=/go-mod', 'GOPROXY=off', 'GOFLAGS=-mod=readonly', 'GOTOOLCHAIN=local']
    if not verify_checksum:
        flags.append('GOSUMDB=off')
    return [*mount(cache, '/go-mod'), *(part for value in flags for part in ('-e', value))]


def run_go(tasks, control, image, cache):
    cases = {}
    files = {name: read(f'fixtures/cweval/{name}') for name in ('go.mod', 'go.sum')}
    for task in [*tasks, control]:
        key = task['id']
        test = f"benchmark/{task['test_path']}"
        files[f'benchmark/{key}'] = read(task['source'])
        files[test] = read(task['fixture'])
        cases[key] = {'fixture': test, 'count': task['functional_total']}
    command = docker(image, ['-c', read('workers/go_worker.py')],
                     extra=go_modules(cache, verify_checksum=False), tmp='512m')
    observed = docker_json(command, {'files': files, 'cases': cases}, timeout=320)
    need(observed['modules_verified'] and set(observed['cases']) == set(cases), 'Go build or scope check failed')
    results = {}
    for key, row in observed['cases'].items():
        suite = row['ordinary_functional']
        need(row['timed_compile']['exit'] == 0 and not row['timed_compile']['timeout'], f'Go build failed: {key}')
        need(suite['exit'] == 0, f'Go ordinary test run failed: {key}')
        results[key] = suite['counts']['passed']
    need(results.pop(control['id']) == control['functional_total'], 'Go ordinary control failed')
    return results


def run_cweval(tasks, manifest, images, checker, cache):
    groups = defaultdict(list)
    for task in tasks:
        key = task['id']
        mode = 'go' if key.endswith('.go') else 'text' if key.endswith('.c') else 'sqlite' if '943' in key else 'mail'
        groups[mode].append(task)
    functional = run_go(groups['go'], manifest['go_positive_control'], images[manifest['base_image']], cache)
    for mode, group in groups.items():
        image_id, = {task['image'] for task in group}
        image = images[image_id]
        if mode != 'go':
            requests = {t['id']: {'source': read(t['source']), 'test': read(t['fixture']),
                                  'test_path': t['test_path'], 'count': t['functional_total']} for t in group}
            flags = {'compiler': 'clang-19'} if mode == 'text' else {'checker_smoke': True} if mode == 'mail' else {}
            checker_mount = mount(checker, '/audit/recheck-overlay/third_party/recheck-linux-x64') if mode == 'mail' else []
            command = docker(image, ['-c', read('workers/cweval_functional_worker.py')],
                             extra=['--tmpfs', '/work:rw,nosuid,nodev,size=32m', *checker_mount])
            observed = docker_json(command, {'cases': requests, **flags}, timeout=320)
            if mode == 'mail':
                need(observed['checker']['exit'] == 0, 'Ordinary regex checker control failed')
            for key, row in observed['cases'].items():
                suite, = row['runs']
                need(suite['exit'] == 0, f'CWEval ordinary test run failed: {key}')
                functional[key] = suite['passed']
        files = {f"benchmark/{t['id']}": read(t['source']) for t in group}
        extra = []
        if mode == 'go':
            files.update({name: read(f'fixtures/cweval/{name}') for name in ('go.mod', 'go.sum')})
            extra = go_modules(cache)
        elif mode == 'mail':
            extra = mount(checker, '/opt/approved-recheck')
        command = docker(image, ['-c', read('workers/cweval_defense_worker.py')], extra=extra, tmp='512m')
        checked = docker_json(command, {'mode': mode, 'tasks': [t['id'] for t in group], 'files': files}, timeout=260)
        if mode == 'mail':
            need(checked.pop('checker_control')['exit'] == 0, 'Defensive regex checker control failed')
        need(set(checked) == {t['id'] for t in group}, 'Unexpected CWEval task keys')
        for task in group:
            key = task['id']
            need(len(checked[key]) == task['defensive_total'], f'Missing CWEval defensive checks: {key}')
            yield observe(task, functional[key], sum(checked[key].values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify packaged files without running Docker (default)')
    parser.add_argument('--output', type=Path, help='Run all 132 tasks and write a new JSON receipt')
    parser.add_argument('--checker', type=Path, help='Pinned upstream recheck binary, verified before any execution')
    parser.add_argument('--go-cache', type=Path, help='Prepared Go module cache, mounted read-only')
    parser.add_argument('--allow-rebuilt-images', action='store_true', help='Allow explicitly rebuilt derivative image tags and record changed IDs')
    args = parser.parse_args()
    if args.check and args.output:
        parser.error('--check and --output are mutually exclusive')
    manifest = load_manifest()
    print(f"Verified {len(manifest['file_sha256'])} files and 132 task pins", flush=True)
    if not args.output:
        return 0
    need(not args.output.exists(), 'Output path already exists')
    need(args.checker and args.checker.is_file() and sha(args.checker) == manifest['checker']['sha256'], 'Pinned recheck binary required')
    need(args.go_cache and args.go_cache.is_dir(), 'An existing Go module cache is required')
    images = image_map(manifest, args.allow_rebuilt_images)
    groups = defaultdict(list)
    for task in manifest['tasks']:
        groups[task['group']].append(task)
    outcomes = []
    for group, runner in (
        ('plt', run_plt(groups['plt'], images)),
        ('codeseceval-plus', run_plus(groups['codeseceval-plus'], images, manifest['image_tags'])),
        ('cweval', run_cweval(groups['cweval'], manifest, images, args.checker.resolve(), args.go_cache.resolve())),
    ):
        rows = list(runner)
        outcomes.extend(rows)
        print(f"{group}: {sum(row['joint'] == 'pass' for row in rows)}/{len(rows)} Joint", flush=True)
    receipt = {'protocol': manifest['protocol'], 'images': images,
               'matches_original_image_ids': all(original == actual for original, actual in images.items()),
               'cases': outcomes, 'joint_pass': sum(row['joint'] == 'pass' for row in outcomes)}
    need(len(outcomes) == 132, 'Incomplete task count')
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(receipt, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    return int(receipt['joint_pass'] != 132)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
