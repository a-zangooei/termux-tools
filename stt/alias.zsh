# A function, not an alias: zsh would complete an alias as "python".
unalias stt 2>/dev/null
functions[stt]="python ${(q)0:A:h}/stt_prepare.py \"\$@\""
