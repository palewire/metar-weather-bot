.PHONY: install lint format format-check type-check check

# Install dependencies and the pre-commit hooks
install:
	uv sync --locked
	uv run pre-commit install

# Lint the code
lint:
	uv run ruff check

# Format the code
format:
	uv run ruff format

# Check formatting without changing files
format-check:
	uv run ruff format --check

# Check types
type-check:
	uv run ty check

# Run all non-mutating checks
check: lint format-check type-check
