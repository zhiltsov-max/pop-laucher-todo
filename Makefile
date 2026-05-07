PLUGIN_DIR := $(HOME)/.local/share/pop-launcher/plugins
PLUGIN_NAME := todo
SRC_DIR := $(shell pwd)
TARGET := $(PLUGIN_DIR)/$(PLUGIN_NAME)

install:
	mkdir -p $(PLUGIN_DIR)
	@if [ -d "$(TARGET)" ] && [ -z "$$(ls -A $(TARGET))" ]; then \
		rmdir $(TARGET); \
	fi
	ln -s $(SRC_DIR) $(TARGET)

uninstall:
	@if [ -L "$(TARGET)" ] && [ "$$(readlink $(TARGET))" = "$(SRC_DIR)" ]; then \
		rm $(TARGET); \
	elif [ -L "$(TARGET)" ]; then \
		echo "Error: $(TARGET) points to $$(readlink $(TARGET)), not $(SRC_DIR)" >&2; \
		exit 1; \
	elif [ -e "$(TARGET)" ]; then \
		echo "Error: $(TARGET) is not a symlink" >&2; \
		exit 1; \
	fi
