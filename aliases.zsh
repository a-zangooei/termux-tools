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

# Typing "-" after one of these tools lists its flags without pressing Tab.
typeset -ga _tool_names
_tool_names=(${${(f)"$(print -l ${0:A:h}/*/_*(N.:t))"}#_})

_tools_dash() {
  zle self-insert
  [[ $LBUFFER == *' '(-|--) ]] || return 0
  local word command
  for word in ${(z)LBUFFER}; do
    case $word in
      (';'|'|'|'||'|'&&'|'&') command= ;;
      (*) : ${command:=$word} ;;
    esac
  done
  (( ${_tool_names[(Ie)$command]} )) && zle list-choices
}
if [[ -o interactive ]]; then
  zle -N _tools_dash
  bindkey -- '-' _tools_dash
fi
unset _tool_file
