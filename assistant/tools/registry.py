import inspect
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import get_type_hints

from pydantic import BaseModel, ConfigDict, ValidationError, create_model

from llm.base import ToolDefinition

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Tool:
    """A function the model can call, and what it needs to know about it."""

    definition: ToolDefinition
    function: Callable
    arguments: type[BaseModel]
    return_direct: bool


@dataclass(frozen=True)
class ToolResult:
    """What came back from running a tool.

    Attributes:
        content: The result as text, or the reason the tool failed.
        is_error: True if the tool failed. The model can read the reason and
            try again.
        return_direct: True if the result goes to the user as it is, and must
            not be sent to the model.
    """

    content: str
    is_error: bool = False
    return_direct: bool = False


class ToolRegistry:
    """Holds every tool, describes them to the model and runs them."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def tool(self, *, return_direct: bool = False) -> Callable:
        """Register the function below this decorator as a tool.

        The model gets everything from the function itself: its name, its
        docstring up to "Args", "Returns" or "Raises", and its parameters. The
        function does not change, so normal code can still call it.

        Args:
            return_direct: Set to True for results the model should not see,
                such as passwords.

        Raises:
            ValueError: If the name is already used, there is no docstring, or
                a parameter has no type.
        """

        def register(function: Callable) -> Callable:
            name = function.__name__
            if name in self._tools:
                raise ValueError(f"There is already a tool named '{name}'")

            arguments = _build_arguments_model(function)
            definition = ToolDefinition(
                name=name,
                description=_read_description(function),
                parameters=arguments.model_json_schema(),
            )
            self._tools[name] = Tool(definition, function, arguments, return_direct)
            return function

        return register

    def definitions(self) -> list[ToolDefinition]:
        """Return what the model needs to know about every tool."""
        return [tool.definition for tool in self._tools.values()]

    def run(self, name: str, arguments: str) -> ToolResult:
        """Run a tool with the arguments the model wrote.

        A failure comes back as a result instead of an exception, because the
        model can make mistakes and a mistake should not stop the chat.

        Args:
            name: The tool name.
            arguments: The arguments as JSON, e.g. '{"length": 16}'.
        """
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(f"There is no tool named '{name}'", is_error=True)

        try:
            values = tool.arguments.model_validate_json(arguments or "{}")
        except ValidationError as error:
            return ToolResult(_describe_errors(error), is_error=True)

        try:
            result = tool.function(**dict(values))
        except (ValueError, FileNotFoundError) as error:
            # The tools raise these on purpose, with a message for the reader
            return ToolResult(str(error), is_error=True)
        except Exception:
            logger.exception("Tool %s failed", name)
            return ToolResult(f"The tool '{name}' failed", is_error=True)

        return ToolResult(str(result), return_direct=tool.return_direct)


def _read_description(function: Callable) -> str:
    docstring = inspect.getdoc(function) or ""
    text = re.split(r"^(?:Args|Returns|Raises):", docstring, flags=re.MULTILINE)[0]
    description = " ".join(text.split())
    if not description:
        raise ValueError(f"The tool '{function.__name__}' needs a docstring")
    return description


def _build_arguments_model(function: Callable) -> type[BaseModel]:
    # include_extras keeps the Field(...) part of Annotated
    types = get_type_hints(function, include_extras=True)
    fields = {}
    for name, parameter in inspect.signature(function).parameters.items():
        if name not in types:
            raise ValueError(f"'{name}' in '{function.__name__}' needs a type")
        is_required = parameter.default is parameter.empty
        fields[name] = (types[name], ... if is_required else parameter.default)

    # forbid: reject arguments the model made up instead of ignoring them
    return create_model(
        function.__name__, __config__=ConfigDict(extra="forbid"), **fields
    )


def _describe_errors(error: ValidationError) -> str:
    problems = []
    for item in error.errors():
        field = ".".join(str(part) for part in item["loc"]) or "arguments"
        problems.append(f"{field}: {item['msg']}")
    return "; ".join(problems)


# The one registry of the project. Every tools file adds its tools to it
registry = ToolRegistry()
