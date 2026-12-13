IMAGE ?= debian-13
DOCKER_IMG := oib-builder

.PHONY: test lint docker-build build plan
test:
	.venv/bin/pytest -q
lint:
	.venv/bin/ruff check .
plan:
	.venv/bin/oib plan $(IMAGE)
docker-build:
	docker build -f docker/Dockerfile -t $(DOCKER_IMG) .
# Run the build in the Linux container. --device /dev/kvm is used if present on the host.
build: docker-build
	docker run --rm $$([ -e /dev/kvm ] && echo --device /dev/kvm) \
	  -v "$(CURDIR)":/repo $(DOCKER_IMG) build $(IMAGE)
