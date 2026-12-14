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

.PHONY: eval eval-offline reference-consistency reference-consistency-check \
	campaign-cost check-thresholds
