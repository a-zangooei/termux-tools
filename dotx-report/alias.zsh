# A function, not an alias: zsh would complete an alias as "python".
unalias dotx 2>/dev/null
functions[dotx]="python ${(q)0:A:h}/dotx_report.py \"\$@\""
