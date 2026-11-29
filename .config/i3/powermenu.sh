#!/bin/sh
# Power menu in rofi. Destructive choices ask for a second confirmation (default: No).
ROFI="rofi -dmenu -i -no-custom"

confirm() {
    answer=$(printf 'No\nYes\n' | $ROFI -p "$1?" -theme-str 'window { width: 280px; } listview { lines: 2; }')
    [ "$answer" = "Yes" ]
}

choice=$(printf '%s\n' "Lock" "Log out" "Sleep" "Reboot" "Shut down" \
    | $ROFI -p "power" -theme-str 'window { width: 320px; } listview { lines: 5; }')

case "$choice" in
    "Lock")      "$HOME/.config/i3/lock.sh" ;;
    "Log out")   confirm "Log out" && i3-msg exit ;;
    "Sleep")     systemctl suspend ;;
    "Reboot")    confirm "Reboot" && systemctl reboot ;;
    "Shut down") confirm "Shut down" && systemctl poweroff ;;
esac
