"""The supported value types and their user-visible representation."""

from decimal import Decimal, Context, ROUND_HALF_EVEN, InvalidOperation, DivisionByZero, Overflow

NUMERIC_CONTEXT=Context(prec=28,rounding=ROUND_HALF_EVEN,Emin=-999999,Emax=999999,
                        capitals=1,clamp=0,flags=[],traps=[InvalidOperation,DivisionByZero,Overflow])


def is_number(value):
    return type(value) in (int, Decimal)


def same_value(left,right):
    """Language equality, shared by comparisons and successful-change tracking."""
    from .data import ListValue,TableValue,UserFunction,ModuleValue,Builtin
    objects=(ListValue,TableValue,UserFunction,ModuleValue,Builtin)
    if isinstance(left,objects) or isinstance(right,objects):return left is right
    return (type(left) is type(right) or is_number(left) and is_number(right)) and left==right


def type_name(value):
    if value is None:
        return "null"
    return {bool: "Boolean", str: "text", int: "integer", Decimal: "decimal"}.get(type(value), getattr(value,'dt_type','unknown'))


def display(value, _seen=None, _depth=0, _budget=None):
    from .data import ListValue,TableValue
    budget = [512] if _budget is None else _budget
    if _depth:
        budget[0] -= 1
        if budget[0] < 0: return '<display limit>'
        if isinstance(value,str) and len(value)>256: return value[:256]+'…'
    if isinstance(value,(ListValue,TableValue)):
        seen=set() if _seen is None else _seen
        if id(value) in seen or _depth>20: return '<cycle or depth limit>'
        seen.add(id(value))
        try:
            from itertools import islice
            parts=[]
            items=islice(value.items() if isinstance(value,TableValue) else value,100)
            for item in items:
                if budget[0]<=0:
                    parts.append('<display limit>'); break
                if isinstance(value,TableValue):
                    key,child=item
                    parts.append(str(key)[:256]+': '+display(child,seen,_depth+1,budget))
                else: parts.append(display(item,seen,_depth+1,budget))
            if len(value)>100: parts.append('…')
            return ('{' if isinstance(value,TableValue) else '[')+', '.join(parts)+('}' if isinstance(value,TableValue) else ']')
        finally: seen.remove(id(value))
    if hasattr(value,'dt_type'): return '<'+value.dt_type+' '+getattr(value,'name','')+'>'
    if value is None:
        return "null"
    if type(value) is bool:
        return "true" if value else "false"
    if isinstance(value, Decimal):
        result = format(value, "f")
        if "." in result:
            result = result.rstrip("0").rstrip(".")
        return "0" if value == 0 else result
    if type(value) is int:
        sign='-' if value<0 else ''; value=abs(value); chunks=[]
        while value>=10**100:
            value,part=divmod(value,10**100); chunks.append(f'{part:0100d}')
        return sign+str(value)+''.join(reversed(chunks))
    return str(value)
