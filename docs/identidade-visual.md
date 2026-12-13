# Identidade visual — Grafite e lima

## Tokens de interface

Os valores base ficam em `src/frontend/src/styles.css`. `src/frontend/tailwind.config.js` expõe os mesmos tokens como cores semânticas para Tailwind e os componentes locais no padrão shadcn/ui.

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--background` | `#F6F7F2` | `#0E100F` | Fundo da aplicação |
| `--surface` | `#FFFFFF` | `#191D1B` | Cards, campos e menus |
| `--border` | `#E1E5DA` | `#2C322E` | Separadores e contornos de superfície |
| `--text` | `#171C18` | `#F0F3EC` | Texto principal |
| `--text-secondary` | `#55605A` | `#A7B0A9` | Texto de apoio, sempre com pelo menos 12 px |
| `--primary` | `#23302A` | `#B8E54A` | Ações principais e identidade |
| `--primary-foreground` | `#FFFFFF` | `#0E100F` | Texto sobre ações principais |
| `--highlight` | `#7FA51C` | `#E4F7A8` | Decoração, progresso e destaques visuais |
| `--lime-text` | `#4F6B0F` | `#B8E54A` | Lima com contraste para texto, foco e ícones |
| `--income` | `#1E7F4F` | `#5FD39A` | Receitas, sempre acompanhadas de sinal ou ícone |
| `--expense` | `#B8442F` | `#FF8A73` | Despesas e erros, sempre acompanhadas de sinal ou ícone |
| `--warning` | `#8A5A00` | `#F2C75C` | Alertas e itens agendados |

## Tokens derivados

`--surface-muted`, `--surface-hover`, `--accent-soft`, `--income-soft`, `--expense-soft`, `--warning-soft`, `--transfer-soft`, `--control-border`, `--focus-ring`, `--overlay` e os tokens de sombra são derivados dos valores base com `color-mix()`. `--control-border` fornece contraste de controle; `--border` permanece suave nos contornos de cards. A lima de destaque não é usada como texto pequeno no tema claro.

As séries de gráficos usam `--chart-series-1` a `--chart-series-4` (receita, despesa, lima legível e alerta). Categorias são identificadas também pelo nome; receita e despesa mantêm sinal e ícone além da cor.

## Temas e preferência

O tema salvo é `light`, `dark` ou `system`; `system` é o padrão e acompanha `prefers-color-scheme` em tempo real. Um script síncrono no `<head>` aplica a preferência local antes da montagem do React. Depois da autenticação, a preferência do usuário no backend é carregada e sincronizada com `localStorage`. Atualizações são gravadas em `user_preferences` pela API autenticada e protegida por CSRF.

O seletor aparece junto a “Ocultar valores” e em Configurações. Usa ícones de sol, lua e monitor, navegação nativa por teclado e foco visível. As transições respeitam `prefers-reduced-motion`.

## Acessibilidade e responsividade

- Texto principal e secundário excedem 4,5:1 nos fundos correspondentes.
- Texto de receita, despesa, alerta, foco e lima para texto usa combinações com contraste AA; o token de destaque lima claro é reservado a detalhes que não dependem de cor para comunicar estado.
- Controles usam `--control-border` ou foco visível, e informação financeira conserva rótulos, sinais ou ícones.
- Textos de apoio têm mínimo de 12 px. O layout mantém navegação compacta em telas menores, uma coluna para configurações e cards empilhados em tablet e celular.
- O estado vazio do gráfico não desenha uma linha por trás da mensagem.
