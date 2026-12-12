.PHONY: check lint test secrets

# The one command that must pass before any change is "done".
check: lint test secrets

lint:
	cd apps/api && uv run ruff check .

test:
	cd apps/api && uv run pytest -q

secrets:
	@if command -v gitleaks >/dev/null; then gitleaks detect --source . --no-banner; \
	else echo "secret scan skipped (gitleaks not installed, optional)"; fi
