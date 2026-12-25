# Tells the agent when a pipe hid the failure of a check. Without ~/.reflex/gate it changes nothing else.
typeset -g __reflex_home=${REFLEX_HOME:-$HOME/.reflex} __reflex_dir=${${(%):-%x}:A:h} __reflex_gate= __reflex_seen=
typeset -g __reflex_text="${ZSH_EXECUTION_STRING-}"$'\n'"$*"

# Kind and text of the checks that open a pipe: $1 is any, all, or a number of exit codes. See check.awk.
function __reflex_check {
  emulate -L zsh
  print -r -- "$__reflex_text" |
    LC_ALL=C command awk -v codes=$1 -f $__reflex_dir/check.awk $__reflex_dir/checks.tsv $__reflex_home/checks.tsv(N) - 2>/dev/null
}

# Is the command worth watching, and safe to watch? Traces and other traps would show this layer. awk costs the most, so it comes last.
function __reflex_fits {
  emulate -L zsh -o extended_glob
  [[ $#__reflex_text -lt 20000 && $__reflex_text == *[!\|\>]\|[!\|]* ]] || return 1
  [[ $__reflex_text != *(xtrace|trap*DEBUG|TRAPDEBUG|set(' '##-[a-zA-Z]##)#' '##-[a-zA-Z]#x)* ]] && [[ -n "$(__reflex_check any)" ]]
}

function __reflex_tell {
  emulate -L zsh
  # The text gives the same answer each time: a loop pays for one reading, and gets 20 notes at most.
  local size=$#
  (( ${+__reflex_names[$size]} )) || __reflex_names[$size]="$(__reflex_check $size)"
  local -a check=("${(@f)__reflex_names[$size]}")
  [[ -n $check[1] ]] && (( ++__reflex_notes <= 20 )) || return 0
  builtin print -ru2 -- "[reflex] hidden failure: $check[2] exited with $1, the pipe ${__reflex_gate:-returned 0} (exit codes: $*)"
  {
    [[ -d $__reflex_home ]] || command mkdir -p $__reflex_home
    builtin print -r -- "$(command date -u +%FT%TZ)"$'\t'zsh$'\t'$check[1]$'\t'"$*" >>$__reflex_home/journal.tsv
  } 2>/dev/null
}

if [[ ! -e $__reflex_home/off ]]; then
  for __reflex_patch in $__reflex_home/active/*.(sh|zsh)(N); do source $__reflex_patch || :; done
  unset __reflex_patch
fi

if [[ ! -e $__reflex_home/off && ! -o xtrace ]] && __reflex_fits; then
  # After each list is the only moment when $pipestatus still holds inside the `eval` of a harness.
  unsetopt debug_before_cmd
  typeset -ga __reflex_codes
  typeset -gA __reflex_names
  typeset -gi __reflex_notes=0
  function TRAPDEBUG {
    # One statement: the next one already loses them. The code of the pipe, the last word of its reader, the code of each member.
    __reflex_codes=($? "$_" "${pipestatus[@]}")
    if (( ${#__reflex_codes[@]} < 4 )); then __reflex_seen=; return 0; fi
    emulate -L zsh  # The agent may have changed how arrays work.
    if (( ! __reflex_codes[3] || __reflex_codes[3] == 141 || __reflex_codes[-1] || __reflex_codes[1] && ! $#__reflex_gate )); then
      __reflex_seen=
      return 0
    fi
    local word=$__reflex_codes[2] codes="$__reflex_codes[3,-1]"
    # Startup files, snapshots and functions are not the text of the agent.
    case $ZSH_EVAL_CONTEXT in (cmdarg:shfunc|cmdarg:eval:shfunc) ;; (*) __reflex_seen="$codes inside"; return 0 ;; esac
    # The codes of a pipe stay visible until the next one ends. No word after an assignment, another one after a new pipe.
    case $__reflex_seen in
      ("$codes $word") return 0 ;;
      ("$codes inside") __reflex_seen="$codes $word"; return 0 ;;
      ("$codes "*) [[ -n $word ]] || return 0 ;;
    esac
    __reflex_seen="$codes $word"
    __reflex_tell $__reflex_codes[3,-1]
    return 0
  }
  if [[ -e $__reflex_home/gate && -n "$(__reflex_check all)" ]]; then
    __reflex_gate='now returns it'
    setopt pipefail
  fi
else
  unfunction __reflex_check __reflex_fits __reflex_tell
  unset __reflex_home __reflex_dir __reflex_text __reflex_gate __reflex_seen
fi
