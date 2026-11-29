#!/bin/sh
case "$(ibus engine 2>/dev/null)" in Bamboo*) echo "VI" ;; *) echo "EN" ;; esac
