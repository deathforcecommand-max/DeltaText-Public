"""One compilation entry point for scripts, syntax checks, and the console."""

from .errors import DeltaTextError
from .lexer import Lexer
from .parser import Parser


def parse_tokens(tokens, source, filename, *, legacy=False):
    """At most two attempts, never execution. A valid legacy tree always wins."""
    first_error = None
    for optional in ((False,) if legacy else (False, True)):
        parser = Parser(tokens, filename, source=source, optional_terminators=optional)
        try:
            return parser.parse(), parser
        except RecursionError:
            token = parser.current
            raise DeltaTextError('This expression is nested too deeply.', filename=filename,
                line=token.line,column=token.column,suggestion='Use shorter expressions and intermediate variables.') from None
        except DeltaTextError as error:
            error.parse_position = parser.position
            error.parser = parser  # Used only by tolerant, non-executing editor analysis.
            error.__traceback__ = None
            if first_error is None: first_error = error
            else:
                chosen = error if parser.position >= first_error.parse_position else first_error
                raise chosen from None
    raise first_error


def compile_source(source, filename="<source>", *, legacy=False):
    tokens = Lexer(source, filename).tokenize()
    try:
        tree, _ = parse_tokens(tokens,source,filename,legacy=legacy)
        return tree
    except DeltaTextError as error:
        # Avoid retaining a whole parser/partial AST through a reported error.
        if hasattr(error,'parser'): del error.parser
        raise
