#!/bin/sh
if [ "$(xfconf-query -c xfce4-notifyd -p /do-not-disturb 2>/dev/null)" = "true" ]; then
    echo "%{F#ff6b6b}%{F-}"
else
    echo ""
fi
