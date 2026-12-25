# Loader: export BASH_ENV=<this file>, and REFLEXE_USER_BASH_ENV if a BASH_ENV was already set.
# It gives BASH_ENV back first, so a broken bash never costs the user their own file.
__reflexe_loader=${BASH_SOURCE[0]%/*} __reflexe_pass=
if [ -n "${REFLEXE_USER_BASH_ENV+x}" ]; then export BASH_ENV=$REFLEXE_USER_BASH_ENV; else unset BASH_ENV; fi
if [ -n "${ZDOTDIR-}" ] && [ "${ZDOTDIR-}" -ef "$__reflexe_loader/zdot" ]; then
  if [ -n "${REFLEXE_USER_ZDOTDIR+x}" ]; then export ZDOTDIR=$REFLEXE_USER_ZDOTDIR; else unset ZDOTDIR; fi
fi
unset REFLEXE_USER_BASH_ENV REFLEXE_USER_ZDOTDIR
# Two shells only prepare the next one, and pass the variables on: Codex runs `. snapshot`, then `exec '/bin/bash' -c '<command>'`,
# and an agent can be a script, as cursor-agent is: then it is the process that `reflexe run` became.
case ${BASH_EXECUTION_STRING-} in
  *$'\n'"exec '/"*"' -c '"*) __reflexe_pass=1 ;;
  '') if [ "${REFLEXE_PID-}" = $$ ]; then __reflexe_pass=1; fi ;;
esac
if [ -z "$__reflexe_pass" ]; then
  unset REFLEXE_PID
  if [ -r "$__reflexe_loader/bash" ]; then . "$__reflexe_loader/bash" || :; fi
fi
if [ -n "${BASH_ENV-}" ]; then
  eval "__reflexe_user=\"$BASH_ENV\""
  if [ -r "$__reflexe_user" ]; then . "$__reflexe_user"; fi
  unset __reflexe_user
fi
if [ -n "$__reflexe_pass" ]; then . "$__reflexe_loader/arm"; fi
unset __reflexe_loader __reflexe_pass
if [ -n "${__reflexe_arm-}" ]; then trap "$__reflexe_arm" DEBUG; fi
