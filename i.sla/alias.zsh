# A function, not an alias: zsh would complete an alias as "python".
unalias i.sla 2>/dev/null
functions[i.sla]="python ${(q)0:A:h}/i.sla.py \"\$@\""
