#!/bin/sh
# Tap-to-click, natural scrolling and two-finger click on every touchpad, whatever its device name is.
xinput list --name-only | grep -i touchpad | while IFS= read -r name; do
    xinput set-prop "$name" "libinput Tapping Enabled" 1
    xinput set-prop "$name" "libinput Natural Scrolling Enabled" 1
    # clickfinger: pressing with two fingers is a right click (like macOS)
    xinput set-prop "$name" "libinput Click Method Enabled" 0 1
done
