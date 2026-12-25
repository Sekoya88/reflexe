# Tells the agent when a pipe hid the failure of a check. Without ~/.reflexe/gate it changes nothing else.
typeset -g __reflexe_home=${REFLEXE_HOME:-$HOME/.reflexe} __reflexe_dir=${${(%):-%x}:A:h} __reflexe_gate= __reflexe_seen= __reflexe_kept= __reflexe_found=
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
  builtin print -ru2 -- "[reflexe] hidden failure: $check[2] exited with $1, the pipe ${__reflexe_gate:-returned 0} (exit codes: $*)${copy:+$(__reflexe_named)}"
  {
    [[ -d $__reflexe_home ]] || command mkdir -p $__reflexe_home
    builtin print -r -- "$(command date -u +%FT%TZ)"$'\t'zsh$'\t'$check[1]$'\t'"$*" >>$__reflexe_home/journal.tsv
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
  fi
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
    if [[ -e $__reflexe_kept && $ZSH_EVAL_CONTEXT == (cmdarg:shfunc|cmdarg:eval:shfunc) ]]; then command rm -f "$__reflexe_kept"; fi
    return 0
  }
  if [[ -e $__reflexe_home/gate && -n "$(__reflexe_check all)" ]]; then
    __reflexe_gate='now returns it'
    setopt pipefail
  fi
else
  unfunction __reflexe_check __reflexe_fits __reflexe_tell
  unset __reflexe_home __reflexe_dir __reflexe_text __reflexe_gate __reflexe_seen __reflexe_kept __reflexe_found
fi
