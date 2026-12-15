.PHONY: all test clean

all:
	$(MAKE) -C os-core all

test:
	$(MAKE) -C os-core test

clean:
	$(MAKE) -C os-core clean
