# A function, not an alias: zsh would complete an alias as "python".
unalias i.dotx 2>/dev/null
functions[i.dotx]="python ${(q)0:A:h}/i.dotx.py \"\$@\""
