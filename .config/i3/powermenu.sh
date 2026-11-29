#!/bin/sh
# Power menu in rofi. Destructive choices ask for a second confirmation (default: No).
# One menu style for everything; a single click chooses.
# The top bar sets POWERMENU_POS to open the menu under its icon (otherwise: centred).
centred="window { location: center; anchor: center; }"
rofi_menu() {
    rofi -dmenu -i -no-custom -theme "$HOME/.config/rofi/menu.rasi" \
        -hover-select -me-select-entry '' -me-accept-entry MousePrimary \
        -theme-str "${POWERMENU_POS:-$centred}" "$@"
}

confirm() {
    answer=$(printf 'Cancel\n%s\n' "$1" | rofi_menu -theme-str 'listview { lines: 2; }')
    [ "$answer" = "$1" ]
}

choice=$(printf '%s\n' "Lock" "Log out" "Sleep" "Reboot" "Shut down" \
    | rofi_menu -theme-str 'listview { lines: 5; }')

case "$choice" in
    "Lock")      "$HOME/.config/i3/lock.sh" ;;
    "Log out")   confirm "Log out" && i3-msg exit ;;
    "Sleep")     systemctl suspend ;;
    "Reboot")    confirm "Reboot" && systemctl reboot ;;
    "Shut down") confirm "Shut down" && systemctl poweroff ;;
esac
