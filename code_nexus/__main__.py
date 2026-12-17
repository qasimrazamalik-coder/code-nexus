"""Read-only Python AST inventory and reverse import impact."""
import argparse, ast, io, json, os, stat, tokenize
from collections import deque
from pathlib import Path

SKIP={".git",".venv","venv","__pycache__","node_modules","dist","build","site-packages"}
LIMIT=1<<20

def source(path):
    if path.is_symlink() or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("not a regular file")
    flags=os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
    with os.fdopen(os.open(path,flags),"rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("not a regular file")
        data=stream.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("source exceeds 1 MiB")
    return data.decode(tokenize.detect_encoding(io.BytesIO(data).readline)[0])

def index(root):
    modules={}; parsed={}; problems=[]; count=0; byte_budget=128<<20
    def onerror(_):
        raise ValueError("unable to enumerate source tree")
    for directory,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
        here=Path(directory)
        dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d not in SKIP and not (here/d).is_symlink())
        for name in sorted(files):
            if not name.endswith(".py") or name.startswith("."):
                continue
            count+=1
            if count>10000:
                raise ValueError("file limit exceeded; narrow the root")
            path=here/name
            rel=path.relative_to(root).as_posix()
            parts=path.relative_to(root).with_suffix("").parts
            pkg=parts[-1]=="__init__"
            parts=parts[:-1] if pkg else parts
            if not all(s.isidentifier() for s in parts):
                problems.append({"file":rel,"line":None,"kind":"InvalidModuleName"})
                continue
            try:
                text=source(path)
                tree=ast.parse(text,filename=rel)
            except (SyntaxError, UnicodeError, OSError, ValueError, RecursionError) as error:
                problems.append({"file":rel,"line":getattr(error,"lineno",None),"kind":type(error).__name__})
                continue
            byte_budget-=len(text.encode("utf-8"))
            if byte_budget<0:
                raise ValueError("source budget exceeded; narrow the root")
            if parts in modules:
                raise ValueError("ambiguous module: "+".".join(parts))
            modules[parts]=rel
            symbols=[{"name":n.name,"line":n.lineno,"kind":type(n).__name__}
                     for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
            imports=[n for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))]
            parsed[rel]=(parts,pkg,symbols,imports)
    for key, rel in sorted(modules.items()):
        if any(key[:i] in modules and not parsed[modules[key[:i]]][1] for i in range(1,len(key))):
            raise ValueError("non-package module shadows indexed descendant: "+rel)
    edges=set(); unresolved=set()
    for rel,(parts,pkg,_,imports) in parsed.items():
        package=parts if pkg else parts[:-1]
        for n in imports:
            if isinstance(n,ast.Import):
                candidates=[tuple(a.name.split(".")) for a in n.names]
            else:
                if n.level>len(package):
                    unresolved.add((rel,n.lineno,"."*n.level+(n.module or "")))
                    continue
                base=(package[:len(package)-n.level+1] if n.level else ())+(tuple(n.module.split(".")) if n.module else ())
                children=[base+(a.name,) for a in n.names if a.name!="*" and base+(a.name,) in modules]
                candidates=[base]+children if base not in modules or parsed[modules[base]][1] else [base]
            for key in candidates:
                if key not in modules:
                    unresolved.add((rel,n.lineno,".".join(key) or "."))
                for i in range(1,len(key)+1):
                    prefix=key[:i]
                    match=modules.get(prefix)
                    if match and match!=rel and (prefix==key or parsed[match][1]):
                        edges.add((rel,match,n.lineno))
    return {"schema_version":1,
            "nodes":[dict(file=f,module=".".join(p[0]),symbols=p[2]) for f,p in sorted(parsed.items())],
            "edges":[dict(source=a,target=b,line=l) for a,b,l in sorted(edges)],
            "unresolved":[dict(file=f,line=l,module=m) for f,l,m in sorted(unresolved)],
            "diagnostics":sorted(problems,key=lambda d:d["file"])}

def impact(graph, changed):
    reverse={n["file"]:[] for n in graph["nodes"]}
    seeds=sorted(set(changed))
    if set(seeds)-reverse.keys():
        raise ValueError("one or more changed paths are not indexed; use exact root-relative paths")
    for e in graph["edges"]:
        reverse[e["target"]].append((e["source"],e["line"]))
    seen={k:(k,0,None,None) for k in seeds}
    pending=deque(seeds)
    while pending:
        dst=pending.popleft()
        seed,distance,_,_=seen[dst]
        for src,line in sorted(reverse[dst]):
            if src not in seen:
                seen[src]=(seed,distance+1,dst,line)
                pending.append(src)
    return [dict(file=f,changed=seed,distance=d,via=via,line=l,
                 test_candidate=Path(f).name.startswith("test_") or f.endswith("_test.py"))
            for f,(seed,d,via,l) in sorted(seen.items()) if d]

def main():
    parser=argparse.ArgumentParser(prog="code-nexus",description=__doc__)
    parser.add_argument("root",type=Path,help="Python import root, e.g. ./src")
    parser.add_argument("--changed",action="append",default=[],metavar="RELATIVE_FILE")
    args=parser.parse_args()
    try:
        root=args.root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError("expected a source-root directory")
        graph=index(root)
        graph["impact"]=impact(graph,args.changed)
        print(json.dumps(graph,sort_keys=True,indent=2))
    except (OSError,ValueError) as error:
        parser.exit(2,"code-nexus: "+str(error)+"\n")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
