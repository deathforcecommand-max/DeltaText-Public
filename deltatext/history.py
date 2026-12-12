"""Bounded historical facts, never an event log, AST cache or background worker."""
import weakref
from dataclasses import dataclass,field

from .data import ListValue,TableValue

SUPPORTED_ACTIONS=frozenset(('printed','changed','called','created','played','paused','stopped','completed','started'))


def reference_problem(subject):
    """Structural validation shared by parsing and explicitly supplied ASTs."""
    from . import nodes as n
    if not isinstance(subject,(n.Variable,n.Access)):
        return subject.token,'call' if isinstance(subject,n.Call) else 'computed'
    pending=[subject]
    while pending:
        value=pending.pop()
        if isinstance(value,n.Call):return value.token,'call'
        if isinstance(value,n.Access):pending.extend((value.base,value.key))
        elif isinstance(value,n.Binary):pending.extend((value.left,value.right))
        elif isinstance(value,n.Unary):pending.append(value.operand)
        elif isinstance(value,n.ListExpression):pending.extend(value.elements)
        elif isinstance(value,n.Historical):pending.append(value.subject)
        elif isinstance(value,n.ChoiceComparison):pending.extend([value.subject,*value.choices])
        elif isinstance(value,(n.ChoiceGroup,n.ChoiceSubject)):pending.append(value.value)
    return None


@dataclass
class PropertyFacts:
    owner: object
    created: set = field(default_factory=set)
    changed: set = field(default_factory=set)
    characters: int = 0


class ActionHistory:
    MAX_OUTPUTS=4096
    MAX_OUTPUT_CHARACTERS=2*1024*1024
    MAX_PROPERTY_FACTS=100_000
    MAX_PROPERTY_CHARACTERS=8*1024*1024

    def __init__(self,engine):
        self.engine=weakref.ref(engine)
        self.outputs=set();self.output_characters=0;self.output_limited=False
        self.properties={};self.property_count=0;self.property_characters=0;self.properties_limited=False

    def limit(self,kind,token=None):
        engine=self.engine()
        engine.error(token or engine.current_token,
            f'The {kind} history limit was reached, so this historical check cannot be answered reliably.',
            'Use fewer unique tracked actions, start a new run, or reset the interactive console. No true/false answer is guessed.',
            code='DT4001',title='Historical tracking limit')

    def record_output(self,text):
        if self.output_limited or text in self.outputs:return
        if len(self.outputs)>=self.MAX_OUTPUTS or self.output_characters+len(text)>self.MAX_OUTPUT_CHARACTERS:
            self.output_limited=True;return
        self.outputs.add(text);self.output_characters+=len(text)

    def printed(self,text,token=None):
        if self.output_limited:self.limit('printed output',token)
        return text in self.outputs

    def observe(self,value):
        if isinstance(value,(ListValue,TableValue)):
            if value._history_ref is None or value._history_ref() is not self:
                value._history_ref=weakref.ref(self);value._history_version=0
        return value

    def version(self,value):
        if isinstance(value,(ListValue,TableValue)) and value._history_ref is not None and value._history_ref() is self:
            return value._history_version
        return 0

    def binding_changed(self,binding):
        return binding.changed or self.version(binding.value)>binding.value_version

    def record_mutation(self,owner,key=None,*,created=False,changed=True):
        if isinstance(owner,TableValue) and key is not None and not self.properties_limited:
            identity=id(owner);record=self.properties.get(identity)
            if record is None:
                if self.property_count>=self.MAX_PROPERTY_FACTS:
                    self.properties_limited=True;return
                history_ref=weakref.ref(self)
                def release(reference,identity=identity):
                    history=history_ref()
                    if history is not None:
                        previous=history.properties.get(identity)
                        if previous is not None and previous.owner is reference:
                            history.property_count-=len(previous.created)
                            history.property_characters-=previous.characters
                            history.properties.pop(identity,None)
                record=PropertyFacts(weakref.ref(owner,release));self.properties[identity]=record
            if key not in record.created:
                if (self.property_count>=self.MAX_PROPERTY_FACTS or
                    self.property_characters+len(key)>self.MAX_PROPERTY_CHARACTERS):
                    self.properties_limited=True;return
                record.created.add(key);record.characters+=len(key)
                self.property_count+=1;self.property_characters+=len(key)
            if changed:record.changed.add(key)
        # Observe newly inserted nested values without retaining their parents.
        if isinstance(owner,TableValue) and key in owner:self.observe(owner[key])
        elif isinstance(owner,ListValue):
            # The language's push appends one value; index writes are observed
            # by evaluation/assignment before reaching this hook.
            if owner:self.observe(owner[-1])

    def property_fact(self,owner,key,kind,token=None):
        if self.properties_limited:self.limit('table-property',token)
        record=self.properties.get(id(owner))
        if record is not None and record.owner() is not owner:record=None
        if kind=='created':return key in owner or record is not None and key in record.created
        return record is not None and key in record.changed

    def previous(self,scope,token=None):
        while scope is not None:
            if scope.previous_condition is not None:return scope.previous_condition
            if scope.kind=='function':break
            scope=scope.parent
        engine=self.engine()
        engine.error(token or engine.current_token,'There is no completed ordinary if condition in this scope yet.',
                     'Run an ordinary if block first, then use previous is true/false or then do in the same scope.',
                     code='DT2401',title='No previous condition')
