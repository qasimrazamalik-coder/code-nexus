# CODE NEXUS
**Which Python modules or test files might be affected by this change?** Follow static import edges with source-file and line evidence, without executing the project.

## Quick start
From this checkout on Python 3.10 or newer:
```sh
python -m code_nexus examples --changed sample/db.py
python -m unittest discover -s tests -v
```
Optional installation: `python -m pip install .`, then replace `python -m code_nexus` with `code-nexus`. No runtime dependencies.

## Output and behavior
Choose one Python import root, for example `src`. The JSON output contains top-level class/function definitions, local import edges, unresolved import names, parse and access diagnostics, and a shortest reverse-import path per impacted file. Each impact record gives its next hop, source line, distance and originating changed file. Test filenames are candidates, not proof of test coverage. Exit 2 means bad arguments, a limit, or an invalid root; successful JSON can contain incomplete coverage and diagnostics.

**Does it execute code?** No. The CLI uses the standard-library AST parser. It skips symlinks and common generated folders, reads at most 1 MiB per source file, caps parsed source at 128 MiB and stops above 10,000 candidates. Use a stationary, authorized checkout; this is not a sandbox for a filesystem undergoing concurrent hostile changes. JSON may contain internal module and symbol names, so review before sharing.

**Is it a call graph?** No. Conditional imports are possible edges; dynamic imports, runtime search-path changes, and multi-root resolution are out of scope. Cycles do not hang reverse traversal; a cycle inventory is not emitted.

See [verification and roadmap](docs/QA.md) and the [Agent Skill](skills/code-nexus/SKILL.md). No MCP, hosted service, registry publication or certified cross-client compatibility in this release.
