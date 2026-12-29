# A function, not an alias: zsh would complete an alias as "python".
unalias slainfo 2>/dev/null
functions[slainfo]="python ${(q)0:A:h}/sla_info.py \"\$@\""
