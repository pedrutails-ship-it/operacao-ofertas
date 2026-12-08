"""Divide o voiceover no menor número de partes com menos de 500 caracteres (alvo: 3),
equilibrando o tamanho e quebrando sempre entre parágrafos (ou entre frases, se precisar).
Uso: python3 dividir_voiceover.py voiceover_pt.txt  -> gera voiceover_pt_partes.txt ao lado."""
import sys, re, math, pathlib
LIM = 495
src = pathlib.Path(sys.argv[1])
paras = [p.strip() for p in src.read_text().split("\n\n") if p.strip()]

def split(units, sep_after):
    # sep_after[i]: separador entre units[i] e units[i+1]
    def join(i, j):
        s = units[i]
        for k in range(i + 1, j):
            s += sep_after[k - 1] + units[k]
        return s
    n = len(units)
    total = len(join(0, n))
    for parts in range(max(1, math.ceil(total / LIM)), n + 1):
        # DP: minimiza o maior pedaço usando exatamente `parts` pedaços
        INF = float("inf")
        best = [[INF] * (n + 1) for _ in range(parts + 1)]
        cut = [[0] * (n + 1) for _ in range(parts + 1)]
        best[0][0] = 0
        for p in range(1, parts + 1):
            for j in range(1, n + 1):
                for i in range(p - 1, j):
                    L = len(join(i, j))
                    if L > LIM or best[p - 1][i] == INF:
                        continue
                    v = max(best[p - 1][i], L)
                    if v < best[p][j]:
                        best[p][j], cut[p][j] = v, i
        if best[parts][n] < INF:
            out, j = [], n
            for p in range(parts, 0, -1):
                i = cut[p][j]; out.append(join(i, j)); j = i
            return out[::-1]
    return None

chunks = split(paras, ["\n\n"] * len(paras))
if chunks is None or len(chunks) > 3:
    units, seps = [], []
    for pi, p in enumerate(paras):
        sents = re.split(r"(?<=[.?!])\s+", p)
        for si, s in enumerate(sents):
            units.append(s)
            seps.append(" " if si < len(sents) - 1 else "\n\n")
    alt = split(units, seps)
    if alt and (chunks is None or len(alt) < len(chunks)):
        chunks = alt
out = src.with_name(src.stem + "_partes.txt")
out.write_text("".join(f"===== PARTE {i} ({len(c)} caracteres) =====\n{c}\n\n" for i, c in enumerate(chunks, 1)))
print(out.read_text())
