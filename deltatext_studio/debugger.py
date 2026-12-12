"""Instruction debugger inside the isolated worker; no changes to core execution."""

from queue import Queue, Empty
from threading import Thread

from deltatext.runtime import Interpreter
from deltatext.values import display, type_name
from deltatext.data import UserFunction,Builtin


class DebugSession:
    def __init__(self, receive, emit, breakpoints):
        self.emit = emit
        self.messages = Queue()
        self.breakpoints = set(breakpoints)
        self.step = True
        self.pause_requested = False
        self.current_token = None
        def pump():
            while True:
                try:
                    message = receive()
                except (ValueError, OSError):
                    message = None
                if message is None:
                    self.messages.put({'kind':'debug', 'action':'stop'})
                    return
                self.messages.put(message)
        Thread(target=pump, daemon=True).start()

    def poll(self):
        for _ in range(100):
            try:
                message = self.messages.get_nowait()
            except Empty:
                break
            if message.get('kind') == 'debug':
                action = message.get('action')
                if action == 'stop':
                    raise SystemExit(130)
                if action == 'pause':
                    self.pause_requested = True
                if action == 'breakpoints':
                    self.breakpoints = set(message.get('lines', []))

    def pause(self, engine, token, reason):
        self.current_token = token
        self.pause_requested = False
        frames = [{'scope':frame['name'], 'line':frame['line'], 'filename':frame['filename']}
                  for frame in engine.call_stack]
        variables = [];history=[]
        scope = engine.scope
        while scope is not None:
            scope_name=('local block' if scope.kind=='block' else 'module '+scope.label if scope.kind=='module' else
                        scope.label or 'local function' if scope.kind=='function' else 'global')
            for name, binding in sorted(scope.bindings.items()):
                entry = {'name':name, 'type':type_name(binding.value), 'value':display(binding.value)[:256], 'permanent':binding.permanent}
                if frames or scope.kind in ('block','module'): entry['scope'] = scope_name
                variables.append(entry)
                history.append({'created':binding.created,'changed':engine.history.binding_changed(binding),
                                'called':binding.value.called if isinstance(binding.value,(UserFunction,Builtin)) else None})
                if len(variables) >= 500: break
            if len(variables) >= 500: break
            scope = scope.parent
        current=engine.scope;previous=None
        while current is not None:
            if current.previous_condition is not None:previous=current.previous_condition;break
            if current.kind=='function':break
            current=current.parent
        self.emit({'kind':'paused', 'line':token.line, 'column':token.column, 'reason':reason,
                   'filename':engine.filename,
                   'variables':variables,
                   'history':history,'previous_condition':previous,
                   'stack':[{'scope':'global program', 'line':token.line}] + frames})
        while True:
            message = self.messages.get()
            if message.get('kind') != 'debug':
                continue
            action = message.get('action')
            if action == 'stop':
                raise SystemExit(130)
            if action == 'breakpoints':
                self.breakpoints = set(message.get('lines', []))
            elif action in ('step', 'resume'):
                self.step = action == 'step'
                self.emit({'kind':'resumed'})
                return

    def ask(self, prompt):
        self.emit({'kind':'input', 'text':prompt[:65_536]})
        while True:
            message = self.messages.get()
            if message.get('kind') == 'input' and isinstance(message.get('text'), str):
                return message['text']
            if message.get('kind') == 'debug':
                if message.get('action') == 'stop':
                    raise SystemExit(130)
                if message.get('action') == 'pause':
                    self.pause_requested = True
                if message.get('action') == 'breakpoints':
                    self.breakpoints = set(message.get('lines', []))


class DebugInterpreter(Interpreter):
    def __init__(self, session, **options):
        super().__init__(**options)
        self.session = session
        self.skip_tick = False

    def execute(self, statement):
        self.session.poll()
        if self.session.step or self.session.pause_requested or statement.token.line in self.session.breakpoints:
            self.session.pause(self, statement.token, 'step' if self.session.step else 'breakpoint' if statement.token.line in self.session.breakpoints else 'pause')
        self.skip_tick = True
        super().execute(statement)

    def tick(self, token):
        super().tick(token)
        self.session.poll()
        if self.skip_tick:
            self.skip_tick = False
            return
        if self.session.step or self.session.pause_requested or token.line in self.session.breakpoints:
            self.session.pause(self, token, 'step' if self.session.step else 'breakpoint' if token.line in self.session.breakpoints else 'pause')
