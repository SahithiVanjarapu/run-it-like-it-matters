.DEFAULT_GOAL := help
.PHONY: help up down logs health test crash-test kind-up kind-rollout kind-down

help: ## List targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

up: ## Build and start the service, wait until it's healthy
	docker compose up -d --build
	@scripts/wait-healthy.sh 60
	@curl -fsS http://127.0.0.1:8080/healthz && echo

down: ## Stop and remove it
	docker compose down

logs: ## Follow the logs
	docker compose logs -f app

health: ## Show the health status Docker sees, and call /healthz
	@docker inspect -f 'docker says: {{.State.Health.Status}} (restarts: {{.RestartCount}})' $$(docker compose ps -q app)
	@curl -fsS http://127.0.0.1:8080/healthz && echo

test: ## Run the unit/integration tests (no Docker needed)
	python3 -m unittest discover -s tests -v

crash-test: ## Crash the running service and check it comes back by itself
	scripts/crash-test.sh

# ---- Stretch: Kubernetes on kind -------------------------------------------
kind-up: ## Stretch: create a kind cluster and deploy v1
	scripts/kind-up.sh

kind-rollout: ## Stretch: roll v1 -> v2 under load and count failed requests
	scripts/kind-rollout.sh

kind-down: ## Stretch: delete the kind cluster
	kind delete cluster --name greet
