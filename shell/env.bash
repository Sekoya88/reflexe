# Loader: export BASH_ENV=<this file>, and REFLEX_USER_BASH_ENV if a BASH_ENV was already set.
# It gives BASH_ENV back first, so a broken bash never costs the user their own file.
__reflex_loader=${BASH_SOURCE[0]%/*} __reflex_pass=
if [ -n "${REFLEX_USER_BASH_ENV+x}" ]; then export BASH_ENV=$REFLEX_USER_BASH_ENV; else unset BASH_ENV; fi
if [ -n "${ZDOTDIR-}" ] && [ "${ZDOTDIR-}" -ef "$__reflex_loader/zdot" ]; then
  if [ -n "${REFLEX_USER_ZDOTDIR+x}" ]; then export ZDOTDIR=$REFLEX_USER_ZDOTDIR; else unset ZDOTDIR; fi
fi
unset REFLEX_USER_BASH_ENV REFLEX_USER_ZDOTDIR
# Two shells only prepare the next one, and pass the variables on: Codex runs `. snapshot`, then `exec '/bin/bash' -c '<command>'`,
# and an agent can be a script, as cursor-agent is: then it is the process that `reflex run` became.
case ${BASH_EXECUTION_STRING-} in
  *$'\n'"exec '/"*"' -c '"*) __reflex_pass=1 ;;
  '') if [ "${REFLEX_PID-}" = $$ ]; then __reflex_pass=1; fi ;;
esac
if [ -z "$__reflex_pass" ]; then
  unset REFLEX_PID
  if [ -r "$__reflex_loader/bash" ]; then . "$__reflex_loader/bash" || :; fi
fi
if [ -n "${BASH_ENV-}" ]; then
  eval "__reflex_user=\"$BASH_ENV\""
  if [ -r "$__reflex_user" ]; then . "$__reflex_user"; fi
  unset __reflex_user
fi
if [ -n "$__reflex_pass" ]; then . "$__reflex_loader/arm"; fi
unset __reflex_loader __reflex_pass
if [ -n "${__reflex_arm-}" ]; then trap "$__reflex_arm" DEBUG; fi
