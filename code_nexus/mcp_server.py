"""Local stdio tools over one operator-selected, startup-only Python index."""
import argparse
from pathlib import Path
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, StrictStr
from .__main__ import index, impact

SourceKey = Annotated[StrictStr, Field(min_length=1,max_length=240)]
Changed = Annotated[list[SourceKey], Field(min_length=1,max_length=16)]
class ImpactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    changed: Changed

class Summary(BaseModel):
    files: int
    edges: int
    diagnostics: int
    unresolved: int
    freshness: str

class Row(BaseModel):
    file: str
    changed: str
    distance: int
    via: str
    line: int
    test_candidate: bool

class Result(BaseModel):
    total: int
    truncated: bool
    rows: list[Row]
    freshness: str
    incomplete: bool

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

def safe_key(key):
    return (0<len(key)<=240 and "\\" not in key and not key.startswith("/")
            and all(p not in ("",".","..") for p in key.split("/"))
            and all(c.isprintable() for c in key))

def server_for(root):
    graph=index(root)
    paths={n["file"] for n in graph["nodes"]}
    if any(not safe_key(p) for p in paths):
        raise ValueError("snapshot contains filenames outside the MCP output policy")
    server=MCPServer("code-nexus")

    @server.tool(annotations=READ_ONLY)
    def snapshot_summary() -> Summary:
        """Summarize the startup scan. It does not refresh until the server restarts."""
        return Summary(files=len(paths),edges=len(graph["edges"]),
                diagnostics=len(graph["diagnostics"]),unresolved=len(graph["unresolved"]),
                freshness="startup_snapshot")

    @server.tool(annotations=READ_ONLY)
    def changed_file_impact(request:ImpactRequest) -> Result:
        """Return up to 100 impacted paths and import lines for exact indexed file keys."""
        changed=request.changed
        if any(p not in paths for p in changed):
            raise ToolError("Use exact indexed root-relative Python paths.")
        rows=impact(graph,changed)
        return Result(total=len(rows),truncated=len(rows)>100,rows=[Row(**r) for r in rows[:100]],
                freshness="startup_snapshot",incomplete=bool(graph["diagnostics"] or graph["unresolved"]))

    return server

def main():
    p=argparse.ArgumentParser(prog="code-nexus-mcp")
    p.add_argument("--root",type=Path,required=True)
    args=p.parse_args()
    try:
        path=args.root.resolve(strict=True)
        if not path.is_dir():
            raise ValueError("expected a source directory")
        server=server_for(path)
    except (OSError,ValueError):
        p.exit(2,"code-nexus-mcp: could not build the approved startup snapshot\n")
    server.run(transport="stdio")

if __name__=="__main__":
    main()
