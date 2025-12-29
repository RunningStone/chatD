"""Router module for intelligent routing decisions."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List

from ..infrastructure import RouterConfig, get_logger
from .types import ConfidenceScore, RouteDecision, RouteRequest, RouteTarget

logger = get_logger(__name__)


class IConfidenceEstimator(ABC):
    """Confidence estimator interface."""

    @abstractmethod
    def estimate(self, context: str) -> ConfidenceScore:
        """Estimate confidence for local model.

        Args:
            context: Context string

        Returns:
            Confidence score
        """
        pass


class PromptEstimator(IConfidenceEstimator):
    """Prompt-based confidence estimator."""

    def __init__(self):
        """Initialize prompt estimator."""
        self._complex_keywords = {
            "analyze",
            "explain",
            "compare",
            "design",
            "implement",
            "debug",
            "optimize",
            "architecture",
            "algorithm",
        }

    def estimate(self, context: str) -> ConfidenceScore:
        """Estimate based on prompt complexity."""
        context_lower = context.lower()

        # Check for complex keywords
        complexity_score = sum(1 for kw in self._complex_keywords if kw in context_lower)

        # Normalize to 0-1
        confidence = max(0.0, 1.0 - (complexity_score * 0.15))

        return ConfidenceScore(
            score=confidence,
            method="prompt",
            details={"complexity_score": complexity_score},
        )


class CostTracker:
    """Track API costs."""

    def __init__(self, daily_budget_usd: float):
        """Initialize cost tracker.

        Args:
            daily_budget_usd: Daily budget in USD
        """
        self.daily_budget_usd = daily_budget_usd
        self._costs: List[tuple[datetime, float, str]] = []
        self._last_reset = datetime.now()

    def add_cost(self, amount: float, model: str) -> None:
        """Add cost entry.

        Args:
            amount: Cost in USD
            model: Model name
        """
        self._costs.append((datetime.now(), amount, model))
        logger.info(f"Added cost: ${amount:.4f} for {model}")

    def get_daily_total(self) -> float:
        """Get total cost for today.

        Returns:
            Total cost in USD
        """
        self._reset_if_needed()

        today = datetime.now().date()
        total = sum(
            amount
            for timestamp, amount, _ in self._costs
            if timestamp.date() == today
        )
        return total

    def get_remaining_budget(self) -> float:
        """Get remaining budget for today.

        Returns:
            Remaining budget in USD
        """
        return max(0.0, self.daily_budget_usd - self.get_daily_total())

    def is_over_budget(self) -> bool:
        """Check if over budget.

        Returns:
            True if over budget
        """
        return self.get_daily_total() >= self.daily_budget_usd

    def reset(self) -> None:
        """Reset cost tracker (called daily)."""
        self._costs = []
        self._last_reset = datetime.now()
        logger.info("Cost tracker reset")

    def _reset_if_needed(self) -> None:
        """Reset if it's a new day."""
        if (datetime.now() - self._last_reset) >= timedelta(days=1):
            self.reset()


class Router:
    """Router for intelligent routing decisions."""

    def __init__(self, config: RouterConfig):
        """Initialize router.

        Args:
            config: Router configuration
        """
        self.config = config
        self.cost_tracker = CostTracker(config.daily_budget_usd)
        self.estimators: List[IConfidenceEstimator] = [
            PromptEstimator(),
        ]

    def route(self, request: RouteRequest) -> RouteDecision:
        """Make routing decision.

        Args:
            request: Route request

        Returns:
            Route decision
        """
        # Check if external routing is disabled
        if not self.config.enable_external:
            return RouteDecision(
                target=RouteTarget.LOCAL,
                confidence=1.0,
                reason="External routing disabled",
                estimated_cost=0.0,
            )

        # Check budget
        if self.cost_tracker.is_over_budget():
            logger.warning(
                f"Daily budget exceeded: ${self.cost_tracker.get_daily_total():.2f} / "
                f"${self.config.daily_budget_usd:.2f}"
            )
            return RouteDecision(
                target=RouteTarget.LOCAL,
                confidence=0.0,
                reason="Budget exceeded",
                estimated_cost=0.0,
            )

        # Estimate confidence
        context = request.context_summary or (
            request.messages[-1].content if request.messages else ""
        )

        confidences = [est.estimate(context) for est in self.estimators]
        avg_confidence = sum(c.score for c in confidences) / len(confidences)

        logger.debug(f"Estimated confidence: {avg_confidence:.2f}")

        # Make decision
        if avg_confidence >= self.config.confidence_threshold:
            return RouteDecision(
                target=RouteTarget.LOCAL,
                confidence=avg_confidence,
                reason="High confidence for local model",
                estimated_cost=0.0,
            )

        # Determine external target
        context_lower = context.lower()
        if any(kw in context_lower for kw in ["code", "implement", "debug", "function"]):
            target = RouteTarget.CLAUDE_CODE
            reason = "Code-related task"
        else:
            target = RouteTarget.CLAUDE_API
            reason = "Complex reasoning task"

        # Estimate cost (simplified)
        estimated_tokens = len(context.split()) * 1.5
        estimated_cost = (estimated_tokens / 1_000_000) * 18  # $3 input + $15 output

        return RouteDecision(
            target=target,
            confidence=avg_confidence,
            reason=reason,
            estimated_cost=estimated_cost,
        )

    def get_daily_spend(self) -> float:
        """Get daily spending.

        Returns:
            Total spending in USD
        """
        return self.cost_tracker.get_daily_total()

    def reset_daily_spend(self) -> None:
        """Reset daily spending."""
        self.cost_tracker.reset()
