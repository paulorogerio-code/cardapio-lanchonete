import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cardapio


class TestCardapio(unittest.TestCase):
    def setUp(self):
        self.conn = cardapio.conectar(":memory:")
        cardapio.montar_exemplo(self.conn)

    def test_esgotado_some_do_cardapio_e_nao_entra_em_pedido(self):
        codigos = [i["codigo"] for i in cardapio.cardapio_publico(self.conn)]
        self.assertNotIn("S01", codigos)
        pedido = cardapio.abrir_pedido(self.conn, "mesa 9")
        with self.assertRaises(ValueError):
            cardapio.adicionar_item(self.conn, pedido, "S01")

    def test_conta_com_taxa_e_sem_taxa(self):
        pedido = cardapio.abrir_pedido(self.conn, "mesa 7")
        cardapio.adicionar_item(self.conn, pedido, "L01", 2)
        cardapio.adicionar_item(self.conn, pedido, "B01", 2)
        com = cardapio.conta(self.conn, pedido, com_taxa=True)
        sem = cardapio.conta(self.conn, pedido, com_taxa=False)
        self.assertEqual(com["subtotal"], 5600)
        self.assertEqual(com["taxa"], 560)
        self.assertEqual(com["total"], 6160)
        self.assertEqual(sem["total"], 5600)

    def test_preco_guardado_na_venda(self):
        pedido = cardapio.abrir_pedido(self.conn, "mesa 8")
        cardapio.adicionar_item(self.conn, pedido, "L01", 1)
        cardapio.cadastrar_item(self.conn, "L01", "Lanches", "X-salada", 30.00)
        self.assertEqual(cardapio.conta(self.conn, pedido, com_taxa=False)["total"], 2200)

    def test_relatorio_exige_master(self):
        with self.assertRaises(PermissionError):
            cardapio.relatorio_dia(self.conn, "servico123")
        r = cardapio.relatorio_dia(self.conn, "master123")
        self.assertEqual(r["pedidos_fechados"], 2)
        self.assertEqual(r["mais_pedidos"][0]["qtd"], 2)
        self.assertEqual(r["pico"]["hora"], "12")

    def test_pedido_fechado_nao_recebe_item(self):
        pedido = cardapio.abrir_pedido(self.conn, "mesa 6")
        cardapio.adicionar_item(self.conn, pedido, "B01", 1)
        cardapio.fechar_pedido(self.conn, pedido, "dinheiro", com_taxa=False)
        with self.assertRaises(ValueError):
            cardapio.adicionar_item(self.conn, pedido, "B01", 1)


if __name__ == "__main__":
    unittest.main()
