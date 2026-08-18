from dataclasses import dataclass
from typing import Dict, List, Optional

from app.models.template import Template


@dataclass(frozen=True)
class Campus:
    """
    Representa um campus da PUC Minas onde as disciplinas de Trabalho
    Interdisciplinar (TI) são lecionadas.

    O campus determina a organização do GitHub em que o repositório será criado. A
    sigla não entra no nome do repositório — é a chave que liga o campus aos catálogos
    de turmas e de repositórios-modelo.

    Attributes:
        sigla (str): Sigla que identifica o campus nos catálogos internos (ex: pbe, pco).
        nome (str): Nome do campus (ex: Contagem).
        organizacao (str): Nome da organização no GitHub (ex: ICEI-PUC-Minas-PCO-SI).
        template (Optional[Template]): Repositório-modelo do campus. Quando ausente, os
                                       repositórios são criados vazios.
        curso (str): Nome do curso associado. Valor padrão: "Sistemas de Informação".
    """
    sigla: str
    nome: str
    organizacao: str
    template: Optional[Template] = None
    curso: str = "Sistemas de Informação"

    @property
    def url_organizacao(self) -> str:
        """Retorna a URL da organização do campus no GitHub."""
        return f"https://github.com/{self.organizacao}"

    def __str__(self) -> str:
        return f"{self.nome} ({self.sigla.upper()})"


# O campo `template` fica vazio de propósito: em Sistemas de Informação cada disciplina
# tem o seu próprio modelo, e não o campus, de modo que o modelo aplicável é resolvido
# por `app.models.template.obter_template`, a partir da sigla e da disciplina.
CAMPI: Dict[str, Campus] = {
    "Betim": Campus(
        sigla="pbe",
        nome="Betim",
        organizacao="ICEI-PUC-Minas-PBE-SI-TI",
    ),
    "Contagem": Campus(
        sigla="pco",
        nome="Contagem",
        organizacao="ICEI-PUC-Minas-PCO-SI",
    ),
    "Virtual": Campus(
        sigla="pmv",
        nome="Virtual",
        organizacao="ICEI-PUC-Minas-PMV-SI",
    ),
}
"""Campi disponíveis, indexados pelo nome exibido na interface."""


def listar_nomes_campi() -> List[str]:
    """
    Retorna os nomes dos campi cadastrados, em ordem alfabética.

    Returns:
        List[str]: Nomes dos campi disponíveis para seleção.
    """
    return sorted(CAMPI.keys())


def obter_campus(nome: str) -> Campus:
    """
    Obtém um campus a partir do seu nome.

    Args:
        nome (str): Nome do campus (ex: "Contagem").

    Returns:
        Campus: Instância correspondente ao nome informado.

    Raises:
        KeyError: Se o campus não estiver cadastrado.
    """
    return CAMPI[nome]
