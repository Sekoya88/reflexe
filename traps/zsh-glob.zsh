# why: zsh stops the whole command when a glob matches nothing, bash hands the text over as it is
# probe: : reflexe-no-such-file-*
setopt no_nomatch
