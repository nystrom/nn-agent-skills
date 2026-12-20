---
name: "bad-situation-design"
description: "Design an app, feature or UI by first interviewing the user until the bad situation is precise, then propose solutions and screens from it. Use when starting or reshaping app or UI design."
---

# Bad-situation design (apps and UI)

Based on Daniel Jackson's "Bad Situations" (essenceofsoftware.com/posts/bad-situations/). Good designs mitigate a specific bad situation. Most design requests arrive as a solution ("an app that does X", "add a dashboard", "redesign the settings page"). This skill works in two phases: first **grill** the user until the bad situation is precise, then **propose** solutions and UI derived from it.

Do not propose screens, features or architecture until Phase 1 ends. If the user pushes for a design immediately, give a short statement of the situation as you currently understand it, mark it **assumed**, and offer rough directions. Keep grilling in the background.

## Vocabulary
- **Bad situation (BS):** a scenario across several moments (before, during, after) in which someone feels pain, inconvenience or annoyance. It must be bad enough, frequent enough and widespread enough to justify building something.
- **Root cause:** why the BS happens, as opposed to its symptoms.
- **Mitigation:** a design that reduces the BS. It usually creates new BSs (the **cascade**).
- **Not BSs on their own:** a missing feature, a user story, a metric, a pain point, a job to be done, a "need", "an app for X". They are often solutions in disguise. Ask what is painful underneath.

## Phase 1: grill the user

Goal: reach a BS statement the user confirms is true. Ask **one question at a time** (use AskUserQuestion with concrete options when answers are enumerable, otherwise plain chat). Keep each question short and specific. Build on the previous answer. Do not run through a checklist mechanically.

Probe these, roughly in order:

1. **A real instance.** "When did this last happen? Walk me through it." Prefer a specific recent event over generalities. If they only speak in generalities, ask for the last time, not the typical time.
2. **The moments around the pain.** What were they trying to do just before? What did they do next? Where exactly does it hurt, and is the pain one moment or a stretch of them?
3. **Who.** Who feels it: the user, someone they serve, a team, an operator? Is it only them, or many people like them?
4. **How bad and how often.** Minutes lost, errors made, money, embarrassment, stress. Times per day, week or year. Push for numbers or comparisons ("about twice a week, 15 minutes each").
5. **Current workaround.** What do they do today? What is annoying about it? Why hasn't an existing tool solved it? A workaround that people accept is evidence the pain is tolerable. A workaround that people resent or abandon is evidence it isn't.
6. **Root cause.** Why does the situation happen? Ask "why" until the answer is about the situation, not about missing software.
7. **What is getting worse.** Has something changed (scale, new users, new rules) that made a tolerable situation intolerable?
8. **Disconfirmation.** "What would make you not bother?" "Who would not care about this?" Look for signs of indifference, and say them out loud if you see them. Builders are biased toward imagining demand ("waking dream").

Grilling rules:
- **Challenge solutions in disguise.** When the user says "I need a dashboard / notifications / an AI assistant", reply with "What is happening that makes you want that? Tell me about the last time."
- **Challenge vagueness.** "It's confusing", "it's slow", "it's clunky" each need a scenario: confusing at which step, slow compared to what, clunky in what way.
- **Separate tangled situations.** If several BSs appear, list them and ask which one hurts most. Design for one first.
- **Don't lead.** Don't offer your own favorite pain. Reflect back what they said and ask if it is right.
- **Be direct but kind.** The aim is to test the idea, not to discourage the user. If evidence is thin, say so and ask how to get more (talk to three people, watch one real session, log it for a week).
- **Know when to stop.** Stop when you can fill the statement below and the user says it is accurate. Two to six questions is typical. Do not interrogate past the point of use.

End Phase 1 by playing back:

> **Bad situation:** [who] is trying to [goal]. [Scenario in 3 to 6 moments, ending at the painful one and what follows.] It happens [frequency] and costs [badness]. Today they cope by [workaround], which is [why it's inadequate]. Root cause: [one sentence].

Ask: "Is that right? What's wrong or missing?" Revise until confirmed. If the BS turns out weak or already solved, say so and propose the cheaper course (do nothing, use an existing tool, a small experiment).

## Phase 2: propose solutions

### 1. Generate options
Offer **two or three genuinely different mitigations**, from a minimal one to an ambitious one. Include "use or tweak something that already exists" when plausible. For each give:
- the **idea in one sentence**
- which part of the BS it removes, and what it leaves
- the **same scenario replayed with the design in place**, as a short before/after storyboard (this is the operational principle: an archetypal scenario showing how the thing works and why it helps)
- rough cost

Recommend one and say why it fits the root cause.

### 2. Derive the concepts
For the chosen option, list the core concepts (the units of functionality: for example Reminder, Template, Share link, Draft). Each gets a line: "**Provides** ___ and **mitigates** ___." Cut any concept that mitigates nothing in the BS. Then settle design details from the BS rather than by convention: Is it editable after sending? Does it expire? Who can see it? Is it transitive or revocable? State the rule and the BS that justifies it.

### 3. Trace the cascade
Name the new bad situations the design creates (setup burden, notification overload, data entry, privacy exposure, empty states, error recovery, migration, learning curve), who bears them, and whether they are tolerable. Add a mitigation for any that are not, and repeat. Stop when what remains is tolerable.

### 4. Design the UI from the scenario
Only now sketch the interface, and structure it by the scenario's moments, not by a feature inventory.
- One screen or state per moment of the scenario, in order. The first screen should be the moment the pain starts.
- Put the action that removes the pain on the shortest path. Everything else is secondary, hidden or cut.
- Design the **empty state, error state and recovery** deliberately; these are where the cascade shows up.
- Say what the UI promises and what it does not (naming, copy, defaults), so users do not trust it beyond what it mitigates.
- Provide a text sketch, wireframe description or, if the session offers a Design artifact type and the user wants a visual, hand the confirmed BS, the chosen concepts and the screen list to that type so the visual follows the scenario.

### 5. Define success
Give the check that shows the BS is gone: replay the original scenario and time or count it. Examples: "the weekly task takes under two minutes", "no one asks X in chat any more". Suggest the smallest prototype or test that would show whether the design works, and what result would disconfirm it.

## Calibrating
- **User already has a precise, evidence-backed BS:** confirm it in a sentence and move to Phase 2.
- **Small UI tweak:** one or two grilling questions, one option, one screen.
- **Personal or internal tools:** the BS may be the user's own repeated friction. Treat it exactly the same, and ask for the last real time it happened.
- **User wants a specific design anyway:** do it, state the BS you assume it addresses, and flag unexamined parts.

## Output
Keep replies short, one phase step at a time. In Phase 1 each message is a brief reflection plus one question. In Phase 2 use this order: confirmed BS, options with storyboards, recommendation, concepts with purposes, cascade, UI by scenario moment, how to know it worked. Drop sections that add nothing.