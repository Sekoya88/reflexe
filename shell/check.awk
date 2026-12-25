# Finds the checks that open a pipe: awk -v codes=any -f check.awk checks.tsv - <command
# codes=any  prints the kind and the text of the checks that open a pipe, then "eval" if they are in the eval of a harness
# codes=all  the same, only if every pipe of the command opens with a check, and nothing hides another pipe
# codes=3    the same, for the pipes that left 3 exit codes
# codes=list prints every check of the command, and where it stands: pipe, early (see below) or alone
# Prints nothing when another pipe could be the one that failed: better silent than wrong.
FILENAME != "-" { if (split($0, column, "\t") > 1) ere[column[1]] = ere[column[1]] (ere[column[1]] ? "|" : "") column[2]; next }
{ text = text $0 "\n" }

function end_member() {
  sub(/^[ \t\n]+/, "", member); sub(/[ \t]+$/, "", member)
  while (match(member, /^(then|do|else|elif|if|while|until|!)[ \t]+/)) member = substr(member, RLENGTH + 1)
  members[pipes] = member; member = ""
}

function end_pipe(    i, found, plain, early) {
  end_member()
  if (pipes || codes == "list") {
    plain = members[0]; gsub(/['"]/, "", plain)
    for (i = 1; i <= kinds && !found; i++) if (plain ~ (start "(" ere[kind[i]] ")( |$)")) found = kind[i]
    # A reader that leaves before the end can make a healthy check fail. An unknown reader counts as one of them.
    for (i = 1; i <= pipes && found && !early; i++)
      early = members[i] !~ (start "(" ere["reader"] ")( |$)") || members[i] ~ (start "(" ere["early"] ")")
    if (codes == "list" && found) print found "\t" (early ? "early" : pipes ? "pipe" : "alone")
    if (early) found = ""
    if (codes == "any" || codes == "all" || codes == pipes + 1) {
      if (!found) unknown = 1
      sub(/ [0-9]?>.*/, "", members[0])
      names = names (names ? " or " : "") "\"" substr(members[0], 1, 100) "\""
      if (!answer && found) { answer = found; inside = position <= word_size + 1 }
    }
  }
  pipes = 0
}

# Harnesses run `… eval '<command>' …`: the command is inside that word, and only its text matters.
function unwrap(    i, word) {
  unwrapped = 1; member = ""
  while (position <= size && (c = substr(text, position, 1)) ~ /['"\\]/) {
    if (c == "\\") { word = word substr(text, position + 1, 1); position += 2; continue }
    for (i = position + 1; i <= size && (d = substr(text, i, 1)) != c; i++) {
      if (d == "\\" && c == "\"" && substr(text, i + 1, 1) ~ /[$`"\\]/) d = substr(text, ++i, 1)
      word = word d
    }
    position = i + 1
  }
  text = word "\n" substr(text, position); size = length(text); word_size = length(word); position = 0
  pipes = depth = 0; names = answer = unknown = heredoc = ""
}

END {
  kinds = split("test types lint build write", kind, " "); start = "^(" ere["runner"] ")*([^ ]*/)?"; word_size = -1; pipes = 0
  sub(/^[^\n]*\/shell\/load[^\n]*\n/, "", text); size = length(text)  # The line that loads the layer is not the agent's.
  for (position = 1; position <= size; position++) {
    c = substr(text, position, 1); two = substr(text, position, 2); before = substr(text, position - 1, 1)
    if (!unwrapped && c ~ /['"]/ && member ~ /(^|[ \t])eval[ \t]+$/) unwrap()
    else if (c == "\\") { member = member (two == "\\\n" ? " " : two); position++ }
    else if (c == "'" || c == "\"" || c == "`") {
      for (j = position + 1; j <= size && (d = substr(text, j, 1)) != c; j++) if (d == "\\" && c != "'") j++
      member = member substr(text, position, j - position + 1); position = j
    }
    else if (two == "<<" && match(substr(text, position, 80), /^<<-?[ \t]*['"]?[A-Za-z_][A-Za-z_0-9]*/)) {
      heredoc = substr(text, position, RLENGTH); position += RLENGTH - 1; sub(/^<<-?[ \t]*['"]?/, "", heredoc)
    }
    else if (c == "#" && before ~ /^[ \t\n;]?$/) { while (position < size && substr(text, position + 1, 1) != "\n") position++ }
    else if ((c == "(" || c == "{") && (depth || member !~ /^[ \t]*$/)) { depth++; member = member c }
    else if (c == "(" || c == "{") continue
    else if ((c == ")" || c == "}") && depth) { depth--; member = member c }
    else if (depth) member = member c
    else if ((c == "&" || c == "|") && before == ">" || c == "&" && (before == "<" || two == "&>")) member = member c
    else if (two == "||" || two == "&&") { end_pipe(); position++ }
    else if (c == "|") { end_member(); pipes++; if (two == "|&") position++ }
    else if (c == ";" || c == "&" || c == "\n" || c == ")" || c == "}") {
      if (c != "\n" || !pipes || member !~ /^[ \t]*$/) end_pipe()  # After a `|`, the pipe goes on in the next line.
      if (c == "\n" && heredoc) {
        rest = substr(text, position + 1); position = size
        if (match("\n" rest, "\n[ \t]*" heredoc "[ \t]*\n")) position = size - length(rest) + RSTART + RLENGTH - 3
        else broken = 1  # Nothing may be added after a heredoc without an end.
        heredoc = ""
      }
    }
    else member = member c
  }
  end_pipe()
  if (codes == "all" && text ~ /[$<>]\(|`|\(\)|(^|[\n;&|({])[ \t]*(function|source|\.)[ \t]/) unknown = 1
  if (answer && !broken && (codes == "any" || !unknown)) print answer "\n" names (codes == "any" && inside ? "\neval" : "")
}
