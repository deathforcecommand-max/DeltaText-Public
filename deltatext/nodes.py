"""Explicit syntax tree nodes; no host-language code evaluation."""

from dataclasses import dataclass
from .lexer import Token


@dataclass(frozen=True)
class Literal:
    token: Token
    value: object


@dataclass(frozen=True)
class Historical:
    token: Token
    subject: object
    action: str
    negated: bool = False


@dataclass(frozen=True)
class Previous:
    token: Token
    legacy_name: str | None = None


@dataclass(frozen=True)
class Continuation:
    token: Token
    condition: object
    body: list
    kind: str = 'if'


@dataclass(frozen=True)
class Check:
    token: Token
    condition: object
    name: str


@dataclass(frozen=True)
class Print:
    token: Token
    values: list


@dataclass(frozen=True)
class Variable:
    token: Token
    name: str


@dataclass(frozen=True)
class Unary:
    token: Token
    operator: str
    operand: object


@dataclass(frozen=True)
class Binary:
    token: Token
    operator: str
    left: object
    right: object


@dataclass(frozen=True)
class ChoiceSubject:
    token: Token
    value: object


@dataclass(frozen=True)
class ChoiceGroup:
    token: Token
    value: object


@dataclass(frozen=True)
class ChoiceComparison:
    """One equality subject, evaluated once, and lazily evaluated alternatives."""
    token: Token
    subject: object
    choices: list


@dataclass(frozen=True)
class Assign:
    token: Token
    name: str
    value: object
    permanent: bool
    scope_mode: str | None = None


@dataclass(frozen=True)
class Ask:
    token: Token
    prompt: object
    name: str


@dataclass(frozen=True)
class If:
    token: Token
    branches: list
    otherwise: list


@dataclass(frozen=True)
class Repeat:
    token: Token
    count: object
    body: list


@dataclass(frozen=True)
class While:
    token: Token
    condition: object
    body: list


@dataclass(frozen=True)
class FileOperation:
    token: Token
    operation: str
    path: object
    value: object = None
    name: str | None = None


@dataclass(frozen=True)
class Call:
    token: Token
    callee: object
    arguments: list


@dataclass(frozen=True)
class Access:
    token: Token
    base: object
    key: object


@dataclass(frozen=True)
class ListExpression:
    token: Token
    elements: list


@dataclass(frozen=True)
class SetItem:
    token: Token
    target: Access
    value: object
    scope_mode: str | None = None


@dataclass(frozen=True)
class Function:
    token: Token
    name: str
    parameters: list
    body: list


@dataclass(frozen=True)
class Flow:
    token: Token
    kind: str
    value: object = None


@dataclass(frozen=True)
class ForEach:
    token: Token
    name: str
    iterable: object
    body: list


@dataclass(frozen=True)
class Try:
    token: Token
    body: list
    name: str
    handler: list


@dataclass(frozen=True)
class Import:
    token: Token
    module: str
    alias: str | None
    user_file: bool


@dataclass(frozen=True)
class With:
    token: Token
    path: object
    mode: str
    name: str
    body: list


@dataclass(frozen=True)
class HandleOperation:
    token: Token
    operation: str
    handle: object
    value: object = None
    name: str | None = None


@dataclass(frozen=True)
class CallStatement:
    token: Token
    expression: object


@dataclass(frozen=True)
class Make:
    token: Token
    kind: str
    name: str | None
    constructor: object
    scope_mode: str | None = None
