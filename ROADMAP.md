# ToolCase roadmap

The current hardening release prioritizes independent security evidence,
cross-platform reliability and reviewable automation. The following additions
remain separate deliverables because each needs its own threat model, packaging
and integration tests:

1. VS Code extension: live diagnostics, one-click RSI review and dashboard view.
2. Local web application: authenticated loopback-only API with streamed output.
3. Native language adapters: `go vet`/`staticcheck`, `cargo clippy`, and
   `cppcheck`/`clang-tidy` with normalized SARIF.
4. Service integrations: opt-in Slack/Teams notifications and Jira/Linear issue
   creation with secret redaction and retry controls.
5. Agent adapters: documented Cursor, Continue.dev and Aider command contracts.
6. Benchmark suite: runtime, peak memory and before/after quality measurements.

No item should be marked complete until it has Windows/Linux CI coverage,
non-interactive behavior, structured output and security review.
