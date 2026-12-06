##
## EPITECH PROJECT, 2026
## unisup
## File description:
## Makefile for building the UniSup C search engine shared library and tests.
##

CC = gcc
CFLAGS = -O2 -Wall -Wextra -Werror -std=c11
BUILD_DIR = ../build
LIB_NAME = $(BUILD_DIR)/libunisup_search.so
TEST_BIN = $(BUILD_DIR)/test_search

all: $(LIB_NAME)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(LIB_NAME): search_engine.c search_engine.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) -fPIC -shared search_engine.c -o $(LIB_NAME) -lm

$(TEST_BIN): test_search.c search_engine.c search_engine.h | $(BUILD_DIR)
	$(CC) $(CFLAGS) test_search.c search_engine.c -o $(TEST_BIN) -lm

test: $(TEST_BIN)
	$(TEST_BIN)

clean:
	rm -f $(LIB_NAME) $(TEST_BIN)

.PHONY: all test clean

