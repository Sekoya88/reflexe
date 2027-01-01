# Keeps what a reader throws away. `. keep.sh tail grep`, in bash or zsh, makes a function of each word: check.awk chose them,
# they read the output of a check and do nothing else. The real program still answers: same input, same output, same code.
# Where the copy of this shell waits for its name.
__reflexe_kept=${TMPDIR:-/tmp} __reflexe_kept=${__reflexe_kept%/}
# OpenCode opens this folder without a question, and no other outside the project. Without a person to ask, it ends the session.
[ -z "${OPENCODE-}" ] || [ ! -O "$__reflexe_kept/opencode" ] || [ -L "$__reflexe_kept/opencode" ] || __reflexe_kept=$__reflexe_kept/opencode
__reflexe_kept=$__reflexe_kept/reflexe-$UID/$$

# perl -e "$__reflexe_copy" <copy> [reader arguments]. The copy gets its name once all was read: no reader stopped the check,
# so its code can be trusted. An empty copy: the reader showed it all. Without a reader, the input goes on to the next program.
__reflexe_copy='
use strict;
my ($copy, @reader) = @ARGV;
my ($part, $seconds, $bytes_max) = ("$copy.$$", $ENV{REFLEXE_TEST_SECONDS} || 30, 5e6);
my ($to, $child, $gone, $bytes, $lines, $end) = (undef, undef, 0, 0, 0, "\n");
sub become { exec { $_[0] } @_ or exit 127 }
umask 077;
delete $ENV{PERL_BADLANG};
open my $file, ">:raw", $part or become(@reader ? @reader : "cat");
if (@reader) {
  pipe(my $from, $to) && defined($child = fork) or unlink($part), become(@reader);
  if (!$child) { open STDIN, "<&", $from; close $to; become(@reader) }
  close $from;
} else { $to = *STDOUT }
binmode $_ for *STDIN, $to;

sub leave {
  my $kept = close($file) && $_[0];
  $lines++ if $end ne "\n";
  open $file, ">", $part if "@reader" =~ /^(?:tail|head)(?: -(?:n ?|-lines=)?(\d+))?$/ && $lines <= ($1 // 10);
  $kept ? rename $part, $copy : unlink $part;
  my ($folder, $count) = ($copy =~ m{(.*/)}, 1);
  opendir my $list, $folder;
  (-M $_ > 1 || ++$count > 20) and unlink for sort { -M $a <=> -M $b } grep { -f and $_ ne $copy } map "$folder$_", readdir $list;
  close $to;
  waitpid $child, 0 if $child;
  exit($? & 127 ? 128 + ($? & 127) : $? >> 8);
}
$SIG{PIPE} = "IGNORE";
$SIG{ALRM} = sub { leave(0) };
my ($size, $kept) = (0, 1);
while ($size = sysread STDIN, my $block, 65536) {
  $kept &&= print $file substr $block, 0, $bytes_max - $bytes if $bytes < $bytes_max;
  $bytes += $size;
  $kept &&= print $file "\n[reflexe] the copy stops here, at 5 MB\n" if $bytes >= $bytes_max && $bytes - $size < $bytes_max;
  ($lines, $end) = ($lines + $block =~ tr/\n//, substr $block, -1);
  for (my $sent = 0; !$gone && $sent < $size;) { $sent += syswrite($to, $block, $size - $sent, $sent) || !($gone = 1) }
  # The reader left. A check that goes on gets 30 seconds, then its pipe closes, as it would have now.
  if ($gone == 1) { $kept ? alarm $seconds : last; $gone = 2 }
}
leave($kept && defined $size)'

# Does the reader $1 read its input with these arguments? What is not listed is a no: waiting for an input would block the agent.
__reflexe_reads() {
  local reader=$1 word value= pattern=0 others=0
  shift
  for word; do
    if [ -n "$value" ]; then value=; continue; fi
    case $reader$word in
      grep--color* | grep--count | grep--quiet | grep--*-case | grep--*-match* | grep--*-regexp | grep--*-count=* | grep--*context=*) ;;
      grep--*) return 1 ;;
      grep-*[ABCm] | tail-[cn] | head-[cn]) value=1 ;;
      grep-*e) value=1 pattern=1 ;;
      grep-*[edDfrR]*) return 1 ;;
      grep-* | tail-* | head-*) ;;
      *) others=$((others + 1)) ;;
    esac
  done
  if [ "$reader" = grep ]; then [ "$((others + pattern))" = 1 ]; else [ "$others" = 0 ]; fi
}

# For the note: a name that lasts, and the end of the sentence. The folder holds 20 files at most, so the search ends.
__reflexe_named() {
  local turn=1 file seen
  while [ -e "$__reflexe_kept-$turn.txt" ]; do turn=$((turn + 1)); done
  file=$__reflexe_kept-$turn.txt
  [ -s "$__reflexe_kept" ] && command mv "$__reflexe_kept" "$file" || return 0
  # The bash of Git on Windows: /tmp is a place of its own, the Read tool opens C:/..., and asks a person for a short name such as RUNNER~1.
  case ${OSTYPE-} in msys | cygwin) seen=$(command cygpath -ml "$file" 2>/dev/null) && file=$seen ;; esac
  printf '%s' ". What it printed is in the full output: $file"
}

# perl makes the folder: a perl that does not work here copies nothing.
[ -d "${__reflexe_kept%/*}" ] || command perl -e 'mkdir shift, 0700' "${__reflexe_kept%/*}" 2>/dev/null
if [ -O "${__reflexe_kept%/*}" ] && [ ! -L "${__reflexe_kept%/*}" ]; then
  for __reflexe_word; do
    __reflexe_real="command $__reflexe_word"
    # An agent can bring its own grep, as Claude Code does. It stays the one that answers.
    if [ -n "${ZSH_VERSION-}" ]; then
      [ -z "${functions[$__reflexe_word]-}" ] || { functions[__reflexe_$__reflexe_word]=${functions[$__reflexe_word]}; __reflexe_real=; }
    elif declare -F "$__reflexe_word" >/dev/null; then eval "__reflexe_$(declare -f "$__reflexe_word")"; __reflexe_real=; fi
    __reflexe_run='PERL_BADLANG=0 command perl -e "$__reflexe_copy" "$__reflexe_kept"'
    if [ -n "$__reflexe_real" ]; then __reflexe_run="$__reflexe_run $__reflexe_word \"\$@\""
    else __reflexe_real=__reflexe_$__reflexe_word __reflexe_run="$__reflexe_run | __reflexe_$__reflexe_word \"\$@\""; fi
    eval "function $__reflexe_word { if __reflexe_reads $__reflexe_word \"\$@\"; then $__reflexe_run; else $__reflexe_real \"\$@\"; fi; }"
  done
else
  __reflexe_kept=
fi
# bash: a copy without a name goes away before the next command. In a function, or before a command that reads the last one, the pipe is not over.
if [ -n "${BASH_VERSION-}" ]; then __reflexe_earlier= __reflexe_watch="$__reflexe_watch"'
__reflexe_last=${_-}
[[ ! -e $__reflexe_kept || ${FUNCNAME[0]-eval} != eval || $__reflexe_text =~ "$__reflexe_earlier"$__reflexe_opens"$BASH_COMMAND" ]] ||
  command rm -f "$__reflexe_kept" || :
__reflexe_earlier=$BASH_COMMAND
: "$__reflexe_last"'; fi
unset __reflexe_word __reflexe_real __reflexe_run
