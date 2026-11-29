#!/bin/sh
# Drop-down menus of the top bar (rofi).
#   menu.sh control   quick settings, like the macOS Control Center (right)
#   menu.sh window    actions for the focused window, opened from the app name (left)
i3dir="$HOME/.config/i3"

# show MENU_POSITION WIDTH PROMPT item...   prints the chosen item
show() {
    side=$1 width=$2 prompt=$3
    shift 3
    offset=8px
    [ "$side" = east ] && offset=-8px
    printf '%s\n' "$@" | rofi -dmenu -i -no-custom -p "$prompt" -m -5 \
        -theme "$HOME/.config/rofi/menu.rasi" \
        -hover-select -me-select-entry '' -me-accept-entry MousePrimary \
        -theme-str "window { location: north $side; anchor: north $side; x-offset: $offset; y-offset: 26px; width: $width; } listview { lines: $#; }"
}

onoff() { if [ "$1" = 1 ]; then echo "On"; else echo "Off"; fi; }

case "$1" in
    control)
        wifi=0; [ "$(nmcli radio wifi)" = "enabled" ] && wifi=1
        bt=0; timeout 2 bluetoothctl show 2>/dev/null | grep -q 'Powered: yes' && bt=1
        dnd=0; [ "$(xfconf-query -c xfce4-notifyd -p /do-not-disturb 2>/dev/null)" = "true" ] && dnd=1
        lang=English; case "$(ibus engine 2>/dev/null)" in Bamboo*) lang=Vietnamese ;; esac
        choice=$(show east 240px "control" \
            "Wi-Fi: $(onoff $wifi)" \
            "Bluetooth: $(onoff $bt)" \
            "Do Not Disturb: $(onoff $dnd)" \
            "Typing: $lang" \
            "Network settings…" \
            "Sound settings…" \
            "Power settings…" \
            "Flip external screen" \
            "Re-detect screens")
        case "$choice" in
            "Wi-Fi: "*) "$HOME/.config/polybar/wifi-toggle.sh" ;;
            "Bluetooth: On") timeout 5 bluetoothctl power off >/dev/null ;;
            "Bluetooth: Off") timeout 5 bluetoothctl power on >/dev/null ||
                notify-send "Bluetooth" "Could not turn Bluetooth on" ;;
            "Do Not Disturb: "*) "$i3dir/notify-dnd.sh" ;;
            "Typing: "*) "$i3dir/toggle-ime.sh" ;;
            "Network settings…") nm-connection-editor ;;
            "Sound settings…") pavucontrol ;;
            "Power settings…") xfce4-power-manager-settings ;;
            "Flip external screen") "$i3dir/flip-monitor.sh" ;;
            "Re-detect screens") "$i3dir/monitor-setup.sh" ;;
        esac
        ;;
    window)
        # remember the window now: the menu itself must not become the target
        id=$(i3-msg -t get_tree | python3 -c 'import json, sys
def find(n):
    if n.get("focused") and n.get("window"):
        print(n["id"])
    for c in n["nodes"] + n["floating_nodes"]:
        find(c)
find(json.load(sys.stdin))')
        [ -n "$id" ] || exit 0
        choice=$(show west 240px "window" \
            "Close" "Fullscreen" "Float / tile" "Tabs / tiles (whole workspace)" \
            "Minimize" "Move to other screen")
        on() { i3-msg "[con_id=$id] $*" >/dev/null; }
        case "$choice" in
            "Close") on kill ;;
            "Fullscreen") on fullscreen toggle ;;
            "Float / tile") on floating toggle ;;
            "Tabs / tiles"*) on focus; "$i3dir/tab-toggle.py" ;;
            "Minimize"*) on move scratchpad ;;
            "Move to other screen") on move container to output right ;;
        esac
        ;;
esac
