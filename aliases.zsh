# Loads every tool's alias.zsh. New tools are picked up automatically.
for _tool_alias in ${0:A:h}/*/alias.zsh(N); do
  source "$_tool_alias"
done
unset _tool_alias
