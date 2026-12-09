# design

Design prototypes and brand assets. Nothing here is imported by the running app.

| Folder | Contents | How to regenerate |
|---|---|---|
| `coverage-donuts/` | `build_donuts.py` and its output `ponder_gap_donuts.html` (AOP-Wiki coverage donuts). | `python design/coverage-donuts/build_donuts.py`. It reads the census CSVs from `docs/data/` and writes next to itself. Copy the generated `aopwikiCoverage.ts` to `frontend/src/` by hand after review. |
| `landing-mocks/` | Landing-page mock generators (`build_mock.py`, `build_mock_aop.py`, `ponder_mark.py`) and their HTML outputs. | Run from a folder that contains `logos/` (for example `frontend/public/`). The scripts read `logos/*.png` from the working directory and write the HTML there. These mocks are frozen artefacts: the live landing page is `frontend/src/components/LandingPage.tsx`. |
| `brand/favicon/` | Source favicon set, including the legacy mark. | The deployed copies are in `frontend/public/`. |
