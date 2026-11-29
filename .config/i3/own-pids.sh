#!/bin/sh
# Print the pids of matching processes that belong to THIS session: same user, same X
# display and same I3_SESSION_ID. The start-*.sh scripts use it so that restarting a
# helper never stops the copy of another session.
#   own-pids.sh -x polybar            exact process name
#   own-pids.sh -f 'regex'            whole command line
# the value of variable $2 in the environment of process $1
env_of() { tr '\0' '\n' 2>/dev/null <"/proc/$1/environ" | sed -n "s/^$2=//p" | head -n 1; }

for pid in $(pgrep -u "$(id -u)" "$@"); do
    # this script's own command line contains the pattern
    [ "$pid" = "$$" ] && continue
    [ -r "/proc/$pid/environ" ] || continue
    [ "$(env_of "$pid" DISPLAY)" = "${DISPLAY:-}" ] || continue
    [ "$(env_of "$pid" I3_SESSION_ID)" = "${I3_SESSION_ID:-}" ] || continue
    echo "$pid"
done
