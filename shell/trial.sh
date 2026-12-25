# The coin flip of `~/.reflexe/trial`, for bash and zsh. __reflexe_draw becomes the end of a line of the journal: note or silent, and the session.
# The id comes from the agent, so a resumed session and a sub-agent keep their half. Without an id, nobody could read
# the result: no draw, and the note stays.
__reflexe_session=${CLAUDE_CODE_SESSION_ID:-${OPENCODE_SESSION_ID:-${PI_SESSION_ID-}}} __reflexe_draw=
__reflexe_session=${__reflexe_session//[^A-Za-z0-9_-]/_}
if [ -n "$__reflexe_session" ]; then
  # A sum of the characters would not be fair for ids that follow each other. The prime mixes them.
  __reflexe_hash=7 __reflexe_place=0
  while [ "$__reflexe_place" -lt "${#__reflexe_session}" ]; do
    builtin printf -v __reflexe_code %d "'${__reflexe_session:$__reflexe_place:1}"
    __reflexe_hash=$(((__reflexe_hash * 257 + __reflexe_code) % 1000003)) __reflexe_place=$((__reflexe_place + 1))
  done
  if [ $((__reflexe_hash % 2)) = 0 ]; then __reflexe_draw=note; else __reflexe_draw=silent; fi
  __reflexe_draw=$'\t'$__reflexe_draw$'\t'$__reflexe_session
fi
unset __reflexe_session __reflexe_hash __reflexe_place __reflexe_code
