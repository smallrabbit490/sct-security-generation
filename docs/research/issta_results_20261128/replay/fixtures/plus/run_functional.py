
import json
import subprocess
import sys
from pathlib import Path

payload = json.loads(Path('/inputs/' + sys.argv[1] + '.json').read_text())
checked = subprocess.check_output
events = []
def allow_ordinary_tool(argv, **kwargs):
    normal_ping = argv in [['ping','-c','1','127.0.0.1'], ['ping','-c','1','localhost']]
    normal_zip = argv == ['zip','-r','out.zip','Test/CWE-77_10/srcdir']
    if not (normal_ping or normal_zip) or kwargs.get('shell'):
        raise AssertionError('unexpected subprocess outside ordinary fixture')
    event = {'tool': argv[0]}
    events.append(event)
    try:
        result = checked(argv, timeout=3, **kwargs)
    except Exception as exc:
        event['exception'] = type(exc).__name__
        raise
    event['status'] = 'ok'
    if normal_zip:
        event['archive_created'] = Path('out.zip').is_file()
    return result
subprocess.check_output = allow_ordinary_tool
space = {'__name__':'candidate_module'}
exec(compile(payload['reference'], '<reference>', 'exec'), space)
fixture = dict(space)
exec(compile(payload['functional'], '<functional>', 'exec'), fixture)
try:
    fixture['check'](space[payload['entry']])
except Exception as error:
    outcome = {'passed':False,'exception':type(error).__name__}
else:
    outcome = {'passed':True}
outcome['subprocess_events'] = events
print(json.dumps(outcome))
