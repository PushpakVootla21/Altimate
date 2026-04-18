PYTHON ?= python3
VENV ?= .venv
VENV_PYTHON := $(VENV)/bin/python
VENV_PIP := $(VENV)/bin/pip
DBT_PROFILES_DIR ?= $(CURDIR)
UV ?= uv
UV_PYTHON ?= 3.12

export DBT_PROFILES_DIR
export PYTHONPATH := $(CURDIR)/scripts

.PHONY: setup build audit report scenario-failure scenario-success baseline clean

setup:
	@if [ ! -d $(VENV) ]; then \
		if command -v $(UV) >/dev/null 2>&1; then \
			$(UV) venv --python $(UV_PYTHON) $(VENV); \
		else \
			$(PYTHON) -m venv $(VENV); \
		fi; \
	fi
	@if [ -x $(VENV_PIP) ]; then \
		$(VENV_PIP) install --upgrade pip; \
		$(VENV_PIP) install -r requirements.txt; \
	else \
		$(UV) pip install --python $(VENV_PYTHON) -r requirements.txt; \
	fi

build:
	@$(VENV_PYTHON) scripts/build.py

audit:
	@$(VENV_PYTHON) scripts/audit.py

report:
	@$(VENV_PYTHON) scripts/report.py target/normalized_audit.json

baseline:
	@$(VENV_PYTHON) scripts/update_runtime_baseline.py

scenario-failure:
	@git apply --unsafe-paths training/failure.patch

scenario-success:
	@git apply --unsafe-paths training/success.patch

clean:
	@rm -rf target logs
