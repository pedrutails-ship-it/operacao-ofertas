# Processo padrão: vídeos do perfil (thepoddaddy → versão BR)

O usuário é dono dos vídeos. Para cada vídeo enviado, entregar SEMPRE:

1. **Vídeo sem legenda** (`<slug>_sem_legenda.mp4`): sem legenda queimada, sem áudio, só as imagens.
   - `python3 conteudo/poddaddy/ferramentas/remover_legenda.py entrada.mp4 saida_bruta.mp4`
     (detecta a caixa preta da legenda por quadro e preenche; região de busca x 10–560, y 865–995 em 720×1280; se a caixa estiver mais alta ou mais baixa, passe o centro y como 3º argumento, ex.: `... orig.mp4 bruto.mp4 887` para caixa em ~854–920)
   - Depois reduzir: `ffmpeg -i saida_bruta.mp4 -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -movflags +faststart -an <slug>_sem_legenda.mp4`
   - Manter a marca d'água lateral, salvo pedido contrário. Conferir com uma folha de quadros se não sobrou texto.
2. **Narração traduzida para pt-BR** (`voiceover_pt.txt`): roteiro lido das legendas quadro a quadro (o ambiente não baixa modelos de transcrição), tradução natural, números por extenso, reticências para pausas.
3. **Narração dividida em partes de menos de 500 caracteres** (limite do ElevenLabs do usuário), quebrando entre frases:
   `python3 conteudo/poddaddy/ferramentas/dividir_voiceover.py conteudo/poddaddy/<slug>/voiceover_pt.txt`
   Entregar as partes no chat, cada uma num bloco para copiar.

4. **Título + legenda do post do Instagram** (`post.md`): título curto e chamativo; legenda breve e objetiva (2–3 linhas, uma pergunta para gerar comentário, poucas hashtags). Sem afirmar como fato o que o vídeo trata como hipótese.

Pasta de cada vídeo: `conteudo/poddaddy/<slug>/`. Os vídeos não vão para o git (`.gitignore`); o texto vai. O vídeo é enviado ao usuário como arquivo.
Avisar se o roteiro tiver afirmação factual duvidosa.
