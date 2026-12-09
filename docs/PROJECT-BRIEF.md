# Project brief, template

Fill this in per project and hand it to `team-lead`. Keep it under two pages. The agents have no
project knowledge of their own, and this file is where it comes from.

## What this project is

One paragraph. What it does, who uses it, what it must never claim.

## Stack

Languages, frameworks, database, build and test commands. Name the command that defines green.

## Where the work is tracked

The roadmap, checklist or issue tracker, and the identifier format of a task. State whether tasks
carry an acceptance criterion and where it is written.

## File ownership map

Which directories may be edited in parallel without collision. The lead uses this to decide what can
be dispatched at once.

    data layer        -> ...
    application / API -> ...
    domain modules    -> ...
    front end         -> ...

## Constraints that override the defaults

Anything an agent would otherwise get wrong: text that must stay literal, dependencies that cannot be
installed, environments that are read-only, licences that restrict redistribution.

## Current stage

Which stage of `docs/WORKFLOW.md` the project is in, and what the next decision is.
