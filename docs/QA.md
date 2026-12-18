# Verification and roadmap
Version 0.1.0 is an early usable local CLI. On Linux / CPython 3.12.16, six unit and CLI checks covered line evidence, relative imports, import shadowing, reverse impact with a cycle, malformed input, symlink skips, external imports, and invalid changes. The saved synthetic example returned two impacted files with an explicit next hop for the test. No performance superiority, security certification, MCP transport, or host SDK compatibility is claimed.
 
Independent review caught a false positive where a regular module spanned a namespace directory. The regression fixture now requires an explicit refusal instead of a false match. Remaining limits: partial scan diagnostics, lexical test discovery, no dynamic imports, and no hardened handling of concurrent source-tree mutations.
 
Next milestones: test stable MCP SDK stdio transport for a fixed read-only root; add a reproducible incremental index benchmark; build DARWIN as a separate measured comparator, then VERITAS receipt verification. Do not call Git history current without re-indexing.

## 0.2 development branch
- Six legacy CLI tests and five official SDK stdio tests passed on Linux/Python 3.12. Both tools were discovered and called; invalid key, empty/oversized list, and extra fields inside the request were rejected; source text and absolute paths were excluded from results. Legacy handshake and the 100-result cap also passed. Removing and adding source files after discovery did not alter the snapshot.
- Read-only hints do not create an OS sandbox. Only use explicitly approved source roots. The local adapter does not accept a path argument for any tool invocation and does not refresh its index without a restart.
- Fixed obsolete license metadata using SPDX and `license-files`; requires setuptools 77.0.3+ for builds. The tagged 0.1.0 release remains intact. No remote MCP, package registry distribution or third-party client compatibility is claimed.
