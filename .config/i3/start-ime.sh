#!/bin/sh
# i3 only: start ibus (Vietnamese Bamboo) without letting it change the keyboard layout.
#
# Without this, ibus (which manages input itself under i3) preloads the Vietnamese
# keyboard layout 'xkb:vn::vie', so the number row types letters such as ă â ê ô.
# The Bamboo engine keeps whatever layout is active, so the layout stays Vietnamese.
# GNOME manages its own input sources and does not use these two settings.

# keep the system layout (US); ibus must never switch it
gsettings set org.freedesktop.ibus.general use-system-keyboard-layout true
# the two inputs the i3 session uses: English and Vietnamese (Telex through Bamboo)
gsettings set org.freedesktop.ibus.general preload-engines "['xkb:us::eng', 'Bamboo']"
setxkbmap us

ibus-daemon -drx

# wait (at most 10 s) until the daemon answers, then start in Vietnamese
i=0
while [ "$i" -lt 50 ]; do
    ibus list-engine >/dev/null 2>&1 && break
    sleep 0.2
    i=$((i + 1))
done
sleep 1
ibus engine Bamboo
# in case the daemon changed the layout while it was starting
sleep 1
setxkbmap us
# show the current language on the top bar
polybar-msg action '#ime.hook.0' >/dev/null 2>&1 || true
