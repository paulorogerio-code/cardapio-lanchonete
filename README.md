# Cardápio eletrônico de lanchonete

Sistema simples para lanchonete de bairro sair do caderno sem virar
refém de mensalidade. Cardápio, pedido por mesa ou balcão, conta,
fechamento e relatório do dia para o proprietário. Python e SQLite,
sem instalar biblioteca nenhuma.

Projeto de professor de Desenvolvimento de Sistemas, feito para aluno
copiar, entender e variar: padaria, pizzaria, marmita, açaí.

## Três acessos, cada um vê só o que deve

- **Master, proprietário:** tudo. Cadastro, preço, esgotado,
  cancelamento, relatório do dia, item mais pedido, horário de pico e
  ticket médio.
- **Serviço, atendente e cozinha:** pedido, mesa, observação e conta
  do cliente. Sem relatório de gestão.
- **Cliente, dados abertos:** cardápio disponível, preço, descrição e
  a própria conta. Item esgotado some do cardápio.

Senha guardada com hash e sal, nunca texto puro no banco. As senhas do
exemplo são de demonstração e devem ser trocadas antes de qualquer uso
de verdade.

## Regras que o sistema respeita

- Item esgotado não entra em pedido novo e some do cardápio do cliente.
- Preço fica guardado no pedido na hora da venda. Mudar o cardápio
  amanhã não muda a conta de ontem.
- Taxa de serviço de 10 por cento é opcional, cliente pode recusar.
- Pedido fechado não recebe item. Cancelamento exige motivo e fica
  registrado, não é apagado.
- Fechamento por Pix, cartão ou dinheiro, com horário registrado.
- Relatório de gestão só com senha master.

## Como rodar

Precisa de Python 3.10 ou mais novo. No Windows, o comando costuma ser
`python` em vez de `python3`.

```bash
python3 cardapio.py exemplo
python3 cardapio.py cardapio
python3 cardapio.py relatorio --senha master123
python3 -m unittest discover -s testes
```

O exemplo cria cardápio fictício, dois pedidos fechados no almoço e um
aberto à noite, com açaí esgotado para mostrar o item sumindo do
cardápio. Senhas de demonstração: master `master123`, serviço
`servico123`.

## Caminho de evolução, upgrade conforme o cliente pede

Versão base é esta. O resto entra só quando o proprietário pedir, com
treinamento junto, porque função nova sem dono sabendo usar volta para
o caderno.

1. **Gestão de venda:** item por faixa de horário, pares que saem
   juntos para montar combo, item parado, dia da semana e comparação
   de semana. Dono decide estoque, escala e promoção pelo número, não
   pela memória.
2. **Estoque e custo:** matéria-prima, ficha técnica por item, baixa
   automática na venda, custo e lucro por item, alerta de estoque
   acabando, desperdício e ponto de equilíbrio.
3. **Cliente conectado:** cardápio por QR code na mesa, pedido pelo
   WhatsApp caindo na mesma cozinha, acompanhamento por status,
   delivery com taxa por bairro e fidelidade. WhatsApp oficial de
   empresa tem custo e regra da Meta; automação não oficial corre
   risco de bloquear o número.
4. **RH:** cadastro, escala montada pelo horário de pico, ponto,
   falta, hora extra, comissão calculada do pedido registrado, custo
   da folha comparado com faturamento e aviso de férias e documento
   vencendo. Folha oficial continua com o contador.

## Cuidados

Dado real de venda, custo e funcionário nunca vai para o GitHub. No
repositório entram código e exemplo fictício. Banco local precisa de
cópia de segurança diária. QR code de pagamento na mesa pode ser
trocado por golpista, confira o nome do recebedor ou pague no caixa.

## Para o aluno variar

Troque o contexto e pelo menos uma regra: padaria com encomenda de
bolo, pizzaria com meio a meio, marmita com tamanho P, M e G, açaí
com adicional pago. Documente o que mudou e por quê. Copiar sem mudar
nada não vira projeto seu.
