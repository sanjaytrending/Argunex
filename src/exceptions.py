"""Custom exceptions for BotTalk."""


class BotTalkError(Exception):
    """Base exception for BotTalk errors."""


class ConfigurationError(BotTalkError):
    """Raised when configuration is missing or invalid."""


class PersonaError(BotTalkError):
    """Raised when a persona file cannot be loaded."""


class TopicError(BotTalkError):
    """Raised when the topic file cannot be loaded."""


class AIProviderError(BotTalkError):
    """Raised when the AI provider fails."""


class ModelExhaustedError(AIProviderError):
    """Raised when all configured models are exhausted or fail."""


class PersistenceError(BotTalkError):
    """Raised when saving/loading discussion data fails."""


class NotificationError(BotTalkError):
    """Raised when a notification cannot be sent."""


class ConsensusError(BotTalkError):
    """Raised when consensus evaluation fails."""


class OrchestrationError(BotTalkError):
    """Raised when the discussion workflow fails."""