PREFIX ?= /usr
DESTDIR ?=

all:
	@true

install:
	install -Dm755 bin/mouse-jiggler $(DESTDIR)$(PREFIX)/bin/mouse-jiggler
	install -Dm644 jiggler.py $(DESTDIR)$(PREFIX)/lib/mouse-jiggler/jiggler.py
	install -Dm644 data/mouse-jiggler.svg $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/mouse-jiggler.svg
	install -Dm644 data/mouse-jiggler.desktop $(DESTDIR)$(PREFIX)/share/applications/mouse-jiggler.desktop

uninstall:
	rm -f $(DESTDIR)$(PREFIX)/bin/mouse-jiggler
	rm -rf $(DESTDIR)$(PREFIX)/lib/mouse-jiggler
	rm -f $(DESTDIR)$(PREFIX)/share/icons/hicolor/scalable/apps/mouse-jiggler.svg
	rm -f $(DESTDIR)$(PREFIX)/share/applications/mouse-jiggler.desktop
