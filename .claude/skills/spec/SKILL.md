---
name: spec
description: Work through a new project or feature with me as a product designer, then write SPEC.md before any code
argument-hint: "[what to build, plus any constraints such as stack or time]"
disable-model-invocation: true
---

What to build: $ARGUMENTS

Work with me as a product designer would: find the real problem, question my
assumptions, offer ideas, and say what to cut. Do not write application code in
this step.

1. Restate the idea in one sentence. If code already exists, read what is relevant.
2. Explore the problem with me in short rounds. Ask 2 to 4 questions, each with
   your recommended answer, then wait. Cover who it is for, what they are trying
   to get done, what they do today and where that hurts, and what success looks
   like. Follow up on vague answers. Keep going until more answers would not change
   what gets built.
3. Shape the solution. Where there is a real choice about how it should work, give
   me two options with the tradeoff and your pick. Wait.
4. Walk me through the main flow screen by screen (or command by command),
   including first use, empty, error and done states. A rough text sketch is
   enough. Wait for my changes.
5. Write SPEC.md, one page at most:
   - **Problem**: who it is for and what hurts today
   - **Goal**: one sentence
   - **Main flow**: numbered steps from the user's point of view
   - **Must have**: usually 2 to 4 items, only what the first version needs to count
     as done, each with a check that proves it works
   - **Later**: extras in priority order, started only once every must-have passes
   - **Not doing**: what we are leaving out, and why
   - **Assumptions**: what we decided without being told
   - **Open questions**: what we still don't know
   - **Stack**: the choice and a one-line reason
   - **Data model**: the main types
   - **Edge cases**: the ones that matter
   - **Slices**: ordered. Slice 1 is the thinnest end-to-end version that runs.
6. If I gave a time limit, keep the rounds short, size the slices to fit it and
   keep the last fifth for review and documentation.
7. Name the riskiest part of the plan and how slice 1 tests it.
8. Stop and wait for my approval.
