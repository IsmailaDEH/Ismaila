# QUANTUM NEXUS — commandes usuelles
PY ?= python3
BACK = backend
FRONT = frontend

.PHONY: install install-back install-front dev back front build serve test test-back test-front e2e docker clean

install: install-back install-front

install-back:
	$(PY) -m pip install -r $(BACK)/requirements-dev.txt

install-front:
	cd $(FRONT) && npm ci

dev:            ## backend :8000 + frontend :5173 (rechargement à chaud)
	@echo "→ http://127.0.0.1:5173"
	@(cd $(BACK) && $(PY) -m uvicorn app.main:app --reload --port 8000) & \
	 (cd $(FRONT) && npx vite --port 5173); wait

back:
	cd $(BACK) && $(PY) -m uvicorn app.main:app --reload --port 8000

front:
	cd $(FRONT) && npx vite --port 5173

build:
	cd $(FRONT) && npm run build

serve: build    ## application complète servie par FastAPI sur :8000
	cd $(BACK) && $(PY) -m app --no-browser

test: test-back test-front

test-back:
	cd $(BACK) && $(PY) -m pytest -q

test-front:
	cd $(FRONT) && npx tsc -b && npx vitest run

e2e: build
	cd $(FRONT) && npx playwright test --trace off

docker:
	docker compose up --build

clean:
	rm -rf $(FRONT)/dist $(BACK)/.pytest_cache
