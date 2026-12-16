dev:
	./start.sh

dev-backend:
	.venv/bin/python -m uvicorn backend.api.app:app --reload --port 8010

dev-frontend:
	cd frontend && npm run dev

test:
	.venv/bin/python -m pytest tests/unit tests/eval -q

typecheck:
	cd frontend && npm run typecheck

ci: typecheck test

# ── measurement (Phase 6) ─────────────────────────────────────────────────────
#
# Four targets, three of which run offline. `eval` is the only one that needs a
# provider key, and it refuses to start without one rather than degrading to a
# stub: a stub's agreement is not a measurement.

ARM_A ?=
ARM_B ?=
K ?= 5

eval:
	@test -n "$(ARM_A)" -a -n "$(ARM_B)" || \
	  (echo "usage: make eval ARM_A=<prompt_bundle_sha> ARM_B=<prompt_bundle_sha>"; exit 2)
	python scripts/eval_harness.py --arm-a $(ARM_A) --arm-b $(ARM_B) --k $(K) \
	  --rater live --out eval_report.json

eval-offline:
	@test -n "$(ARM_A)" -a -n "$(ARM_B)" || \
	  (echo "usage: make eval-offline ARM_A=<sha> ARM_B=<sha>"; exit 2)
	python scripts/eval_harness.py --arm-a $(ARM_A) --arm-b $(ARM_B) --k $(K) \
	  --out eval_report.json

reference-consistency:
	python scripts/reference_consistency.py \
	  --out docs/benchmark/reference_consistency.json

reference-consistency-check:
	python scripts/reference_consistency.py \
	  --out docs/benchmark/reference_consistency.json --check

campaign-cost:
	python scripts/rating_campaign.py --out /dev/null --arm baseline

check-thresholds:
	@test -n "$(MEASUREMENT)" || \
	  (echo "usage: make check-thresholds MEASUREMENT=<campaign.json> [ARM=baseline]"; exit 2)
	python scripts/check_thresholds.py --measurement $(MEASUREMENT) \
	  --arm $(or $(ARM),replacement)

# ── Methods2AOP seed data (NM-05) ─────────────────────────────────────
#
# The three TSVs under docs/data/methods2aop/ are a format conversion of one
# pinned Zenodo record (doi:10.5281/zenodo.18400991, CC BY 4.0) and their
# sha256 digests are pinned in MANIFEST.json beside them. Two targets, because
# the two things you want to do with them have very different costs:
#
#   seed-verify  is OFFLINE and takes milliseconds. It only asks whether the
#                files on disk still match the pinned digests, which is the
#                check backend/catalogue/seed_methods2aop.seed() makes before it
#                will load anything. Run it after a merge, a rebase or any
#                suspicion that a TSV was hand-edited.
#   seed-refresh re-derives the TSVs from the workbook and needs the workbook,
#                which is deliberately NOT committed (see the converter's
#                docstring). Pass the path you downloaded it to. It converts
#                into a temporary directory and refuses to replace the
#                committed files unless the upstream sha256 and all three
#                derived digests match; --allow-new-upstream is how you take a
#                genuinely new version of the record.
#
# Neither target writes to a database. Seeding itself has no make target on
# purpose: it writes rows into whichever store it is given, and that is an
# explicit decision for the operator, not a side effect of a build command.

XLSX ?=

seed-verify:
	@.venv/bin/python -c "import sys; from backend.catalogue import seed_methods2aop as s; r = s.verify_digests(); [print(('ok   ' if ok else 'FAIL ') + name) for name, ok in sorted(r.items())]; sys.exit(0 if all(r.values()) else 1)"

seed-refresh:
	@test -n "$(XLSX)" || \
	  (echo "usage: make seed-refresh XLSX=<path to Methods2AOP_SUPPLEMENTAL_v2.xlsx>"; \
	   echo "       the workbook is not committed; fetch it from doi:10.5281/zenodo.18400991"; \
	   exit 2)
	.venv/bin/python scripts/convert_methods2aop_seed.py $(XLSX) $(CONVERT_FLAGS)

.PHONY: eval eval-offline reference-consistency reference-consistency-check \
	campaign-cost check-thresholds seed-verify seed-refresh
