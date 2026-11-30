# Vita Performance Lab R8 — testes no hardware real

Base original: f2808969d0746adbca7527500d3d26ef93b3d585 (VuRec ativado por padrão). A branch R1–R7 permanece separada; não confundir a baseline R8 com uma fusão das otimizações locais. Não é uma release oficial.

## Objetivo
Comparar o JIT VU original, VuRec ARM/NEON e seus passes, Tier2 nativo/interpretado, sincronização VU1, threads IOP/SPU, cache JIT, GS, DMA e prefetch. O interpretador IR do VuRec é referência de verificação no host; não é um seletor de execução do EE no Vita. O modo VU verify compara o ARM com o JIT, não é candidato a FPS.

## Teste inicial (um VPK)
1. Instale o VPK de Actions da branch lab/vita-performance-r8. Anote o SHA do build. Não misture save states ou caches incompatíveis entre builds; faça backup dos saves/configurações. Use somente imagens de jogos próprias. 
2. No PC com Python 3.10+, execute:
```sh
python3 tools/vita_perf_lab.py generate runs/black --game 'ux0:data/VitaPS2/games/Black.iso' --scene black-intro --build SHA_DO_VPK --group quick --seconds 90 --warmup 20 --repeats 2
```
3. Ajuste o caminho à ISO real. Feche completamente o emulador antes de cada caso. Arquive os logs antigos (perf.csv, log.txt, selftest.txt, vurec_summary.txt, vurec_verify.txt, crash dumps) e remova apenas as cópias antigas desses logs do diretório do emulador para evitar resultados obsoletos. Copie o autostart.txt do caso para ux0:data/VitaPS2/autostart.txt pelo VitaShell. Abra o app; o autostart é consumido automaticamente. Use o mesmo relógio, alimentação, cena, dispositivo e estado do cache. Não compare cenas diferentes ou frameskip diferente. Se necessário, use --load-state apenas para um estado compatível do mesmo build.
4. Ao finalizar, copie perf.csv e os logs novos para a pasta numerada do caso. Capture screenshots e anote falhas de áudio, gráficos, cutscene, progresso e travamentos. Opcionalmente use ferramentas vitalab existentes para transporte, quando disponíveis. Não altere outras configurações durante a rodada.
5. Apenas depois de verificar visualmente cada execução, escreva review.json na pasta do caso, com os valores reais:
```json
{"scene":"black-intro","build":"SHA_DO_VPK","graphics_ok":true,"audio_ok":true,"progress_ok":true,"no_crash":true}
```
6. Execute:
```sh
python3 tools/vita_perf_lab.py summarize runs/black
```
summary.json contém FPS de jogo (não FPS da interface), p10, amostras zero, mediana de telemetria e pares revisados. Resultados incompletos, sem revisão, frequência ausente/instável ou diagnósticos não entram no ranking. Exige dois pares revisados por variante. O ranking é uma triagem, não aprovação automática; confirme temperatura, áudio, gráficos, estabilidade e repita mais vezes.

## Rodadas
- quick: JIT legado versus VuRec, scheduler e chaining; começar com Black e depois SH2 quando disponível.
- movies: Black e Toy Story 3, cutscene e sincronismo A/V; Guitar Hero exige revisão do áudio e timing.
- ee: Tier2, safe JIT, regiões, cache e ciclos (modo 75% diagnóstico; não comparar como ganho real sem validar tempo do jogo).
- threads: afinidade e concorrência por VU1/SPU/IOP usando seletores existentes. Não força o núcleo reservado do sistema.
- memory: cache de texturas e prefetch DMA/VIF/GS.
- gs: GPU versus software (diagnóstico).
- vu: passes do novo recompilador, modo verify separado.

Cada variante é comparada ao baseline intercalado. A maioria dos parâmetros permanece no perfil/configuração do jogo, portanto mantenha os mesmos arquivos de configuração em todos os casos. Cache quente e frio são rodadas separadas; não apague saves nem cache sem backup. Não use frameskip para inflar FPS. Nenhuma recomendação é aplicada automaticamente.

## Critério de promoção
Repetir no mínimo 3 pares em mais de uma cena; exigir ganho consistente, sem regressão de áudio, imagens, progressão ou crashes, e testes de correção do host/ARM. Registrar temperatura, relógio e memória. QEMU valida código ARM, não substitui benchmark físico. O laboratório não contém ISOs, BIOS ou dados pessoais; logs ficam locais até o usuário optar por compartilhar.
