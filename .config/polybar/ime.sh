#!/bin/sh
case "$(ibus engine 2>/dev/null)" in Bamboo*) lang=VI ;; *) lang=EN ;; esac
# bold text: polybar would draw a box over the whole height of the bar
echo "%{T3}$lang%{T-}"
