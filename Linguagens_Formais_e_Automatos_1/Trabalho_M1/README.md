# BuscaPadraoWeb – Reconhecimento de IPv6 com AFD

Trabalho M1 da disciplina de Linguagens Formais e Autômatos — UNIVALI, Ciência da Computação.

## O que faz

O programa baixa o código HTML de três páginas sobre IPv6 e percorre o texto com um **autômato finito determinístico (AFD)** para encontrar endereços IPv6. Para cada página, mostra a URL e os endereços encontrados.

## Como o AFD foi montado

- **Alfabeto:** 23 símbolos, os dígitos hexadecimais (`0-9`, `a-f`, `A-F`) e o `:`.
- **Estados:** cada estado guarda quantos grupos já foram fechados, quantos dígitos foram lidos no grupo atual (1 a 4) e se a abreviação `::` já apareceu. Famílias de estados:
  - `q{n}_h{k}`: sem abreviação, `n` grupos fechados, `k` dígitos no grupo atual;
  - `q{n}_c`: sem abreviação, acabou de ler um `:`;
  - `qcc{m}`: acabou de ler o `::`, com `m` grupos antes dele;
  - `qA{m}_{n}_h{k}` e `qAc{m}_{n}`: depois da abreviação, com `n` grupos fechados depois dela.
- **Limites:** no máximo 8 grupos e uma única abreviação `::`. As transições que passariam desses limites não existem.
- **Tabela de transição:** matriz `matriz[estado][símbolo]`, com `-1` quando não há transição.
- **Varredura:** quando não há transição, o autômato volta ao estado inicial. Se o estado anterior era final, a sequência lida é guardada como IPv6 reconhecido.

## Estrutura

```
Trabalho_M1/
├── src/
│   ├── buscaweb/CapturaRecursosWeb.java   baixa o HTML de cada URL
│   └── buscapadraoweb/Main.java           monta o AFD e faz a varredura
├── nbproject/                             projeto do NetBeans
└── build.xml                              build do NetBeans (Ant)
```

## Como rodar

Precisa de internet, porque o programa baixa as páginas na hora.

**NetBeans:** abra a pasta `Trabalho_M1` como projeto e execute. A classe principal é `buscapadraoweb.Main`.

**Terminal** (dentro de `Trabalho_M1`):

```bash
javac -encoding UTF-8 -d build/classes src/buscaweb/*.java src/buscapadraoweb/*.java
java -cp build/classes buscapadraoweb.Main
```

As URLs analisadas ficam no início do `main`, em `Main.java`.
