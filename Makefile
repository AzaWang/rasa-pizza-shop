all: help

help:
	@echo "🍕 Pizza Shop Rasa Chatbot - Available Commands"
	@echo ""
	@echo "Setup & Installation:"
	@echo "  make install              Install dependencies"
	@echo "  make install-rasa-pro     Install Rasa Pro (requires license)"
	@echo ""
	@echo "Development:"
	@echo "  make train                Train the model"
	@echo "  make shell                Start Rasa shell for testing"
	@echo "  make run                  Run Rasa server"
	@echo "  make action-server        Start action server"
	@echo "  make run-all              Run both Rasa and action servers"
	@echo "  make start-app            One-click start + open chat widget"
	@echo ""
	@echo "Testing:"
	@echo "  make test                 Run end-to-end tests"
	@echo "  make test-happy-paths     Run happy path tests"
	@echo "  make test-demo            Run demo script"
	@echo ""
	@echo "Docker:"
	@echo "  make docker-build         Build Docker image"
	@echo "  make docker-run           Run with Docker"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean                Remove generated files"
	@echo "  make clean-all            Remove all generated and cache files"

install:
	pip install -r requirements.txt

install-rasa-pro:
	pip install rasa-pro
	rasa pro init

train:
	rasa train

shell:
	rasa shell

run:
	rasa run -m models --enable-api --cors "*"

action-server:
	rasa run actions

run-all: 
	@echo "Starting Rasa Server..."
	rasa run -m models --enable-api --cors "*" &
	@echo "Starting Action Server..."
	rasa run actions

start-app:
	bash start_app.sh

test:
	rasa test

test-happy-paths:
	rasa test tests/happy_paths/happy_paths.yml --stories

test-demo:
	rasa test tests/demo_scripts/demo_full_workflow.yml --stories

docker-build:
	docker build -t pizza-shop-rasa .

docker-run:
	docker run -p 5005:5005 -p 5055:5055 pizza-shop-rasa

clean:
	rm -rf models/
	rm -rf .rasa/
	rm -f rasa.db

clean-all: clean
	rm -rf venv/
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

.PHONY: help install train shell run action-server run-all start-app test test-happy-paths test-demo docker-build docker-run clean clean-all install-rasa-pro
