"""Non-executing statement boundaries for the tolerant Studio editor."""
from .lexer import Lexer, Token
from .compiler import parse_tokens
from .errors import DeltaTextError
from bisect import bisect_left


def statement_parts(source):
    if len(source)>250_000:return [source]  # Match Studio's existing assistance budget.
    lexer=Lexer(source)
    try: tokens=lexer.tokenize()
    except DeltaTextError as error:
        tokens=lexer.tokens
        # Retain complete tokens before an unfinished literal/invalid character.
        at=tokens.starts[len(tokens)] if len(tokens.starts)>len(tokens) else len(source)
        tokens.starts=tokens.starts[:len(tokens)]
        tokens.starts.append(at);tokens.ends.append(at);tokens.end_lines.append(error.line)
        tokens.append(Token('EOF','',error.line,error.column))
    try: _, parser=parse_tokens(tokens,source,'<editor>')
    except DeltaTextError as error:
        parser=getattr(error,'parser',None)
        if parser is None:return [source]
    result=[]; beginning=0
    for end,after,implicit in parser.terminators:
        # EOF completes scripts, but is not a committed boundary while typing.
        if implicit:
            following=tokens.starts[bisect_left(tokens.starts,end)] if end<=tokens.starts[-1] else len(source)
            if '\n' not in source[end:following]:continue
        result.append(source[beginning:end]);beginning=after
    result.append(source[beginning:])
    return result
