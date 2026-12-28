# Tells the agent when a pipe hid the failure of a check. Without ~/.reflexe/gate it changes nothing else.
# Two doors can lead here, or two versions. A second layer would wrap the first one, whose functions have the same names.
(( ! ${+functions[__reflexe_look]} )) || return 0
typeset -g __reflexe_home=${REFLEXE_HOME:-$HOME/.reflexe} __reflexe_dir=${${(%):-%x}:A:h} __reflexe_gate= __reflexe_seen= __reflexe_told= __reflexe_kept= __reflexe_found=
typeset -g __reflexe_text="${ZSH_EXECUTION_STRING-}"$'\n'"$*"

# Kind and text of the checks that open a pipe: $1 is any, all, or a number of exit codes, $2 the readers that keep.sh replaces. See check.awk.
function __reflexe_check {
  emulate -L zsh
  print -r -- "$__reflexe_text" |
    LC_ALL=C command awk -v codes=$1 -v keep="$2" -f $__reflexe_dir/check.awk $__reflexe_dir/checks.tsv $__reflexe_home/checks.tsv(N) - 2>/dev/null
}

# Is the command worth watching, and safe to watch? Traces and other traps would show this layer. awk costs the most, so it comes last.
function __reflexe_fits {
  emulate -L zsh -o extended_glob
  [[ $#__reflexe_text -lt 20000 && $__reflexe_text == *[!\|\>]\|[!\|]* ]] || return 1
  [[ $__reflexe_text != *(xtrace|trap*DEBUG|TRAPDEBUG|set(' '##-[a-zA-Z]##)#' '##-[a-zA-Z]#x)* ]] || return 1
  __reflexe_found="$(__reflexe_check any "${$(whence -p perl):+tail head grep}")"
  [[ -n $__reflexe_found ]]
}

# Is there a trial, and is this session in its silent half?
function __reflexe_silent {
  emulate -L zsh
  typeset -g __reflexe_draw=
  if [[ -e $__reflexe_home/trial && -r $__reflexe_dir/trial.sh ]]; then source $__reflexe_dir/trial.sh || :; fi
  [[ $__reflexe_draw == $'\tsilent'* ]]
}

function __reflexe_tell {
  emulate -L zsh
  # A copy: this check was read to the end, whatever its reader.
  local size=$# copy=
  [[ ! -e $__reflexe_kept ]] || copy=1
  # The text gives the same answer each time: a loop pays for one reading, and gets 20 notes at most.
  local key=$size${copy:+-kept}
  (( ${+__reflexe_names[$key]} )) || __reflexe_names[$key]="$(__reflexe_check $size "${copy:+tail head grep}")"
  local -a check=("${(@f)__reflexe_names[$key]}")
  [[ -n $check[1] ]] && (( ++__reflexe_notes <= 20 )) || return 0
  __reflexe_silent || builtin print -ru2 -- "[reflexe] hidden failure: $check[2] failed with exit code $1, and the pipe ${__reflexe_gate:-hid it}${copy:+$(__reflexe_named)}"
  {
    [[ -d $__reflexe_home ]] || command mkdir -p $__reflexe_home
    builtin print -r -- "$(command date -u +%FT%TZ)"$'\t'zsh$'\t'$check[1]$'\t'"$*$__reflexe_draw" >>$__reflexe_home/journal.tsv
  } 2>/dev/null
}

if [[ ! -e $__reflexe_home/off ]]; then
  for __reflexe_patch in $__reflexe_home/active/*.(sh|zsh)(N); do source $__reflexe_patch || :; done
  unset __reflexe_patch
fi

if [[ ! -e $__reflexe_home/off && ! -o xtrace ]] && __reflexe_fits; then
  # After each list is the only moment when $pipestatus still holds inside the `eval` of a harness.
  unsetopt debug_before_cmd
  typeset -ga __reflexe_codes
  typeset -gA __reflexe_names
  typeset -gi __reflexe_notes=0
  if [[ $__reflexe_found == *$'\n'keep:* && -r $__reflexe_dir/keep.sh ]]; then
    source $__reflexe_dir/keep.sh ${=${__reflexe_found#*$'\n'keep: }%%$'\n'*} || :
    if [[ -n $__reflexe_kept ]]; then
      for __reflexe_word in ${=${__reflexe_found#*$'\n'keep: }%%$'\n'*}; do functions[$__reflexe_word]+=$'\n__reflexe_ended'; done
      unset __reflexe_word
    fi
  fi
  # `check | tail && next`: the trap comes after the list, when the codes are gone. But the last reader of a pipe runs in this shell,
  # and keep.sh made it a function: at its end, the job table knows how the others ended.
  function __reflexe_ended {
    local reader=$? pipefail=${options[pipefail]}
    emulate -L zsh
    case $ZSH_SUBSHELL:$ZSH_EVAL_CONTEXT in (0:cmdarg:shfunc:shfunc|0:cmdarg:eval:shfunc:shfunc) ;; (*) return $reader ;; esac
    local job=${(v)jobstates} member turn
    # A check can close its output before it ends. The shell waits for it anyway: here, one second at most.
    for (( turn = 0; turn < 100; turn++ )); do
      [[ $job == *=running* ]] && zmodload zsh/zselect || break
      zselect -t 1 || :
      job=${(v)jobstates}
    done
    local -a codes=()
    # "done::4711=exit 256:4712=done": the status of each process, as wait(2) gives it.
    for member in ${${(s.:.)job}[2,-1]}; do
      case $member in
        (*=done) codes+=(0) ;;
        (*'=exit '<->) codes+=($(( ${member##* } > 255 ? ${member##* } / 256 : ${member##* } ))) ;;
        (*) return $reader ;;
      esac
    done
    if (( $#codes && codes[1] && codes[1] != 141 && ! reader )) && [[ $pipefail == off || -n $__reflexe_gate ]]; then
      __reflexe_told="$codes $reader"
      __reflexe_tell $codes $reader
    fi
    return $reader
  }
  function __reflexe_look {
    if (( ${#__reflexe_codes[@]} < 4 )); then __reflexe_seen=; return 0; fi
    emulate -L zsh  # The agent may have changed how arrays work.
    if (( ! __reflexe_codes[3] || __reflexe_codes[3] == 141 || __reflexe_codes[-1] || __reflexe_codes[1] && ! $#__reflexe_gate )); then
      __reflexe_seen=
      return 0
    fi
    local word=$__reflexe_codes[2] codes="$__reflexe_codes[3,-1]"
    # Startup files, snapshots and functions are not the text of the agent.
    case $ZSH_EVAL_CONTEXT in (cmdarg:shfunc:shfunc|cmdarg:eval:shfunc:shfunc) ;; (*) __reflexe_seen="$codes inside"; return 0 ;; esac
    if [[ $__reflexe_told == "$codes" ]]; then __reflexe_seen="$codes $word"; return 0; fi
    # The codes of a pipe stay visible until the next one ends. No word after an assignment, another one after a new pipe.
    case $__reflexe_seen in
      ("$codes $word") return 0 ;;
      ("$codes inside") __reflexe_seen="$codes $word"; return 0 ;;
      ("$codes "*) [[ -n $word ]] || return 0 ;;
    esac
    __reflexe_seen="$codes $word"
    __reflexe_tell $__reflexe_codes[3,-1]
    return 0
  }
  function TRAPDEBUG {
    # One statement: the next one already loses them. The code of the pipe, the last word of its reader, the code of each member.
    __reflexe_codes=($? "$_" "${pipestatus[@]}")
    __reflexe_look
    # A copy without a name goes away. In a function, the pipe is not over.
    if [[ $ZSH_EVAL_CONTEXT == (cmdarg:shfunc|cmdarg:eval:shfunc) ]]; then
      __reflexe_told=
      if [[ -e $__reflexe_kept ]]; then command rm -f "$__reflexe_kept"; fi
    fi
    return 0
  }
  if [[ -e $__reflexe_home/gate ]] && ! __reflexe_silent && [[ -n "$(__reflexe_check all)" ]]; then
    __reflexe_gate='now returns it'
    setopt pipefail
  fi
else
  unfunction __reflexe_check __reflexe_fits __reflexe_silent __reflexe_tell
  unset __reflexe_home __reflexe_dir __reflexe_text __reflexe_gate __reflexe_seen __reflexe_told __reflexe_kept __reflexe_found
fi
