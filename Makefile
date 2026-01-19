.PHONY: help install test run docker-up docker-down clean

help:
	@echo "Available commands:"
	@echo "  make install     - Install dependencies"
	@echo "  make test       - Run tests"
	@echo "  make run         - Run backend API"
	@echo "  make docker-up   - Start all services with Docker"
	@echo "  make docker-down - Stop all services"
	@echo "  make clean       - Clean temporary files"

install:
	cd backend && pip install -r requirements.txt
	cd frontend && npm install

test:
	pytest tests/ -v

run:
	cd backend/api && python main.py

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

clean:
	find . -type d -name __pycache__ -exec rm -r {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -r {} +
	find . -type d -name ".mypy_cache" -exec rm -r {} +
