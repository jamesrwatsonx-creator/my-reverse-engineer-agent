"""Read-only executable metadata and structural comparison. Does not execute input."""
import argparse
import hashlib
import json
from pathlib import Path

def inspect(path):
    import lief
    p=Path(path)
    if not p.is_file() or p.stat().st_size>128*1024*1024:
        raise ValueError("Expected local file <=128 MiB")
    before=hashlib.sha256(p.read_bytes()).hexdigest()
    binary=lief.parse(str(p))
    if binary is None:
        raise ValueError("Unsupported or invalid executable")
    def names(attr):
        return sorted(set(str(getattr(x,"name",x)) for x in getattr(binary,attr,[]) if str(getattr(x,"name",x))))
    result={"classification":"OBSERVED","sha256":before,"format":str(binary.format),
            "architecture":str(binary.abstract.header.architecture),"entrypoint":int(binary.entrypoint),
            "sections":names("sections"),"libraries":names("libraries"),
            "imports":names("imported_functions"),"exports":names("exported_functions"),
            "provider_version":lief.__version__,"functional_equivalence_verified":False}
    if hashlib.sha256(p.read_bytes()).hexdigest()!=before:
        raise RuntimeError("Artifact changed during inspection")
    return result

def compare(old,new):
    a,b=inspect(old),inspect(new)
    return {"old":a,"new":b,"changes":{key:{"added":sorted(set(b[key])-set(a[key])),
            "removed":sorted(set(a[key])-set(b[key]))} for key in ("sections","libraries","imports","exports")},
            "interpretation":"Structural differences only; feature causation is unverified."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact",type=Path)
    p.add_argument("--compare",type=Path)
    p.add_argument("--authorized",action="store_true",required=True)
    args=p.parse_args()
    print(json.dumps(compare(args.artifact,args.compare) if args.compare else inspect(args.artifact),indent=2))

if __name__=="__main__":
    main()
