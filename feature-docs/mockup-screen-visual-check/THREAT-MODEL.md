# Threat Model: mockup-screen-visual-check

## Verdict
threats-identified

## Rationale
Inspected: SPEC.md, the verify phase of the develop skill, and the scripts that render the mockups and run the connected device tests. The tier is `reduced`. The domain `input-handling` of task0002 sets the analysis depth.

The approved commands, the command approval and the choice of the emulator do not change, so they give no new boundary. The new crossing is the content of the images and of the comparison items, which a language model reads and which decides a verify result.

## Trust Boundaries

### TB-1: Mockups, screen images and comparison items to the comparison subagent
Crossing: text shown in a mockup or a screen, and the text of VERIFICATION.md, go into the prompt of the subagent; its answer goes back into the judgment of the verify phase
Supplied by: the author of the task description or of the cloned repository from which the mockups and the plan were made
Boundary files: `em-workflow/skills/develop/SKILL.md`
Depth: deep (input-handling)

| STRIDE category | Threat | Mitigation ID | Mitigation | Implemented by | Verified by |
|---|---|---|---|---|---|
| Tampering | Text in an image or an item makes the subagent call a difference allowed, so that an item passes that has to fail (FR4, FR5) | TM-1 | The subagent is read-only and treats all of it as data. The orchestrator accepts an allowed difference only when VERIFICATION.md lists it for that item, and fails the item otherwise | task0002 AC-4 | VERIFICATION.md, TM-1 |
