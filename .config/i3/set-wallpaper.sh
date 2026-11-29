#!/bin/sh
# Desktop background. Your own picture: save or link it as ~/.config/i3/wallpaper-custom
# (any image format). Plain black instead: create an empty file with that name.
custom="$HOME/.config/i3/wallpaper-custom"
picture="$HOME/.config/i3/wallpaper.jpg"
if [ -s "$custom" ]; then
    picture=$custom
elif [ -e "$custom" ]; then
    # Black is set with feh too: 'xsetroot -solid' leaves the previous picture registered
    # as the background (_XROOTPMAP_ID), and picom keeps drawing it.
    picture="$HOME/.config/i3/black.png"
fi
if [ -s "$picture" ] && command -v feh >/dev/null 2>&1; then
    feh --no-fehbg --bg-fill "$picture" && exit 0
fi
xsetroot -solid "#000000"
