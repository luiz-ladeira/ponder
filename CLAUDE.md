# Ponder: instructions for all agents

## Simplicity rule

**Golden rule: do not overengineer it.** Elegant and functional is better, as long as it meets the
requirements and security. If a simpler change meets both, make the simpler change. Reviewers report
machinery the requirement does not need as a defect.

Follow the Zen of Python:

- Beautiful is better than ugly.
- Explicit is better than implicit.
- Simple is better than complex.
- Complex is better than complicated.
- Flat is better than nested.
- Sparse is better than dense.
- Readability counts.
- Special cases aren't special enough to break the rules.
- Although practicality beats purity.
- Errors should never pass silently.
- Unless explicitly silenced.
- In the face of ambiguity, refuse the temptation to guess.
- There should be one, and preferably only one, obvious way to do it.
- Although that way may not be obvious at first unless you're Dutch.
- Now is better than never.
- Although never is often better than right now.
- If the implementation is hard to explain, it's a bad idea.
- If the implementation is easy to explain, it may be a good idea.
- Namespaces are one honking great idea, so let's do more of those!

## Agent team

The team's order of work is in `.claude/agent-team/WORKFLOW.md`. Its simplicity rule is the same as
the one above; this file is the source agents see first.
