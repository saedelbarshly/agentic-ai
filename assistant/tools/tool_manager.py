# Importing a tools file is what adds its tools to the registry, so every new
# file needs an import here
import tools.tools
from tools.registry import registry

__all__ = ["registry"]
