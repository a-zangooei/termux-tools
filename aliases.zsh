# Loads every tool's alias.zsh and Tab completion (_name files).
# New tools are picked up automatically.
for _tool_file in ${0:A:h}/*/alias.zsh(N); do
  fpath=(${_tool_file:h} $fpath)
  source "$_tool_file"
done

(( $+functions[compdef] )) || { autoload -Uz compinit && compinit -i; }

for _tool_file in ${0:A:h}/*/_*(N.); do
  autoload -Uz ${_tool_file:t}
  compdef ${_tool_file:t} ${${_tool_file:t}#_}
done
unset _tool_file
