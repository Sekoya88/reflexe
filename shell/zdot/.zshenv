# Loader: export ZDOTDIR=<this folder>, and REFLEXE_USER_ZDOTDIR if a ZDOTDIR was already set.
# It gives ZDOTDIR back first, so a broken status.zsh never costs the user their own files.
typeset -g __reflexe_loader=${${(%):-%x}:A:h:h} __reflexe_pass=
if (( ${+REFLEXE_USER_ZDOTDIR} )); then export ZDOTDIR=$REFLEXE_USER_ZDOTDIR; else unset ZDOTDIR; fi
if [[ -n ${BASH_ENV-} && ${BASH_ENV-} -ef $__reflexe_loader/env.bash ]]; then
  if (( ${+REFLEXE_USER_BASH_ENV} )); then export BASH_ENV=$REFLEXE_USER_BASH_ENV; else unset BASH_ENV; fi
fi
unset REFLEXE_USER_ZDOTDIR REFLEXE_USER_BASH_ENV
# Two shells only prepare the next one, and pass the variables on: Codex runs `. snapshot`, then `exec '/bin/zsh' -c '<command>'`,
# and an agent can be a script: then it is the process that `reflexe run` became.
if [[ ${ZSH_EXECUTION_STRING-} == *$'\n'"exec '/"*"' -c '"* ]]; then __reflexe_pass=1
elif [[ -z ${ZSH_EXECUTION_STRING-} && ${REFLEXE_PID-} == $$ && ! -o interactive && ! -o login ]]; then __reflexe_pass=1; fi
if [[ -z $__reflexe_pass ]]; then
  unset REFLEXE_PID
  if [[ -r $__reflexe_loader/status.zsh ]]; then source $__reflexe_loader/status.zsh || :; fi
fi
if [[ -r ${ZDOTDIR:-$HOME}/.zshenv ]]; then source ${ZDOTDIR:-$HOME}/.zshenv; fi
if [[ -n $__reflexe_pass ]]; then source $__reflexe_loader/arm; fi
unset __reflexe_loader __reflexe_pass
