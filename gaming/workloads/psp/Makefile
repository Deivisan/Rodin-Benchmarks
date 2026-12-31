TARGET = rodin-ge-v1
OBJS = main.o
CFLAGS = -O2 -Wall -Wextra
LIBS = -lpspgu -lpspdisplay
EXTRA_TARGETS = EBOOT.PBP
PSP_EBOOT_TITLE = Rodin GE v1

PSPSDK := $(shell psp-config --pspsdk-path)
include $(PSPSDK)/lib/build.mak
