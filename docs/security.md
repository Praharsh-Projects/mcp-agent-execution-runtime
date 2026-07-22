# Execution Security Model

## Implemented controls

- Expressions only; statements, imports, assignments, comprehensions, lambdas,
  and attribute access are rejected before execution.
- Only named calls from a small builtin allowlist are accepted.
- Source length, AST node count, literal size, numeric magnitude, timeout, and
  output size are bounded.
- The child interpreter uses Python isolated mode and does not import site
  packages.
- The child receives a minimal environment and an empty temporary working
  directory.
- POSIX workers apply supported CPU, address-space, file-size, and open-file
  limits independently because available kernel limits vary by host.
- Session memory validates namespaces, caps entries, bounds returned context,
  and redacts common credential assignments.
- Traces store request hashes instead of raw prompts and redact sensitive
  metadata keys.
- Unified diffs and context paths are size-bounded, relative, and denied when
  they attempt parent traversal or contain binary patches.
- Repository snippets are explicitly treated as untrusted data in the model
  prompt. Provider output must be strict JSON and every issue must cite a
  provenance ID from the supplied context packet.
- Invalid or unavailable model output produces no model findings, deterministic
  analysis remains available, and every SDLC review is marked for human review.
- Model credentials are read from environment variables and never included in
  the context packet or trace.

## Threat boundary

These controls reduce capability and contain accidental or low-complexity
misuse. CPython is not a security kernel, and AST filtering plus process limits
must not be treated as sufficient isolation for arbitrary hostile tenants.

Production hardening should add:

- one container or microVM per execution;
- seccomp/AppArmor or an equivalent syscall policy;
- read-only verified images and signed provenance;
- no network by default and explicit egress allowlists;
- ephemeral per-request credentials and filesystems;
- tenant-aware quotas, cancellation, audit storage, and incident response;
- adversarial sandbox escape testing.

Production review automation should additionally add provider data-retention
controls, organization-specific repository authorization, webhook signature
verification, secret scanning before prompt construction, tenant isolation,
rate limiting, audit retention, and an explicit policy that prevents model
output from merging or deploying changes without an authorized human decision.
