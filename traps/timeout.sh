# why: macOS has no timeout command, and agents write timeout 60 <command>
# probe: timeout -k 1 5 true
if ! command -v timeout >/dev/null 2>&1; then
  timeout() {
    command perl -e '
      my %unit = ("" => 1, s => 1, m => 60, h => 3600, d => 86400);
      my $read = sub { $_[0] =~ /^(\d*\.?\d+)([smhd]?)$/ ? $1 * $unit{$2} : do { warn "timeout: invalid time interval: $_[0]\n"; exit 125 } };
      my ($signal, $kill_after) = ("TERM", 0);
      while (@ARGV && $ARGV[0] =~ /^-/) {
        my $option = shift;
        if    ($option =~ /^(?:-k|--kill-after=)(.*)/s) { $kill_after = $read->(length $1 ? $1 : shift) }
        elsif ($option =~ /^(?:-s|--signal=)(.*)/s)     { ($signal = length $1 ? $1 : shift) =~ s/^SIG// }
        elsif ($option ne "--foreground")               { warn "timeout: $option is not supported here\n"; exit 125 }
      }
      my $limit = $read->(shift // "");
      my $child = fork // exit 125;
      if (!$child) { setpgrp; exec { $ARGV[0] } @ARGV; warn "timeout: $ARGV[0]: $!\n"; exit($!{ENOENT} ? 127 : 126) }
      my $late = 0;
      $SIG{ALRM} = sub { kill("-" . ($late++ ? "KILL" : $signal), $child); alarm $kill_after if $late == 1 && $kill_after };
      $SIG{$_} = sub { kill "-$_[0]", $child } for qw(TERM INT HUP);
      alarm($limit < 1 && $limit > 0 ? 1 : $limit);
      1 while waitpid($child, 0) == -1 && $!{EINTR};
      exit($late ? ($late > 1 || $signal =~ /^(KILL|9)$/ ? 137 : 124) : $? & 127 ? 128 + ($? & 127) : $? >> 8);
    ' -- "$@"
  }
fi
