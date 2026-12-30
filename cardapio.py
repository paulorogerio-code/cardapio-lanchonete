#!/usr/bin/env python3
"""Cardápio eletrônico de lanchonete, versão base.

Três acessos: master do proprietário, serviço para atendente e cozinha,
cliente só com cardápio e a própria conta. Pedido por mesa ou balcão,
conta com taxa opcional, fechamento por Pix, cartão ou dinheiro e
relatório do dia para o proprietário.

Uso:
    python3 cardapio.py exemplo
    python3 cardapio.py cardapio
    python3 cardapio.py relatorio --senha master123
"""

import argparse
import hashlib
import hmac
import os
import sqlite3
import sys
from datetime import datetime

BANCO_PADRAO = "lanchonete.db"
SENHA_MASTER_EXEMPLO = "master123"
SENHA_SERVICO_EXEMPLO = "servico123"
TAXA_SERVICO = 0.10
FORMAS_PAGAMENTO = {"pix", "cartao", "dinheiro"}


def conectar(banco=BANCO_PADRAO):
    conn = sqlite3.connect(banco)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS acesso (
            papel TEXT PRIMARY KEY,
            senha_hash TEXT NOT NULL,
            sal TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS item (
            codigo TEXT PRIMARY KEY,
            categoria TEXT NOT NULL,
            nome TEXT NOT NULL,
            descricao TEXT NOT NULL DEFAULT '',
            preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
            disponivel INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS pedido (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mesa TEXT NOT NULL,
            aberto_em TEXT NOT NULL,
            fechado_em TEXT,
            status TEXT NOT NULL DEFAULT 'aberto',
            forma_pagamento TEXT,
            taxa INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS pedido_item (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedido(id),
            item_codigo TEXT NOT NULL REFERENCES item(codigo),
            quantidade INTEGER NOT NULL CHECK (quantidade > 0),
            preco_centavos INTEGER NOT NULL,
            observacao TEXT NOT NULL DEFAULT '',
            cancelado INTEGER NOT NULL DEFAULT 0,
            motivo_cancelamento TEXT NOT NULL DEFAULT ''
        );
        """
    )
    return conn


def _hash_senha(senha, sal):
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 100_000).hex()


def definir_senha(conn, papel, senha):
    sal = os.urandom(16).hex()
    conn.execute(
        "INSERT OR REPLACE INTO acesso (papel, senha_hash, sal) VALUES (?, ?, ?)",
        (papel, _hash_senha(senha, sal), sal),
    )
    conn.commit()


def conferir_senha(conn, papel, senha):
    linha = conn.execute("SELECT senha_hash, sal FROM acesso WHERE papel = ?", (papel,)).fetchone()
    if linha is None or senha is None:
        return False
    return hmac.compare_digest(linha["senha_hash"], _hash_senha(senha, linha["sal"]))


def exigir_master(conn, senha):
    if not conferir_senha(conn, "master", senha):
        raise PermissionError("acesso de proprietário exige senha master")


def exigir_servico_ou_master(conn, senha):
    if not (conferir_senha(conn, "master", senha) or conferir_senha(conn, "servico", senha)):
        raise PermissionError("acesso de serviço exige senha de serviço ou master")


def cadastrar_item(conn, codigo, categoria, nome, preco_reais, descricao=""):
    conn.execute(
        "INSERT OR REPLACE INTO item (codigo, categoria, nome, descricao, preco_centavos) VALUES (?, ?, ?, ?, ?)",
        (codigo, categoria, nome, descricao, round(preco_reais * 100)),
    )
    conn.commit()


def marcar_esgotado(conn, codigo, esgotado=True):
    conn.execute("UPDATE item SET disponivel = ? WHERE codigo = ?", (0 if esgotado else 1, codigo))
    conn.commit()


def cardapio_publico(conn):
    """Visão do cliente: só item disponível, preço e descrição."""
    return conn.execute(
        "SELECT codigo, categoria, nome, descricao, preco_centavos FROM item WHERE disponivel = 1 ORDER BY categoria, nome"
    ).fetchall()


def abrir_pedido(conn, mesa, quando=None):
    aberto = conn.execute(
        "SELECT id FROM pedido WHERE mesa = ? AND status = 'aberto'", (mesa,)
    ).fetchone()
    if aberto:
        return aberto["id"]
    quando = quando or datetime.now().isoformat(timespec="seconds")
    cur = conn.execute("INSERT INTO pedido (mesa, aberto_em) VALUES (?, ?)", (mesa, quando))
    conn.commit()
    return cur.lastrowid


def adicionar_item(conn, pedido_id, codigo, quantidade=1, observacao=""):
    pedido = conn.execute("SELECT status FROM pedido WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None:
        raise ValueError("pedido não encontrado")
    if pedido["status"] != "aberto":
        raise ValueError("pedido fechado não recebe item")
    item = conn.execute("SELECT preco_centavos, disponivel FROM item WHERE codigo = ?", (codigo,)).fetchone()
    if item is None:
        raise ValueError("item não encontrado")
    if not item["disponivel"]:
        raise ValueError("item esgotado não entra em pedido novo")
    # Preço guardado na hora da venda: mudar o cardápio amanhã não muda a conta de ontem.
    conn.execute(
        "INSERT INTO pedido_item (pedido_id, item_codigo, quantidade, preco_centavos, observacao) VALUES (?, ?, ?, ?, ?)",
        (pedido_id, codigo, quantidade, item["preco_centavos"], observacao),
    )
    conn.commit()


def cancelar_item(conn, pedido_item_id, motivo):
    if not motivo.strip():
        raise ValueError("cancelamento exige motivo")
    conn.execute(
        "UPDATE pedido_item SET cancelado = 1, motivo_cancelamento = ? WHERE id = ?",
        (motivo, pedido_item_id),
    )
    conn.commit()


def conta(conn, pedido_id, com_taxa=True):
    linhas = conn.execute(
        """
        SELECT i.nome, pi.quantidade, pi.preco_centavos, pi.observacao
        FROM pedido_item pi JOIN item i ON i.codigo = pi.item_codigo
        WHERE pi.pedido_id = ? AND pi.cancelado = 0 ORDER BY pi.id
        """,
        (pedido_id,),
    ).fetchall()
    subtotal = sum(l["quantidade"] * l["preco_centavos"] for l in linhas)
    taxa = round(subtotal * TAXA_SERVICO) if com_taxa else 0
    return {"linhas": linhas, "subtotal": subtotal, "taxa": taxa, "total": subtotal + taxa}


def fechar_pedido(conn, pedido_id, forma_pagamento, com_taxa=True, quando=None):
    if forma_pagamento not in FORMAS_PAGAMENTO:
        raise ValueError("forma de pagamento: pix, cartao ou dinheiro")
    pedido = conn.execute("SELECT status FROM pedido WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None or pedido["status"] != "aberto":
        raise ValueError("só pedido aberto pode fechar")
    resultado = conta(conn, pedido_id, com_taxa=com_taxa)
    quando = quando or datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "UPDATE pedido SET status = 'fechado', fechado_em = ?, forma_pagamento = ?, taxa = ? WHERE id = ?",
        (quando, forma_pagamento, 1 if com_taxa else 0, pedido_id),
    )
    conn.commit()
    return resultado


def relatorio_dia(conn, senha_master, data=None):
    exigir_master(conn, senha_master)
    data = data or datetime.now().date().isoformat()
    pedidos = conn.execute(
        "SELECT id, taxa FROM pedido WHERE status = 'fechado' AND date(fechado_em) = ?", (data,)
    ).fetchall()
    total = 0
    for pedido in pedidos:
        total += conta(conn, pedido["id"], com_taxa=bool(pedido["taxa"]))["total"]
    mais_pedidos = conn.execute(
        """
        SELECT i.nome, SUM(pi.quantidade) AS qtd
        FROM pedido_item pi
        JOIN item i ON i.codigo = pi.item_codigo
        JOIN pedido p ON p.id = pi.pedido_id
        WHERE pi.cancelado = 0 AND p.status = 'fechado' AND date(p.fechado_em) = ?
        GROUP BY i.nome ORDER BY qtd DESC, i.nome
        """,
        (data,),
    ).fetchall()
    por_hora = conn.execute(
        """
        SELECT strftime('%H', aberto_em) AS hora, COUNT(*) AS pedidos
        FROM pedido WHERE date(aberto_em) = ? GROUP BY hora ORDER BY pedidos DESC, hora
        """,
        (data,),
    ).fetchall()
    ticket = total // len(pedidos) if pedidos else 0
    return {
        "data": data,
        "pedidos_fechados": len(pedidos),
        "total_centavos": total,
        "ticket_medio_centavos": ticket,
        "mais_pedidos": mais_pedidos,
        "pico": por_hora[0] if por_hora else None,
    }


def reais(centavos):
    return f"R$ {centavos / 100:.2f}".replace(".", ",")


def montar_exemplo(conn):
    definir_senha(conn, "master", SENHA_MASTER_EXEMPLO)
    definir_senha(conn, "servico", SENHA_SERVICO_EXEMPLO)
    cadastrar_item(conn, "L01", "Lanches", "X-salada", 22.00, "pão, hambúrguer, queijo, alface e tomate")
    cadastrar_item(conn, "L02", "Lanches", "X-bacon", 26.00, "pão, hambúrguer, queijo e bacon")
    cadastrar_item(conn, "B01", "Bebidas", "Refrigerante lata", 6.00)
    cadastrar_item(conn, "B02", "Bebidas", "Suco natural", 10.00)
    cadastrar_item(conn, "S01", "Sobremesas", "Açaí 300 ml", 16.00)
    marcar_esgotado(conn, "S01")
    hoje = datetime.now().date().isoformat()
    mesa3 = abrir_pedido(conn, "mesa 3", quando=f"{hoje}T12:15:00")
    adicionar_item(conn, mesa3, "L01", 2, "um sem cebola")
    adicionar_item(conn, mesa3, "B01", 2)
    fechar_pedido(conn, mesa3, "pix", com_taxa=True, quando=f"{hoje}T13:02:00")
    balcao = abrir_pedido(conn, "balcão", quando=f"{hoje}T12:40:00")
    adicionar_item(conn, balcao, "L02", 1)
    adicionar_item(conn, balcao, "B02", 1)
    fechar_pedido(conn, balcao, "cartao", com_taxa=False, quando=f"{hoje}T13:05:00")
    mesa5 = abrir_pedido(conn, "mesa 5", quando=f"{hoje}T19:20:00")
    adicionar_item(conn, mesa5, "L01", 1)
    adicionar_item(conn, mesa5, "B01", 1)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Cardápio eletrônico de lanchonete")
    parser.add_argument("--banco", default=BANCO_PADRAO)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("exemplo")
    sub.add_parser("cardapio")
    rel = sub.add_parser("relatorio")
    rel.add_argument("--senha", required=True)
    args = parser.parse_args(argv)
    conn = conectar(args.banco)
    try:
        if args.comando == "exemplo":
            montar_exemplo(conn)
            print("Exemplo pronto: senhas de demonstração master123 e servico123. Troque antes de usar de verdade.")
        elif args.comando == "cardapio":
            for item in cardapio_publico(conn):
                print(f"{item['codigo']}  {item['nome']}  {reais(item['preco_centavos'])}  {item['descricao']}")
        elif args.comando == "relatorio":
            r = relatorio_dia(conn, args.senha)
            print(f"Relatório de {r['data']}: {r['pedidos_fechados']} pedidos fechados, total {reais(r['total_centavos'])}, ticket médio {reais(r['ticket_medio_centavos'])}")
            for linha in r["mais_pedidos"]:
                print(f"  {linha['nome']}: {linha['qtd']}")
            if r["pico"]:
                print(f"Horário de pico: {r['pico']['hora']}h, {r['pico']['pedidos']} pedidos")
    except (ValueError, PermissionError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
