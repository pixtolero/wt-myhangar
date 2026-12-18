# My Hangar - system-wide install (MIT licence).
#
#   make                      nothing to build; prints help
#   sudo make install         install under /usr/local
#   sudo make PREFIX=/usr install
#   make DESTDIR=/tmp/pkg PREFIX=/usr install    (for packagers)
#   sudo make uninstall
#   make test

NAME     = wt-myhangar
APP_ID   = io.github.wt_myhangar.MyHangar
PREFIX  ?= /usr/local
DESTDIR ?=
BINDIR   = $(DESTDIR)$(PREFIX)/bin
DATADIR  = $(DESTDIR)$(PREFIX)/share
LIBDIR   = $(DATADIR)/$(NAME)
ICONDIR  = $(DATADIR)/icons/hicolor
ICONSRC  = wt_myhangar/assets/icons/hicolor
PYTHON  ?= python3
# COMPILE=no skips the .pyc files (used by distribution packages)
COMPILE ?= yes

.PHONY: all help install uninstall test clean

all help:
	@echo "Targets: install, uninstall, test"
	@echo "Variables: PREFIX=$(PREFIX)  DESTDIR=$(DESTDIR)"
	@echo "Runtime needs: Python 3.10+, PyGObject, GTK 4.12+, libadwaita 1.5+ (see README.md)"

install:
	install -d $(LIBDIR) $(BINDIR) $(DATADIR)/applications $(DATADIR)/metainfo \
		$(ICONDIR)/scalable/apps $(ICONDIR)/symbolic/apps \
		$(DATADIR)/licenses/$(NAME)
	cp -r wt_myhangar $(LIBDIR)/
	find $(LIBDIR) -name __pycache__ -type d -prune -exec rm -rf {} +
	find $(LIBDIR) -type d -exec chmod 755 {} +
	find $(LIBDIR) -type f -exec chmod 644 {} +
	sed 's|@DATADIR@|$(PREFIX)/share/$(NAME)|' data/$(NAME).in > $(BINDIR)/$(NAME)
	chmod 755 $(BINDIR)/$(NAME)
	install -m 644 data/$(APP_ID).desktop $(DATADIR)/applications/
	install -m 644 data/$(APP_ID).metainfo.xml $(DATADIR)/metainfo/
	install -m 644 $(ICONSRC)/scalable/apps/$(APP_ID).svg $(ICONDIR)/scalable/apps/
	install -m 644 $(ICONSRC)/symbolic/apps/$(APP_ID)-symbolic.svg $(ICONDIR)/symbolic/apps/
	install -m 644 LICENSE $(DATADIR)/licenses/$(NAME)/LICENSE
	install -m 644 wt_myhangar/assets/WTACRP-LICENSE.txt $(DATADIR)/licenses/$(NAME)/WTACRP-LICENSE.txt
ifeq ($(COMPILE),yes)
	-$(PYTHON) -m compileall -q -d $(PREFIX)/share/$(NAME) $(LIBDIR) 2>/dev/null
endif
ifeq ($(DESTDIR),)
	-gtk4-update-icon-cache -q -t -f $(ICONDIR) 2>/dev/null || gtk-update-icon-cache -q -t -f $(ICONDIR) 2>/dev/null
	-update-desktop-database -q $(DATADIR)/applications 2>/dev/null
endif
	@echo "Installed. Run: $(NAME)"

uninstall:
	rm -rf $(LIBDIR) $(DATADIR)/licenses/$(NAME)
	rm -f $(BINDIR)/$(NAME) $(DATADIR)/applications/$(APP_ID).desktop \
		$(DATADIR)/metainfo/$(APP_ID).metainfo.xml \
		$(ICONDIR)/scalable/apps/$(APP_ID).svg \
		$(ICONDIR)/symbolic/apps/$(APP_ID)-symbolic.svg
ifeq ($(DESTDIR),)
	-gtk4-update-icon-cache -q -t -f $(ICONDIR) 2>/dev/null
	-update-desktop-database -q $(DATADIR)/applications 2>/dev/null
endif

test:
	PYTHONPATH=. $(PYTHON) -m unittest

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
