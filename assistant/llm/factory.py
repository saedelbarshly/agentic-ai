from core.config import get_settings
from llm.base import LLMProvider
from llm.enums import ProviderEnum
from llm.providers.cohere_provider import CohereProvider

# Add every new provider here
PROVIDERS = {
    ProviderEnum.COHERE: CohereProvider,
}


class Factory:
    def create_llm_provider(self, name: ProviderEnum) -> LLMProvider:
        """Create the LLM provider with this name.

        Args:
            name: The provider name, e.g. ProviderEnum.COHERE.

        Returns:
            A provider that is ready to use.

        Raises:
            ValueError: If there is no provider with this name.
        """
        provider_class = PROVIDERS.get(name)
        if provider_class is None:
            raise ValueError(f"Unknown LLM provider: {name}")

        return provider_class(get_settings())
