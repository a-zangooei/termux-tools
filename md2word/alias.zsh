# A function, not an alias: zsh would complete an alias as "python".
unalias md2w 2>/dev/null
functions[md2w]="python ${(q)0:A:h}/md2word.py \"\$@\""

_md2w_inputs() {
  local -a commands
  commands=('config:choose styles (TUI)' 'styles:list the template styles')
  (( CURRENT == 1 || ${#words} == 2 )) && _describe -t commands command commands
  _files -g '*.(md|markdown)(-.)'
}
