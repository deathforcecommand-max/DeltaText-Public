"""Bindings and scope rules, kept separate from expression evaluation."""

from dataclasses import dataclass


@dataclass
class Binding:
    value: object
    permanent: bool = False
    created: bool = True
    changed: bool = False
    value_version: int = 0


class Scope:
    def __init__(self, parent=None, *, kind=None,label=''):
        self.parent = parent
        self.kind = kind or ('global' if parent is None else 'function')
        self.label = label
        self.bindings = {}
        self.expired_names = set()
        self.expired_characters = 0
        self.previous_condition = None

    def lookup(self, name):
        scope=self
        while scope is not None:
            if name in scope.bindings:return scope.bindings[name]
            scope=scope.parent
        return None

    def global_scope(self):
        scope=self
        while scope.parent is not None:scope=scope.parent
        return scope

    def assignment_scope(self,name,mode=None):
        if mode=='global':return self.global_scope()
        if mode=='local':return self
        scope=self
        while scope is not None:
            if name in scope.bindings:return scope
            scope=scope.parent
        scope=self
        while scope.kind=='block' and scope.parent is not None:scope=scope.parent
        return scope

    def note_expired(self,names):
        # Advisory diagnostics only; no bindings or values are retained.
        for name in names:
            if len(self.expired_names)>=4096:break
            if name not in self.expired_names and self.expired_characters+len(name)<=1024*1024:
                self.expired_names.add(name);self.expired_characters+=len(name)

    def was_local(self,name):
        scope=self
        while scope is not None:
            if name in scope.expired_names:return True
            scope=scope.parent
        return False

    def assign(self, name, value, permanent=False, mode=None):
        target=self.assignment_scope(name,mode)
        binding = target.bindings.get(name)
        if binding is not None:
            if binding.permanent:
                raise ValueError(f"The variable {name} is permanent. Permanent variables cannot be changed after creation.")
            if permanent:
                raise ValueError(f"The variable {name} already exists. A permanent declaration needs a new name.")
            binding.value = value
        else:
            if permanent:
                from .data import freeze
                freeze(value)
            target.bindings[name] = Binding(value, permanent)
        return target.bindings[name]
