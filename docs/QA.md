# Verification and roadmap
Version 0.1.0 is an early usable local CLI. On Linux / CPython 3.12.16, six unit and CLI checks covered line evidence, relative imports, import shadowing, reverse impact with a cycle, malformed input, symlink skips, external imports, and invalid changes. The saved synthetic example returned two impacted files with an explicit next hop for the test. No performance superiority, security certification, MCP transport, or host SDK compatibility is claimed.
 
Independent review caught a false positive where a regular module spanned a namespace directory. The regression fixture now requires an explicit refusal instead of a false match. Remaining limits: partial scan diagnostics, lexical test discovery, no dynamic imports, and no hardened handling of concurrent source-tree mutations.
 
Next milestones: test stable MCP SDK stdio transport for a fixed read-only root; add a reproducible incremental index benchmark; build DARWIN as a separate measured comparator, then VERITAS receipt verification. Do not call Git history current without re-indexing.
