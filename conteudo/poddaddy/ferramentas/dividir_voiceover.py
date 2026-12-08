"""Divide o voiceover em partes de até 480 caracteres, sempre quebrando entre parágrafos.
Uso: python3 dividir_voiceover.py voiceover_pt.txt  -> gera voiceover_pt_partes.txt ao lado."""
import sys, pathlib
src = pathlib.Path(sys.argv[1])
paras = [p.strip() for p in src.read_text().split("\n\n") if p.strip()]
chunks, cur = [], ""
for p in paras:
    cand = f"{cur}\n\n{p}" if cur else p
    if len(cand) <= 480:
        cur = cand
    else:
        chunks.append(cur); cur = p
chunks.append(cur)
out = src.with_name(src.stem + "_partes.txt")
out.write_text("".join(f"===== PARTE {i} ({len(c)} caracteres) =====\n{c}\n\n" for i, c in enumerate(chunks, 1)))
print(out.read_text())
