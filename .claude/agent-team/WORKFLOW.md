# Order of work

The team is agnostic about what the project is, but not about the order in which a project becomes
releasable. The lead applies this sequence unless the brief overrides it.

| Stage | Question it answers | Leads |
|---|---|---|
| 1. Make the project checkable | Can anyone run the suite, the typecheck and the build from a clean checkout | `build-error-resolver`, `tdd-guide`, `pr-test-analyzer`, the language reviewer |
| 2. Close what exposure creates | What becomes reachable the moment this has a public URL | `security-reviewer`, `fastapi-reviewer`, `opensource-sanitizer` |
| 3. Make artefacts traceable | Can an output be traced back to the inputs and the code version that produced it | `code-explorer`, `data-analyst`, `rag-pipeline-reviewer` |
| 4. Withdraw what is not true | Which statements in code, interface and documentation are no longer supported | `doc-updater`, plus the relevant domain specialist |
| 5. Make it deployable | Does the serving path behave under the concurrency one real user creates | `fastapi-reviewer`, `performance-optimizer` |
| 6. Then measure | Only now, because a number produced before the above is not worth producing twice | `biostatistician`, `llm-agent-engineer` |
| 7. Then extend | Accessibility, interface and anything that widens the audience | `a11y-architect`, `frontend-ux`, `react-reviewer`, `e2e-runner` |

Stage 1 comes first for a practical reason: until the suite runs, every status in the tracker is a
claim. Stage 4 can run in parallel with any other stage, because it touches prose and constants rather
than behaviour.

## Release readiness

Before a public release the lead reports on six questions and answers none of them alone: is the code
under control, are the inputs pinned, is the evidence path honest, is the measurement stated with its
estimand, is the system fit to be used by someone else, and is every artefact traceable. The last two
need a security review and a legal sign-off from a human.
