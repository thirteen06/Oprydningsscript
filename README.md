cat > README.md << 'EOF'
# Downloads Sorter (Python)

Et lille script der rydder op i min "Downloads"-mappe:
- flytter filer efter endelser (Billeder, PDF, Designfiler m.m.)
- kigger rekursivt i undermapper
- parkerer installere/fonts i _Slettes
- kan sende “trash”-typer til en særskilt mappe
- kan slette tomme mapper
- DRY_RUN = True for test, False for rigtig kørsel

## Kørsel
1) Redigér stien i koden hvis du vil pege på en testmappe.
2) Kør: `python3 v3_move_files.py`
3) Start med `DRY_RUN = True`.

## Bemærk
- Tjek altid output i DRY_RUN før du flytter/sletter rigtigt.
EOF
