import pytest
import requests

from app.controllers.criacao_repositorio_controller import CriacaoRepositorioController
from app.models.arquivo_lote import ArquivoLote
from app.models.campus import CAMPI, obter_campus
from app.models.disciplina import Disciplina
from app.models.novo_repositorio import NovoRepositorio
from app.models.template import obter_template
from app.models.turma import listar_disciplinas
from app.services.github_service import GithubService, GithubServiceError

from test_criacao_de_equipe import GithubServiceFalso, criar_controller
from test_github_service import RespostaFalsa


class TestTemplateDaDisciplina:
    """Em SI o modelo é por disciplina, e não um único por campus."""

    def test_cada_disciplina_tem_o_modelo_da_organizacao_do_campus(self):
        for campus in CAMPI.values():
            for disciplina in listar_disciplinas(campus.sigla):
                template = obter_template(campus.sigla, campus.organizacao, disciplina)

                assert template is not None
                assert template.owner == campus.organizacao
                assert template.repositorio == f"Template-{disciplina.rotulo}"

    def test_o_campus_nao_guarda_modelo_proprio(self):
        # O campo existe no modelo de dados, mas em SI quem resolve é obter_template.
        assert all(campus.template is None for campus in CAMPI.values())

    @pytest.mark.parametrize("nome_campus, esperado", [
        ("Betim", "ICEI-PUC-Minas-PBE-SI-TI/Template-TIAWFE"),
        ("Contagem", "ICEI-PUC-Minas-PCO-SI/Template-TIAWFE"),
    ])
    def test_identificador_completo_do_modelo(self, nome_campus, esperado):
        campus = obter_campus(nome_campus)
        template = obter_template(campus.sigla, campus.organizacao, Disciplina.TIAWFE)

        assert template.nome_completo == esperado

    def test_url_do_modelo(self):
        campus = obter_campus("Contagem")
        template = obter_template(campus.sigla, campus.organizacao, Disciplina.TIAS)

        assert template.url == "https://github.com/ICEI-PUC-Minas-PCO-SI/Template-TIAS"

    def test_solicitacao_adota_o_modelo_da_sua_disciplina(self):
        solicitacao = NovoRepositorio(
            campus=obter_campus("Betim"),
            disciplina=Disciplina.TIAPN,
            codigo_disciplina="2401100",
            nome_projeto="Adota Pet"
        )

        assert solicitacao.usa_template is True
        assert solicitacao.template.owner == "ICEI-PUC-Minas-PBE-SI-TI"
        assert solicitacao.template.repositorio == "Template-TIAPN"

    def test_campus_sem_modelo_nao_usa_template(self):
        # É o caso do campus Virtual, cadastrado enquanto a sua oferta não é definida.
        solicitacao = NovoRepositorio(
            campus=obter_campus("Virtual"),
            disciplina=Disciplina.TIAWFE,
            codigo_disciplina="2401100",
            nome_projeto="Adota Pet"
        )

        assert solicitacao.usa_template is False
        assert solicitacao.template is None


class TestCriacaoAPartirDoModelo:

    @staticmethod
    def criar_solicitacao(campus="Betim") -> NovoRepositorio:
        return NovoRepositorio(
            campus=obter_campus(campus),
            disciplina=Disciplina.TIAWFE,
            codigo_disciplina="2401100",
            nome_projeto="Adota Pet",
            criar_equipe=False
        )

    def test_usa_o_modelo_da_organizacao_do_campus(self):
        service = GithubServiceFalso()
        criar_controller(service).criar_repositorio(self.criar_solicitacao())

        assert service.templates_usados == ["ICEI-PUC-Minas-PBE-SI-TI/Template-TIAWFE"]

    def test_cada_campus_usa_o_proprio_modelo(self):
        service = GithubServiceFalso()
        criar_controller(service).criar_repositorio(self.criar_solicitacao("Contagem"))

        assert service.templates_usados == ["ICEI-PUC-Minas-PCO-SI/Template-TIAWFE"]

    def test_repositorio_e_criado_normalmente(self):
        service = GithubServiceFalso()
        resultado = criar_controller(service).criar_repositorio(self.criar_solicitacao())

        assert resultado.sucesso is True
        assert resultado.url


class TestServicoDeGeracaoPorModelo:

    @pytest.fixture
    def service(self) -> GithubService:
        return GithubService(token="token-de-teste")

    def test_envia_os_parametros_esperados(self, service, monkeypatch):
        capturado = {}

        def post_falso(url, headers=None, json=None):
            capturado["url"] = url
            capturado["json"] = json
            return RespostaFalsa(201, {"html_url": "u"})

        monkeypatch.setattr(requests, "post", post_falso)

        service.criar_repositorio_por_template(
            "org-modelo", "Template-TIAWFE", "org-destino", "repo",
            descricao="TI", privado=True
        )

        assert capturado["url"] == "https://api.github.com/repos/org-modelo/Template-TIAWFE/generate"
        assert capturado["json"] == {
            "owner": "org-destino",
            "name": "repo",
            "description": "TI",
            "private": True,
            "include_all_branches": False,
        }

    def test_falha_e_propagada(self, service, monkeypatch):
        monkeypatch.setattr(requests, "post", lambda *a, **k: RespostaFalsa(404, {}))

        with pytest.raises(GithubServiceError, match="não encontrado"):
            service.criar_repositorio_por_template("o", "t", "org", "repo")

    def test_repositorio_e_reconhecido_como_modelo(self, service, monkeypatch):
        monkeypatch.setattr(requests, "get", lambda *a, **k: RespostaFalsa(200, {"is_template": True}))
        assert service.e_template("org", "modelo") is True

    def test_repositorio_comum_nao_e_modelo(self, service, monkeypatch):
        monkeypatch.setattr(requests, "get", lambda *a, **k: RespostaFalsa(200, {"is_template": False}))
        assert service.e_template("org", "comum") is False

    def test_repositorio_inexistente_nao_e_modelo(self, service, monkeypatch):
        monkeypatch.setattr(requests, "get", lambda *a, **k: RespostaFalsa(404, {}))
        assert service.e_template("org", "sumido") is False


class TestVerificacaoDoModeloNoLote:

    ARQUIVO = """Repositorio: Projeto A
Grupo: Grupo A
Membros: ana

Repositorio: Projeto B
Grupo: Grupo B
Membros: bruno
"""

    @staticmethod
    def verificar(template_valido: bool):
        from test_verificacao_lote import GithubServiceFalso as ServiceDeVerificacao

        service = ServiceDeVerificacao(membros=["ana", "bruno"], template_valido=template_valido)
        controller = CriacaoRepositorioController(token="t")
        controller.github_service = service
        solicitacoes = ArquivoLote.de_texto(TestVerificacaoDoModeloNoLote.ARQUIVO).montar_solicitacoes(
            obter_campus("Betim"), Disciplina.TIAWFE, "2401100"
        )
        return controller.verificar_lote(solicitacoes), service

    def test_modelo_valido_libera_a_criacao(self):
        verificacao, _ = self.verificar(template_valido=True)

        assert verificacao.erro_template == ""
        assert verificacao.pode_criar is True

    def test_modelo_invalido_bloqueia_todo_o_lote(self):
        verificacao, _ = self.verificar(template_valido=False)

        assert "não está marcado como template" in verificacao.erro_template
        assert verificacao.pode_criar is False

    def test_o_modelo_e_consultado_uma_unica_vez_por_lote(self):
        _, service = self.verificar(template_valido=True)

        assert service.consultas_de_template == ["ICEI-PUC-Minas-PBE-SI-TI/Template-TIAWFE"]


class TestPadraoFixoDeCriacao:
    """Visibilidade e origem do conteúdo deixaram de ser escolha do professor."""

    @staticmethod
    def solicitacao(campus="Betim") -> NovoRepositorio:
        return NovoRepositorio(
            campus=obter_campus(campus),
            disciplina=Disciplina.TIAWFE,
            codigo_disciplina="2401100",
            nome_projeto="Adota Pet",
            criar_equipe=False
        )

    def test_repositorio_nasce_privado_sem_precisar_informar(self):
        assert self.solicitacao().privado is True

    def test_a_opcao_de_readme_inicial_deixou_de_existir(self):
        assert not hasattr(self.solicitacao(), "inicializar_readme")

    def test_a_criacao_envia_private_verdadeiro(self):
        capturado = {}

        class ServiceQueCaptura(GithubServiceFalso):
            def criar_repositorio_por_template(self, template_owner, template_repositorio,
                                               nome_organizacao, nome_repositorio, descricao="",
                                               privado=False, incluir_todas_as_branches=False):
                capturado["privado"] = privado
                return super().criar_repositorio_por_template(
                    template_owner, template_repositorio, nome_organizacao,
                    nome_repositorio, descricao, privado, incluir_todas_as_branches
                )

        service = ServiceQueCaptura()
        criar_controller(service).criar_repositorio(self.solicitacao())

        assert capturado["privado"] is True
