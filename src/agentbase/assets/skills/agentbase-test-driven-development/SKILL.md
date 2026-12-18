---
name: agentbase-test-driven-development
description: Drive a feature or bug fix with a failing behavior test and a minimal implementation. Use when changing a testable contract or adding a regression case.
---

Choose one observable acceptance criterion. Identify the smallest input that
distinguishes the requested behavior from the current behavior. Use the
project's existing public entry point and test harness. Confirm permissions for
the test file, implementation and side effects separately. Read-only workers
return a proposed case. A test-only owner hands the reproduction to the Orchestrator.

1. **Red.** Write one test. Predict the assertion that should fail, run it
   and inspect the actual failure. A setup error or zero collected tests
   proves nothing about the behavior. If the test already passes, check
   the assumption and whether the test reaches the affected branch. Preserve
   existing implementation and user edits. Report an unobserved red phase honestly.
2. **Green.** Change only what the contract requires within your scope. Rerun
   the same case without weakening its assertions. For a boundary condition,
   include the nearest input that should still work.
3. **Refactor.** Simplify local duplication only if useful. Rerun after the
   final edit, then run the relevant broader checks permitted by the task.
   Report remaining failures and checks you could not run.

For example, when the third reservation must wait at a capacity of two, assert
that two reservations succeed, the third waits and releasing one permits the
waiting reservation. An assertion on a mocked counter misses the user outcome.

For a coordinated task, record the initial failure and subsequent success in
the final check's `outcome` with a concise reproduction. Give every unresolved
failure its own `failed` entry. The Orchestrator owns task transitions.
