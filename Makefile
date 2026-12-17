.PHONY: deploy requirements configure-tests bruno-sync

ALL_SERVICES = bridge city_pass construction_work news contact image modules notification waste survey

ifdef SERVICE_NAME
export SERVICE_NAME_HYPHEN=$(subst _,-,$(SERVICE_NAME))
else
export SERVICE_NAME=core
endif

ifdef TARGET_MIGRATION
export TARGET_MIGRATION_APP=$(SERVICE_NAME)
endif

API_AUTH_TOKENS ?= insecure-token

TEST_TARGETS := run-test coverage test
TEST_SELECTION := $(filter-out $(TEST_TARGETS),$(MAKECMDGOALS))

ifeq ($(filter $(TEST_TARGETS),$(firstword $(MAKECMDGOALS))),$(firstword $(MAKECMDGOALS)))
$(foreach target,$(TEST_SELECTION),$(eval $(target):;@:))
endif

dc = SERVICE_NAME=${SERVICE_NAME} docker compose
run = $(dc) run --rm
# Pre-commit/git hooks run without an interactive terminal, so lint must disable TTY allocation.
lint = $(dc) run --rm -T lint
manage = $(run) dev python manage.py

help:
    # Show this help.
	@fgrep -h "##" $(MAKEFILE_LIST) | fgrep -v fgrep | sed -e 's/\\$$//' | sed -e 's/##//'

lock-packages:
    # Update uv.lock file and overwrite timestamp
	$(lint) uv lock --upgrade  --exclude-newer "1 week"
	@timestamp=$$(date -u +"%Y-%m-%dT%H:%M:%SZ"); \
	sed -i '/^# Generated:/d' uv.lock; \
	sed -i "1s/^/# Generated: $${timestamp}\n/" uv.lock; \

pip-freeze:
    # Run pip-freeze for human readable requirements.txt
	$(lint) uv export --format requirements-txt --no-hashes --no-annotate > requirements.txt
	@timestamp=$$(date -u +"%Y-%m-%dT%H:%M:%SZ"); \
	sed -i "1s/^/# Generated: $${timestamp}\n/" requirements.txt;

requirements: lock-packages pip-freeze
    # Update dependencies and generate requirements.txt

### MAKEFILE TARGETS THAT CAN LOOP THROUGH ALL SERVICES ###
# Interprets code 5 (no tests found) as 0 (success)
define dc_for_all
	@if [ "$(SERVICE_NAME)" = "core" ]; then \
	  for s in $(ALL_SERVICES); do \
		SERVICE_NAME=$$s docker compose $(1);  \
	    status=$$?; if [ $$status -ne 0 ] && [ $$status -ne 5 ]; then exit $$status; fi; \
	  done; \
	else \
	  s=$$SERVICE_NAME; \
	  SERVICE_NAME=$$s docker compose $(1);  \
      status=$$?; if [ $$status -ne 0 ] && [ $$status -ne 5 ]; then exit $$status; fi; \
	fi
endef

lintfix:
	# Execute lint fixes
	$(lint) ruff format /app/
	$(lint) ruff check /app/ --no-show-fixes --fix

lint:
	# Execute lint checks
	$(lint) ruff format /app/ --check
	$(lint) ruff check /app/ --no-show-fixes

run-test:
	# Run tests
	$(call dc_for_all,run test $(TEST_SELECTION))

coverage:
	# Run pytest coverage
	$(call dc_for_all,run --rm test sh -c "coverage run -m pytest $(if $(TEST_SELECTION),$(TEST_SELECTION),$$s core) && coverage report")

test: coverage lint
	# Run tests (via coverage), coverage and lint checks

build:
	# Build Docker images
	$(call dc_for_all,build)

push:
    # Push images to repository
	$(call dc_for_all,push)

clean:
    # Stop Docker container and remove orphans
	$(call dc_for_all,down -v --remove-orphans)

openapi-diff:
	@if [ "$(SERVICE_NAME)" = "core" ]; then \
	  for s in $(ALL_SERVICES); do \
		SERVICE_NAME_HYPHEN=$$(printf '%s\n' "$$s" | tr '_' '-'); \
		SERVICE_NAME=$$s docker compose run --rm lint python manage.py spectacular --file /app/$$s/openapi-schema.yaml;\
		SERVICE_NAME=$$s docker compose run --rm openapi-diff https://test.app.amsterdam.nl/$${SERVICE_NAME_HYPHEN}/api/v1/openapi/ /specs/openapi-schema.yaml --fail-on-incompatible || exit $$?; \
	  done; \
	else \
        SERVICE_NAME=$$SERVICE_NAME docker compose run --rm lint python manage.py spectacular --file /app/$$SERVICE_NAME/openapi-schema.yaml;\
        SERVICE_NAME=$$SERVICE_NAME docker compose run --rm openapi-diff https://test.app.amsterdam.nl/$${SERVICE_NAME_HYPHEN}/api/v1/openapi/ /specs/openapi-schema.yaml --fail-on-incompatible || exit $$?; \
	fi

prepare-for-pr: requirements lintfix test openapi-diff
    # Prepare for PR

### SINGLE SERVICE COMMANDS ###
check-service:
	# Check if SERVICE_NAME is set in environment variables
	@if [ "$(SERVICE_NAME)" = "core" ]; then \
		echo "ERROR: SERVICE_NAME is not set"; \
		exit 1; \
	fi

configure-tests: check-service migrate
	# Switch VS Code test discovery and debug config to the selected service
	@SERVICE_NAME="$(SERVICE_NAME)" ALL_SERVICES="$(ALL_SERVICES)" bash deploy/configure-tests.sh

run_etl: check-service
	# Django command for the construction_work service
	$(manage) runetl

send_waste_notifications: check-service
	# Django command for the Waste service
	$(manage) sendwastenotifications

send_mijnamsterdam_notifications: check-service
	# Django command for the MijnAmsterdam service
	$(manage) sendmijnamsterdamnotifications

survey_mock_data: check-service
	# Load mock data for the survey service
	$(manage) surveymockdata

survey_clean_email: check-service
	# Clean email addresses from survey answers
	$(manage) cleanupemailaddresses

news_run_etl: check-service
	# Load mock data for the survey service
	$(manage) runnewsetl

update_waste_devices: check-service
	# Update waste devices
	$(manage) updatewastedevices

spectacular: check-service
    # Generate OpenAPI schema
	$(manage) spectacular --file /app/${SERVICE_NAME}/openapi-schema.yaml

makemigrations: check-service
    # Run Django migrations on database
	$(manage) makemigrations

migrations: makemigrations lintfix

migrate: check-service
    # Run Django migrations on database
    # Use the "TARGET_MIGRATION" (e.g. 0015) only for rolling back migrations
	$(manage) migrate $(TARGET_MIGRATION_APP) $(TARGET_MIGRATION)

settings: check-service
    # Show Django settings for local
	$(manage) diffsettings

dev: check-service
    # Start Django app with runserver
	$(run) --service-ports dev

dev-rebuild: build dev
	# Rebuild Docker image and start Django app with runserver

app: check-service
    # Start Django app with UWsgi
	$(dc) up app

shell: check-service
    # Start Django shell
	$(manage) shell

superuser:
	# Create a superuser for the Django app
	$(manage) createsuperuser --username jeroen --email app@amsterdam.nl

bruno-sync: spectacular
	# Merge schema changes into maintained collections without replacing local values.
	@case "$(SERVICE_NAME)" in \
		bridge) collection_name="Bridge API" ;; \
		city_pass) collection_name="City Pass API" ;; \
		construction_work) collection_name="Construction Work API" ;; \
		news) collection_name="News API" ;; \
		contact) collection_name="Contact API" ;; \
		image) collection_name="Image API" ;; \
		modules) collection_name="Modules API" ;; \
		notification) collection_name="Notifications API" ;; \
		waste) collection_name="Waste API" ;; \
		survey) collection_name="Vragenlijsten API" ;; \
		*) echo "ERROR: Unsupported SERVICE_NAME: $(SERVICE_NAME)"; exit 1 ;; \
	esac; \
	temp_dir=$$(mktemp -d) || exit $$?; \
	trap 'rm -rf -- "$$temp_dir"' EXIT; \
	bru import openapi -s "$(SERVICE_NAME)/openapi-schema.yaml" -o "$$temp_dir" -n "$$collection_name" --collection-format opencollection && \
	$(run) -T --no-deps --user "$$(id -u):$$(id -g)" \
		-v "$$temp_dir:/bruno-generated:ro" \
		-v "$(CURDIR)/.bruno-workspace:/bruno-workspace" \
		lint python -m core.utils.bruno_sync \
		"/bruno-generated/$$collection_name" "/bruno-workspace/collections/$$collection_name"
