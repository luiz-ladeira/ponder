# landing-archive

`LandingPage.full.tsx` is the full public landing page as it stood before the
minimal version was implemented (2026-10-26), copied byte-for-byte from
`src/components/LandingPage.tsx`.

It is kept OUTSIDE `src/` on purpose: `tsconfig.json` has `"include": ["src"]`,
so nothing here is type-checked or bundled.

Why it matters: the file was never committed to git (`git status` reported it
untracked), so this copy is the only record of that version.

It carried, beyond the current minimal page:

- a hero CTA pair (Sign in / See the coverage) and a three-figure strip driven
  by `COVERAGE` from `src/aopwikiCoverage.ts`
- the "How an assessment is produced" band with the three `STEPS` cards
- the coverage band: `CoverageDonuts`, the release note, and the
  "What Ponder is for" prose block (`.pl-say`)
- nav links for "How it works" and "Coverage", and the IntersectionObserver
  section spy that highlighted them

To restore:

    cp frontend/landing-archive/LandingPage.full.tsx \
       frontend/src/components/LandingPage.tsx

sha256 of the archived copy: ab3e8e2ff5c9b632bf2876fa111dfd90b8ec17b28ef20e3560a1b7557d3f5fc2
