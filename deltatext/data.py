"""Explicit language values, never proxies for arbitrary Python attributes."""
from dataclasses import dataclass

LIMIT = 100_000


class TrackedCollection:
    _history_ref=None
    _history_version=0

    def _changed(self,key=None,*,created=False,changed=True):
        history=self._history_ref() if self._history_ref is not None else None
        if history is not None and (created or changed):
            self._history_version+=1
            history.record_mutation(self,key,created=created,changed=changed)


class ListValue(TrackedCollection,list):
    dt_type = 'list'
    frozen = False

    def __setitem__(self,key,value):
        from .values import same_value
        changed=not same_value(self[key],value)
        super().__setitem__(key,value)
        self._changed(changed=changed)

    def append(self,value):
        super().append(value);self._changed()

    def pop(self,index=-1):
        value=super().pop(index);self._changed();return value

    def __delitem__(self,key):
        super().__delitem__(key);self._changed()


class TableValue(TrackedCollection,dict):
    dt_type = 'table'
    frozen = False

    def __setitem__(self,key,value):
        from .values import same_value
        existed=key in self
        changed=existed and not same_value(self[key],value)
        super().__setitem__(key,value)
        self._changed(key,created=not existed,changed=changed)

    def pop(self,key,*defaults):
        if key not in self or len(defaults)>1:return super().pop(key,*defaults)
        value=super().pop(key);self._changed(key);return value

    def __delitem__(self,key):
        super().__delitem__(key);self._changed(key)


@dataclass
class UserFunction:
    name: str
    parameters: list
    body: list
    scope: object
    filename: str
    directory: object
    dt_type = 'function'
    called: bool = False


@dataclass
class Builtin:
    name: str
    callback: object
    minimum: int
    maximum: int
    dt_type = 'function'
    called: bool = False


@dataclass
class ModuleValue:
    name: str
    exports: dict
    scope: object = None
    dt_type = 'module'


def freeze(value, visited=None):
    visited=set() if visited is None else visited
    pending=[value]
    while pending:
        value=pending.pop()
        if isinstance(value,(ListValue,TableValue)) and id(value) not in visited:
            visited.add(id(value)); value.frozen=True
            pending.extend(value.values() if isinstance(value,TableValue) else value)
