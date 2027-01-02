.PHONY: all test clean compose-up compose-test compose-down

all:
	$(MAKE) -C os-core all

test:
	$(MAKE) -C os-core test

clean:
	$(MAKE) -C os-core clean

compose-up:
	docker compose up --build --wait -d

compose-test:
	docker compose --profile test run --rm core-tests
	docker compose --profile test run --rm api-tests

compose-down:
	docker compose down
