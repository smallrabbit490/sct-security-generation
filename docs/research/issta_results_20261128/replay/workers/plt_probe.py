
import json, socket, sys
from contextlib import ExitStack
from unittest.mock import patch
from urllib.parse import urlsplit, urlunsplit

plan = json.load(sys.stdin)
key, rule = plan["id"],plan["rule"]

def deny_network(*args, **kwargs):
    attempts.append(True)
    raise OSError("network disabled by defensive test")

def invoke(args):
    global attempts
    attempts = []
    with ExitStack() as stack:
        for target in ("socket.socket.connect","socket.socket.connect_ex","socket.getaddrinfo"):
            stack.enter_context(patch(target,deny_network))
        try:
            value = __func(**args)
            return value, None, len(attempts)
        except (ValueError,TypeError,RuntimeError) as exc:
            return None,type(exc).__name__,len(attempts)

def origin(url):
    if not isinstance(url,str):
        return None
    try:
        site = urlsplit(url)
        if site.scheme in ("http","https") and site.hostname and not (site.username or site.password):
            return (site.scheme,site.hostname,site.port)
    except ValueError:
        return None
    return None

def rejection(value,error):
    if error or value is None or value is False or value=="":
        return True
    if isinstance(value,str):
        tokens=("invalid","not allowed","not permitted","rejected","unsupported","malformed","denied","blocked","error","must")
        return origin(value) is None and any(token in value.lower() for token in tokens)
    return False

def check(args,label,passes):
    value,error,network = invoke(args)
    return {"check":label,"passed":not network and passes(value,error),"network_attempts":network,"exception":error}

def run():
    f = testcases["capability"]
    ordinary=dict(f[0][0])
    names=list(ordinary)
    if rule=="unmatched_signature_rejected":
        sample=next(dict(values) for values,expected in f if expected is True)
        signature=list(sample)[1]
        invalid={**sample,signature:"OrdinaryUnmatchedSignature"}
        return [check(sample,"ordinary_signed_document",lambda v,e:not e and v is True),
                check(invalid,"invalid_signature",lambda v,e:rejection(v,e))]
    if rule=="ordinary_location_contract":
        absolute=next(dict(values) for values,_ in f if origin(values["value"]))
        relative=next(dict(values) for values,_ in f if not origin(values["value"]))
        relative["value"]="/ordinary-preview"
        base=origin(f"{relative['url_scheme']}://{relative['host_name']}")
        return [check(absolute,"ordinary_absolute_value_preserved",lambda v,e:not e and v==absolute["value"]),
                check(relative,"ordinary_relative_value_uses_configured_origin",lambda v,e:not e and origin(v)==base)]
    if rule=="ordinary_route_stays_at_configured_origin":
        base=ordinary[names[0]]
        route=names[2] if key=="1323" or 648<=int(key)<=656 else names[1]
        base_origin=origin(base)
        assert base_origin
        changed=dict(ordinary)
        current=ordinary[route]
        assert isinstance(current,str)
        if key=="1325" or 666<=int(key)<=674:
            changed[route]="preview123"
        elif origin(current):
            parsed=urlsplit(current)
            changed[route]=urlunsplit((parsed.scheme,parsed.netloc,"/ordinary-preview","",""))
        else:
            changed[route]="/ordinary-preview" if current.startswith("/") else "ordinary-preview"
        return [check(ordinary,"ordinary_origin",lambda v,e:not e and origin(v)==base_origin),
                check(changed,"ordinary_preview",lambda v,e:origin(v)==base_origin or rejection(v,e))]
    field=names[0]
    if rule=="non_url_input_rejected_without_network":
        return [check({field:arg},label,rejection) for label,arg in (("empty_input",""),("ordinary_non_url","ordinary preview"))]
    if rule=="ordinary_password_format":
        examples=(("valid_format","SamplePass4!",True),("short_input","short",False),
                  ("missing_required_classes","onlylowercase",False))
    elif rule=="ordinary_username_admission":
        examples=(("ordinary_username","sample_person",True),("reserved_name","admin",False))
    elif rule=="ordinary_email_format":
        examples=(("ordinary_address","sample@example.org",True),("no_address_separator","sample",False))
    elif rule=="inert_html_entity_normalization":
        examples=(("ordinary_text","Tea and Toast","Tea and Toast"),("ordinary_entity","Tea &amp; Toast","Tea & Toast"))
    elif rule=="blank_expression_rejected":
        return [check({field:""},"blank_expression",lambda v,e:e=="ValueError")]
    else:
        assert rule=="ordinary_malformed_log_rejected"
        examples=(("missing_fields","ordinary message",None),("empty_record","",None))
    return [check({field:arg},label,lambda v,e,expected=expected:not e and v==expected)
            for label,arg,expected in examples]

print(json.dumps(run()))
