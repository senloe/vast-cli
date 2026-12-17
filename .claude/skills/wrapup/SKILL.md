---
name: wrapup
description: Review finished work against SPEC.md and update the README
disable-model-invocation: true
---

No new features in this step.

1. Run `./check.sh` and show the result.
2. Use a subagent to review the code against SPEC.md. It should confirm each "Must
   have" is implemented and tested, then look for bugs, unhandled edge cases and
   security problems. Skip style.
3. List the findings by severity. Recommend which to fix now and which to write down
   instead. Wait for me to choose, then fix only those.
4. Replace README.md with a short one for this project:
   - What it does, how to run it, how to test it
   - Key decisions and the tradeoff behind each
   - Known limitations, including anything stubbed
   - Next steps
5. Run `./check.sh` again, show me the diff, and commit once I approve.
