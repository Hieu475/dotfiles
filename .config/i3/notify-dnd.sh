#!/bin/sh
# Toggle Do Not Disturb for xfce4-notifyd (replaces the old dunst pause key).
cur=$(xfconf-query -c xfce4-notifyd -p /do-not-disturb 2>/dev/null)
if [ "$cur" = "true" ]; then
    xfconf-query -c xfce4-notifyd -p /do-not-disturb -n -t bool -s false
    notify-send "Notifications" "Notifications are back on"
else
    notify-send "Notifications" "Do Not Disturb: ON"
    sleep 2
    xfconf-query -c xfce4-notifyd -p /do-not-disturb -n -t bool -s true
fi
# show the new state on the top bar
polybar-msg action '#dnd.hook.0' >/dev/null 2>&1 || true
