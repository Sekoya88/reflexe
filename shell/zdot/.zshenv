# Loader: export ZDOTDIR=<this folder>, and REFLEX_USER_ZDOTDIR if a ZDOTDIR was already set.
# It gives ZDOTDIR back first, so a broken status.zsh never costs the user their own files.
typeset -g __reflex_loader=${${(%):-%x}:A:h:h} __reflex_pass=
if (( ${+REFLEX_USER_ZDOTDIR} )); then export ZDOTDIR=$REFLEX_USER_ZDOTDIR; else unset ZDOTDIR; fi
if [[ -n ${BASH_ENV-} && ${BASH_ENV-} -ef $__reflex_loader/env.bash ]]; then
  if (( ${+REFLEX_USER_BASH_ENV} )); then export BASH_ENV=$REFLEX_USER_BASH_ENV; else unset BASH_ENV; fi
fi
unset REFLEX_USER_ZDOTDIR REFLEX_USER_BASH_ENV
# Two shells only prepare the next one, and pass the variables on: Codex runs `. snapshot`, then `exec '/bin/zsh' -c '<command>'`,
# and an agent can be a script: then it is the process that `reflex run` became.
if [[ ${ZSH_EXECUTION_STRING-} == *$'\n'"exec '/"*"' -c '"* ]]; then __reflex_pass=1
elif [[ -z ${ZSH_EXECUTION_STRING-} && ${REFLEX_PID-} == $$ && ! -o interactive && ! -o login ]]; then __reflex_pass=1; fi
if [[ -z $__reflex_pass ]]; then
  unset REFLEX_PID
  if [[ -r $__reflex_loader/status.zsh ]]; then source $__reflex_loader/status.zsh || :; fi
fi
if [[ -r ${ZDOTDIR:-$HOME}/.zshenv ]]; then source ${ZDOTDIR:-$HOME}/.zshenv; fi
if [[ -n $__reflex_pass ]]; then source $__reflex_loader/arm; fi
unset __reflex_loader __reflex_pass
