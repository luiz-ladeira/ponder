dev:
	./start.sh

dev-backend:
	.venv/bin/python -m uvicorn backend.api.app:app --reload --port 8010

dev-frontend:
	cd frontend && npm run dev

test:
	.venv/bin/python -m pytest tests/unit -q

typecheck:
	cd frontend && npm run typecheck

ci: typecheck test
