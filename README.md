# Laboratório ESP32-WROOM e Raspberry Pi

Abra `Tutorial_ESP32_Raspberry.html` no navegador. O tutorial começa no firmware; utiliza as imagens Linux já prontas. Quem ainda não as gerou pode usar as imagens disponibilizadas pelo professor.

- `firmware_esp32/`: projeto ESP-IDF para ESP32-WROOM, REQ GPIO25 e ACK GPIO26.
- `ferramentas/capture.py`: captura pela USB-UART a 115200 baud e decodifica os dados.
- `imagens/`: diagrama de montagem em SVG e PNG.
- `requisitos-coleta.txt`: dependência do coletor.

Ative o ambiente ESP-IDF existente e execute dentro de `firmware_esp32`:

```sh
idf.py set-target esp32
idf.py build
idf.py -p /dev/ttyACM0 flash
```

## Configuração do Buildroot

As imagens Linux convencional e PREEMPT_RT utilizadas neste trabalho
foram compiladas a partir do Buildroot 2026.08.1, utilizando os arquivos
de configuração disponibilizados pelo professor.

Os arquivos utilizados estão disponíveis em `buildroot-config/`:

- `configs/rpi3_benchmark_arm64_nonrt_defconfig`: configuração Linux convencional.
- `configs/rpi3_benchmark_arm64_rt_defconfig`: configuração Linux PREEMPT_RT.
- `custom-scripts/linux-nonrt.fragment`: fragmento de configuração do kernel convencional.
- `custom-scripts/linux-rt.fragment`: fragmento de configuração do kernel PREEMPT_RT.

O código-fonte original do benchmark executado na Raspberry Pi está
disponível em:

https://github.com/crmoratelli/rpi_benchmark

As imagens compiladas e os demais arquivos do ambiente de compilação
do Buildroot não estão incluídos neste repositório.

## Resultados experimentais

Foram realizadas as quatro execuções experimentais (E1, E2, E3 e E4),
com 120.000 ofertas por condição, período de 5 ms e deadline de 3 ms.

Os dados coletados e os resultados da análise estão organizados em:

- `dados/`: dados experimentais das quatro execuções.
- `graficos/`: gráficos CCDF, estatísticas e resultados da análise.

Os gráficos e as métricas utilizados no relatório podem ser
reproduzidos utilizando os comandos apresentados anteriormente
neste README.

## Registros experimentais

A pasta `registros/` contém capturas de telas dos terminais
utilizados durante a realização dos experimentos, documentando
os procedimentos e as configurações disponíveis.

## Gráficos e tabela do relatório

Na raiz do pacote:

```sh
.venv/bin/python -m pip install -r requisitos-analise.txt
.venv/bin/python ferramentas/gerar_ccdf.py --e1 dados/E1-5ms-001 --e2 dados/E2-5ms-001 --e3 dados/E3-5ms-001 --e4 dados/E4-5ms-001 --saida graficos/relatorio-5ms-001
```

Use os identificadores reais e uma pasta de saída nova. Para análise parcial, informe apenas os casos disponíveis. O script produz comparações E1/E3 e E2/E4 em PNG, PDF e SVG, `estatisticas.csv`, os pontos de cada CCDF e `analise.json`. O aquecimento é excluído; respostas tardias são incluídas. Consulte as seções 8.2 e 8.3 do tutorial para interpretar as curvas, as taxas e as limitações.

Verificação no host com dados sintéticos (não são medições físicas):

```sh
.venv/bin/python testes/test_gerar_ccdf.py
```

Protocolo vigente: **T=5 ms, D=3 ms**. O aquecimento de 30 s usa 6.000 ofertas, e os 10 minutos de coleta usam 120.000 ofertas. Recompile e grave o firmware atualizado antes de coletar. UART 115200 baud, registros v2 de 48 bytes; o coletor e a análise mantêm suporte offline aos arquivos antigos, sem misturar protocolos.

## Perfil de interferência em E2 e E4

Use o mesmo perfil nos dois kernels: 4 workers de CPU (`matrixprod`), 4 de memória e **8 de cache**, mantendo SCHED_OTHER, nice 0 e afinidade 0–3. No stress-ng 0.15.07, `--vm-bytes 384M` é dividido entre os workers de memória.

```sh
chrt -o 0 taskset -c 0-3 stress-ng \
  --cpu 4 --cpu-method matrixprod \
  --vm 4 --vm-bytes 384M \
  --cache 8 --cache-no-affinity \
  --timeout 15m --metrics-brief \
  > "/tmp/$RUN_ID-stress.log" 2>&1 &
```

Defina `RUN_ID` conforme o caso antes de executar. O timeout de 15 minutos cobre os 30 s de aquecimento, os 10 minutos de coleta e a janela final de 1 s. Confira a memória no piloto e congele o perfil antes das coletas principais. O procedimento completo está na seção 7.3 do tutorial.
