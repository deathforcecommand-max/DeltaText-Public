"""Allowlisted standard library. No Python import/attribute access from source."""
import math
import random
import re
import time
from decimal import Decimal, localcontext, Context, ROUND_HALF_EVEN
from pathlib import Path

from ..catalog import BUILTIN_DOCS, LIBRARY_DOCS
from ..data import Builtin, ListValue, TableValue, ModuleValue, LIMIT
from ..values import display, is_number



def fail(e,t,message,code='DT2004'):
    e.error(t,message,'Check the function arguments and their types.',code=code,title='Invalid library argument')


def text(e,t,value):
    if not isinstance(value,str): fail(e,t,'This argument must be text.')
    return value


def integer(e,t,value):
    if isinstance(value,str):
        value=value.strip()
        if len(value)>1000 or not re.fullmatch(r'[+-]?[0-9]+',value):
            fail(e,t,'Integer conversion needs a whole number, such as 42 or -3.','DT2010')
        sign=-1 if value.startswith('-') else 1
        digits=value.lstrip('+-'); result=0
        for at in range(0,len(digits),100):
            part=digits[at:at+100]; result=result*10**len(part)+int(part)
        return sign*result
    if not is_number(value) or isinstance(value,Decimal) and value != value.to_integral_value():
        fail(e,t,'Integer conversion needs an exact whole number.','DT2010')
    return int(value)


def decimal(e,t,value):
    if isinstance(value,str):
        value=value.strip()
        if len(value)>1000 or not re.fullmatch(r'[+-]?[0-9]+(?:\.[0-9]+)?',value):
            fail(e,t,'Decimal conversion needs numeric text, such as 12.5.','DT2010')
    elif not is_number(value): fail(e,t,'Decimal conversion needs a number or numeric text.','DT2010')
    return Decimal(value)


def collection(e,t,value,kind=None):
    if not isinstance(value,kind or (ListValue,TableValue)): fail(e,t,'This argument needs a list or table.')
    return value


def mutable(e,t,value):
    collection(e,t,value)
    if value.frozen: fail(e,t,'This collection belongs to a permanent variable and cannot be changed.','DT2002')


def make_builtins():
    result={}
    def add(name,lo,hi,fn): result[name]=Builtin(name,fn,lo,hi)
    add('input',0,1,lambda e,t,a: read_input(e,t,a))
    add('integer',1,1,lambda e,t,a:integer(e,t,a[0]))
    add('decimal',1,1,lambda e,t,a:decimal(e,t,a[0]))
    add('string',1,1,lambda e,t,a:display(a[0]))
    add('length',1,1,lambda e,t,a: len(a[0]) if isinstance(a[0],(str,ListValue,TableValue)) else fail(e,t,'length needs text, a list, or a table.'))
    add('list',0,256,lambda e,t,a:ListValue(a))
    add('table',0,0,lambda e,t,a:TableValue())
    add('range',1,3,lambda e,t,a:make_range(e,t,a))
    add('contains',2,2,lambda e,t,a:contains(e,t,*a))
    add('split',1,2,lambda e,t,a: ListValue(text(e,t,a[0]).split(text(e,t,a[1]) if len(a)>1 else None,LIMIT)))
    add('join',2,2,lambda e,t,a: join(e,t,*a))
    add('replace',3,3,lambda e,t,a:replace(e,t,*a))
    add('upper',1,1,lambda e,t,a:text(e,t,a[0]).upper())
    add('lower',1,1,lambda e,t,a:text(e,t,a[0]).lower())
    add('push',2,2,lambda e,t,a:push(e,t,*a))
    add('remove',2,2,lambda e,t,a:remove(e,t,*a))
    add('keys',1,1,lambda e,t,a:ListValue(collection(e,t,a[0],TableValue).keys()))
    add('values',1,1,lambda e,t,a:ListValue(collection(e,t,a[0],TableValue).values()))
    return result


def join(e,t,separator,items):
    text(e,t,separator); collection(e,t,items,ListValue)
    for value in items:text(e,t,value)
    if sum(map(len,items))+max(0,len(items)-1)*len(separator)>5*1024*1024:
        fail(e,t,'Joined text would exceed 5 MB.','DT4001')
    return separator.join(items)


def replace(e,t,value,old,new):
    for v in (value,old,new):text(e,t,v)
    if len(value)+value.count(old)*(len(new)-len(old))>5*1024*1024:
        fail(e,t,'Replacement text would exceed 5 MB.','DT4001')
    return value.replace(old,new)


def read_input(e,t,args):
    try: return e.input_fn(text(e,t,args[0]) if args else '')
    except EOFError: e.error(t,'No input was available for this question.','Enter an answer in the input field.')


def make_range(e,t,args):
    values=[integer(e,t,v) for v in args]
    r=range(*values)
    if len(r)>LIMIT: fail(e,t,'A range can contain at most 100000 items.','DT4001')
    return ListValue(r)


def contains(e,t,container,value):
    if isinstance(container,str): return text(e,t,value) in container
    if isinstance(container,TableValue): return text(e,t,value) in container
    collection(e,t,container,ListValue)
    return any(e.equal(v,value) for v in container)


def push(e,t,container,value):
    collection(e,t,container,ListValue); mutable(e,t,container)
    if len(container)>=LIMIT: fail(e,t,'The list has reached its item limit.','DT4001')
    container.append(value); return None


def remove(e,t,container,key):
    mutable(e,t,container)
    e.writable_item(t,container,key)
    key=e.access_key(t,container,key)
    if isinstance(container,TableValue) and key not in container: fail(e,t,'That table property does not exist.','DT2006')
    return container.pop(key)


def make_module(e,name):
    from ..catalog import load_runtime
    return load_runtime(e,name)


def _build_module(e,name):
    exports={}
    def add(key,lo,hi,fn): exports[key]=Builtin(name+'.'+key,fn,lo,hi)
    if name=='math':
        add('abs',1,1,lambda e,t,a:abs(e.number(t,a[0])))
        add('min',1,256,lambda e,t,a:min(e.number(t,v) for v in a))
        add('max',1,256,lambda e,t,a:max(e.number(t,v) for v in a))
        add('round',1,2,lambda e,t,a:round(e.number(t,a[0]),integer(e,t,a[1]) if len(a)>1 else 0))
        def sqrt(e,t,a):
            v=e.number(t,a[0])
            if v<0: fail(e,t,'Square roots need a nonnegative number.')
            from ..values import NUMERIC_CONTEXT
            with localcontext(NUMERIC_CONTEXT): return Decimal(v).sqrt()
        add('sqrt',1,1,sqrt)
        for key in ('sin','cos','tan'):
            add(key,1,1,lambda e,t,a,key=key:Decimal(str(getattr(math,key)(float(e.number(t,a[0]))))))
        exports['pi']=Decimal(str(math.pi)); exports['e']=Decimal(str(math.e))
    elif name=='strings':
        exports={key:e.builtins[key] for key in LIBRARY_DOCS[name]}
    elif name=='random':
        generator=random.Random()
        add('seed',1,1,lambda e,t,a:generator.seed(integer(e,t,a[0])))
        add('integer',2,2,lambda e,t,a:generator.randint(integer(e,t,a[0]),integer(e,t,a[1])))
        add('number',0,0,lambda e,t,a:Decimal(str(generator.random())))
        add('choice',1,1,lambda e,t,a:generator.choice(collection(e,t,a[0],ListValue)))
    elif name=='time':
        add('now',0,0,lambda e,t,a:Decimal(str(time.monotonic())))
        def sleep(e,t,a):
            seconds=e.number(t,a[0])
            if not 0<=seconds<=10: fail(e,t,'sleep accepts from zero to ten seconds.')
            time.sleep(float(seconds))
        add('sleep',1,1,sleep)
    elif name=='files':
        add('exists',1,1,lambda e,t,a:e.files.exists(text(e,t,a[0])))
        add('read_text',1,1,lambda e,t,a:e.files.perform('read',text(e,t,a[0])))
        add('read_lines',1,1,lambda e,t,a:ListValue(e.files.perform('read',text(e,t,a[0])).splitlines(keepends=True)))
        add('write_text',2,2,lambda e,t,a:e.files.perform('write',text(e,t,a[0]),text(e,t,a[1])))
        add('append_text',2,2,lambda e,t,a:e.files.perform('append',text(e,t,a[0]),text(e,t,a[1])))
    elif name=='game2d':
        from .game2d import create_module
        return create_module(e)
    else:
        e.error(e.current_token,f'The module {name!r} is not available.',
                'Import math, random, time, strings, files, game2d, or a quoted .dt source file.',code='DT2201',title='Module not found')
    return ModuleValue(name,exports)
