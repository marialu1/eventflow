"""
Task Classifier - Deteta automaticamente se tarefa precisa Claude Code ou SmoLAgent

Categorias:
- SIMPLE: SmoLAgent pode resolver (queries, CRUD básico)
- COMPLEX: Precisa Claude Code (análise profunda, code review, relatórios)
- MEDIUM: Pode ir para ambos (user escolhe)
"""
import re
from typing import Tuple, List
from enum import Enum


class TaskComplexity(Enum):
    """Níveis de complexidade"""
    SIMPLE = "simple"      # SmoLAgent
    MEDIUM = "medium"      # User escolhe
    COMPLEX = "complex"    # Claude Code


class TaskClassifier:
    """
    Classifica tarefas como simples ou complexas

    Regras:
    - SIMPLE: listar, mostrar, ver, criar, atualizar, deletar (CRUD)
    - MEDIUM: analisar, comparar, sugerir (pode usar ambos)
    - COMPLEX: otimizar, code review, gerar relatório PDF, análise profunda
    """

    # Keywords para cada categoria
    SIMPLE_KEYWORDS = [
        'listar', 'mostrar', 'ver', 'criar', 'adicionar', 'atualizar',
        'editar', 'modificar', 'deletar', 'remover', 'eliminar',
        'quantos', 'quantas', 'qual', 'quais', 'quem', 'status',
        'marcar', 'completar', 'concluir'
    ]

    MEDIUM_KEYWORDS = [
        'analisar', 'analisa', 'comparar', 'compara', 'sugerir',
        'sugere', 'recomendar', 'recomenda', 'verificar', 'verifica',
        'validar', 'valida', 'resumir', 'resume', 'resumo'
    ]

    COMPLEX_KEYWORDS = [
        'otimizar', 'otimiza', 'optimizar', 'code review', 'review',
        'gerar pdf', 'relatório', 'relatorio', 'análise profunda',
        'debugging', 'refatorar', 'refactor', 'melhorar código',
        'arquitetura', 'design pattern', 'performance'
    ]

    @classmethod
    def classify(cls, message: str) -> Tuple[TaskComplexity, float, str]:
        """
        Classifica uma mensagem

        Args:
            message: Texto da mensagem

        Returns:
            Tuple[TaskComplexity, float, str]: (complexidade, confiança, razão)
        """
        message_lower = message.lower()

        # Check COMPLEX first (highest priority)
        complex_matches = cls._count_matches(message_lower, cls.COMPLEX_KEYWORDS)
        if complex_matches > 0:
            confidence = min(0.9, 0.6 + (complex_matches * 0.15))
            reason = f"Detectei {complex_matches} keyword(s) de tarefa complexa"
            return (TaskComplexity.COMPLEX, confidence, reason)

        # Check MEDIUM
        medium_matches = cls._count_matches(message_lower, cls.MEDIUM_KEYWORDS)
        if medium_matches > 0:
            confidence = min(0.8, 0.5 + (medium_matches * 0.15))
            reason = f"Tarefa de análise - pode usar ambos"
            return (TaskComplexity.MEDIUM, confidence, reason)

        # Check SIMPLE
        simple_matches = cls._count_matches(message_lower, cls.SIMPLE_KEYWORDS)
        if simple_matches > 0:
            confidence = min(0.85, 0.6 + (simple_matches * 0.1))
            reason = f"Tarefa CRUD simples"
            return (TaskComplexity.SIMPLE, confidence, reason)

        # Default: if no keywords, assume SIMPLE with low confidence
        return (TaskComplexity.SIMPLE, 0.3, "Sem keywords específicas - assumindo simples")

    @classmethod
    def _count_matches(cls, text: str, keywords: List[str]) -> int:
        """Conta quantas keywords foram encontradas"""
        count = 0
        for keyword in keywords:
            if keyword in text:
                count += 1
        return count

    @classmethod
    def get_recommendation(cls, message: str) -> dict:
        """
        Retorna recomendação completa para uma mensagem

        Returns:
            dict: {
                'complexity': TaskComplexity,
                'confidence': float,
                'reason': str,
                'recommended_tool': str,
                'alternative': str (opcional)
            }
        """
        complexity, confidence, reason = cls.classify(message)

        if complexity == TaskComplexity.SIMPLE:
            return {
                'complexity': complexity,
                'confidence': confidence,
                'reason': reason,
                'recommended_tool': 'SmoLAgent',
                'estimated_time': '5-10 segundos',
                'alternative': None
            }

        elif complexity == TaskComplexity.MEDIUM:
            return {
                'complexity': complexity,
                'confidence': confidence,
                'reason': reason,
                'recommended_tool': 'SmoLAgent (rápido) ou Claude Code (profundo)',
                'estimated_time': 'SmoLAgent: 5-10s | Claude Code: 20-40s',
                'alternative': 'Pergunta ao utilizador qual prefere'
            }

        else:  # COMPLEX
            return {
                'complexity': complexity,
                'confidence': confidence,
                'reason': reason,
                'recommended_tool': 'Claude Code',
                'estimated_time': '30-60 segundos',
                'alternative': 'SmoLAgent pode tentar, mas resultado limitado',
                'warning': 'Precisa laptop ativo (Claude Code)'
            }


# Função helper para uso fácil
def should_use_claude_code(message: str) -> bool:
    """
    Quick check: precisa Claude Code?

    Returns:
        bool: True se COMPLEX, False se SIMPLE/MEDIUM
    """
    complexity, _, _ = TaskClassifier.classify(message)
    return complexity == TaskComplexity.COMPLEX


def needs_user_choice(message: str) -> bool:
    """
    Quick check: precisa perguntar ao user?

    Returns:
        bool: True se MEDIUM (user escolhe)
    """
    complexity, _, _ = TaskClassifier.classify(message)
    return complexity == TaskComplexity.MEDIUM


# Exemplos de uso
if __name__ == "__main__":
    test_messages = [
        "listar todos os eventos",
        "criar evento casamento",
        "analisar o budget do evento 4",
        "otimizar o código do validation.py",
        "quantas tarefas tenho pendentes?",
        "gerar relatório PDF completo",
        "code review do telegram_bot.py",
        "mostrar resumo dos eventos"
    ]

    print("Task Classifier - Testes\n")
    print("="*60)

    for msg in test_messages:
        rec = TaskClassifier.get_recommendation(msg)
        print(f"\n '{msg}'")
        print(f"Complexidade: {rec['complexity'].value.upper()}")
        print(f"Confiança: {rec['confidence']*100:.0f}%")
        print(f"Ferramenta: {rec['recommended_tool']}")
        print(f"Tempo: {rec['estimated_time']}")
        if 'warning' in rec:
            print(f"{rec['warning']}")

    print("\n" + "="*60)
