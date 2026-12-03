# Projeto Final M3 – Classificação de Imagens com Upscaling
Disciplina: Processamento de Imagens — UNIVALI, Curso de Ciência da Computação
Professor: Felipe Viel
Autores: Eduardo F. Johannsen, Kauan D. Leal e Thiago Y. H. Pacheco
Entrega: 07/12/2026

## Repositório
[github.com/EduardoFabeniJohannsen/Ciencia_da_Computacao_UNIVALI – Trabalho_M3](https://github.com/EduardoFabeniJohannsen/Ciencia_da_Computacao_UNIVALI/tree/main/Processamento_de_Imagens/Trabalho_M3)

## Links do Colab
- [Notebook 1 – Dados, pré-processamento e upscaling](https://colab.research.google.com/drive/1GY3_Wn4FnlhvuwRUdbPHhoBM07PpIEHv?usp=sharing)
- [Notebook 2 – Treino, avaliação e inferência](https://colab.research.google.com/drive/1-szk27dVfb0cb5rWA04isq5ZG1-4BktX?usp=sharing)
- [Notebook 3 – Modelo para a webcam](https://colab.research.google.com/drive/1zZmjY_R-cE-erPzE4OdkbLmovIJuB0oq?usp=sharing)

## Objetivo

Verificar se aumentar imagens pequenas (upscaling) melhora a classificação com uma CNN.
Dataset: **CIFAR-10** (60.000 imagens 32×32, 10 classes, 50.000 de treino e 10.000 de teste).
Foram comparadas três versões do dataset, treinadas com **a mesma rede e os mesmos hiperparâmetros**:

| Variante | Entrada da rede | Upscaling |
|---|---|---|
| A | 32×32 | nenhum |
| B | 96×96 | bicúbico (OpenCV) |
| C | 96×96 | super-resolução ESPCN (OpenCV `dnn_superres`) |

## Estrutura da pasta

```
Trabalho_M3/
├── resumo.MD                          este arquivo
├── Relatorio_Projeto_Final_M3.pdf     relatório final
├── notebooks/
│   ├── M3_01_dados_preprocessamento_upscaling.ipynb   dados, filtros, upscaling e cache
│   ├── M3_02_treino_avaliacao.ipynb                   treino A/B/C, avaliação e inferência
│   └── M3_03_modelo_webcam.ipynb                      modelo B_robusto e teste de estresse
├── figuras/                           figuras e tabelas geradas pelos notebooks
└── webcam/                            classificação ao vivo (extra), roda em CPU
    ├── webcam.py
    ├── requirements.txt
    ├── rodar_webcam.bat
    ├── modelos/                       5 modelos .keras + resultados.json
    ├── modelos_sr/                    ESPCN_x3.pb e FSRCNN_x3.pb
    └── capturas/                      telas salvas durante os testes
```

## Pipeline

```
imagem 32×32 → upscaling ×3 (96×96) → CLAHE (canal L do LAB) → unsharp mask → EfficientNetB0 → 10 classes
```

- **Pré-processamento:** CLAHE (contraste local, limite 2,0) e unsharp mask (realce de bordas). Aplicados depois do upscaling, porque em 32×32 as janelas ficam pequenas demais.
- **Upscaling ×3:** a EfficientNetB0 reduz a imagem 32 vezes. Em 32×32 sobra 1×1 pixel no último mapa; em 96×96 sobram 3×3.
- **Modelo:** EfficientNetB0 pré-treinada na ImageNet (transfer learning) + Dropout 0,3 + Dense(10).
  - Fase 1: só a cabeça, 3 épocas, taxa 1e-3.
  - Fase 2: fine-tuning da rede inteira com BatchNormalization congelada, até 12 épocas, taxa 1e-4.
  - Aumento de dados: espelhamento e translação. Parada antecipada na validação.
- **Divisão:** 20.000 imagens de treino (2.000 por classe), 10% delas para validação, e as 10.000 de teste completas.

## Resultados

### Classificação (teste com 10.000 imagens)

| Variante | Entrada | Upscaling | Filtros | Acurácia de teste |
|---|---|---|---|---|
| A_original | 32×32 | nenhum | CLAHE + unsharp | 78,66% |
| B_bicubico | 96×96 | bicúbico | CLAHE + unsharp | **94,00%** |
| C_espcn | 96×96 | ESPCN | CLAHE + unsharp | 93,44% |
| C_espcn_semfiltro | 96×96 | ESPCN | nenhum | 93,86% |
| B_robusto (webcam)* | 32×32 → 96×96 interno | bicúbico (na rede) | nenhum | **95,73%** |

\* Modelo extra para a webcam: 45.000 imagens de treino, upscaling bicúbico como camada da rede e aumento de dados forte (zoom para fora, rotação, brilho e contraste). Não entra na comparação A/B/C.

### Qualidade do upscaling (imagem reduzida 3× e reconstruída)

| Método | PSNR (dB) | SSIM | Tempo por imagem |
|---|---|---|---|
| Bicúbico | 22,88 | 0,769 | 0,08 ms |
| ESPCN | 22,35 | 0,733 | 1,43 ms |
| FSRCNN | 22,42 | 0,739 | 2,28 ms |

### Teste de estresse (imagens de teste modificadas para simular a webcam)

| Condição | B_bicubico | B_robusto |
|---|---|---|
| original | 94,00% | 95,73% |
| objeto ocupando 70% | 79,77% | **90,28%** |
| objeto ocupando 50% | 40,21% | **64,11%** |
| escuro (brilho × 0,5) | 93,23% | 94,58% |
| lavado (contraste ÷ 2) | 92,41% | 94,54% |

## Conclusões

- **Upscaling:** +15 pontos de acurácia (78,66% → 94,00%). O ganho vem do **tamanho** da entrada, adequado a uma rede pré-treinada em imagens grandes.
- **Bicúbico × ESPCN:** empataram na classificação (diferença de 0,56 ponto, dentro da margem de erro de ±0,47). O bicúbico também teve PSNR e SSIM maiores e é cerca de 18 vezes mais rápido. As redes de super-resolução foram treinadas em fotos de alta qualidade, e o CIFAR-10 já nasce pequeno e comprimido.
- **Filtros (CLAHE + unsharp):** sem efeito mensurável. Sem eles, o ESPCN fez 93,86%, contra 93,44% com eles.
- **Classes:** a maior confusão é gato × cachorro (10% dos gatos viram cachorro no B_bicubico). O upscaling mais ajudou em pássaro (+26,3 pontos), gato (+25,7) e cervo (+21,1).
- **Objeto pequeno:** é o ponto fraco. Com o objeto ocupando metade da imagem, o B_bicubico cai para 40%. O B_robusto, treinado com zoom para fora, mantém 64%.
- **Webcam:** o modelo acerta melhor com o objeto grande no quadrado, de lado e com fundo simples. Objeto pequeno sobre fundo liso é confundido com avião ou navio, porque no CIFAR-10 fundo liso costuma ser céu ou mar.

## Como rodar

### Notebooks (Google Colab)

1. Rode na ordem: **01 → 02 → 03**.
2. Os notebooks 02 e 03 precisam de **GPU T4** (*Ambiente de execução → Alterar o tipo de ambiente de execução*).
3. Os arquivos ficam no Google Drive, em `MyDrive/PDI_M3/` (cache, modelos e figuras). Modelos já treinados são carregados, sem treinar de novo.
4. Se o Colab instalar o `opencv-contrib-python` na primeira célula, reinicie a sessão e rode de novo.

### Webcam (Windows, CPU)

1. Requisito: Python 3.10 a 3.12 instalado e no PATH.
2. Dê dois cliques em `webcam/rodar_webcam.bat`. Na primeira vez ele cria o ambiente `.venv` e instala as dependências (alguns minutos).
3. Teclas:

| Tecla | Ação |
|---|---|
| ESPAÇO | congela a foto e classifica / volta ao vivo |
| V | troca o modelo |
| + / − | diminui / aumenta o quadrado (zoom) |
| T | liga/desliga o TTA (média de 6 versões da imagem) |
| S | salva a tela em `capturas/` |
| Q / ESC | sai |

4. Para acertar mais: objeto ocupando o quadrado inteiro, de lado, com fundo simples e luz de frente.
5. Tudo o que acontece fica registrado em `webcam/webcam_log.txt`.

## Observações

- Os notebooks desta pasta são as versões executadas, com todas as saídas e gráficos.
- Os modelos `.keras` têm cerca de 47 MB cada, abaixo do limite de 100 MB por arquivo do GitHub.
