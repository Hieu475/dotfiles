#!/bin/sh
# shown only while Do Not Disturb is on; otherwise the item is hidden
if [ "$(xfconf-query -c xfce4-notifyd -p /do-not-disturb 2>/dev/null)" = "true" ]; then
    echo "󰖔"
else
    echo ""
fi
