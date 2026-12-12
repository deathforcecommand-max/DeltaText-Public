"""Functions, collections, modules, managed resources and structured control flow."""
import re
import os
from pathlib import Path

from . import nodes as n
from .data import Builtin, UserFunction, ListValue, TableValue, ModuleValue, LIMIT
from .environment import Scope, Binding
from .errors import DeltaTextError
from .compiler import compile_source
from .stdlib.files import FileProblem
from .stdlib.libraries import make_builtins, make_module

UNHANDLED = object()


class ControlFlow(Exception):
    def __init__(self,kind,value=None): self.kind,self.value=kind,value


class RuntimeExtension:
    def initialize_extensions(self):
        self.builtins=make_builtins(); self.modules={}; self.loading_modules=[]
        self.call_stack=[]; self.current_token=None
        self.choice_frames=[]

    def equal(self,left,right):
        from .values import same_value
        return same_value(left,right)

    def access_key(self,token,base,key):
        if isinstance(base,(ListValue,str)):
            if type(key) is not int or not 0<=key<len(base):
                self.error(token,'The list/text index is outside its zero-based range.','Use an integer index from zero to length(value) minus 1.',code='DT2006',title='Invalid index')
        elif isinstance(base,TableValue):
            if not isinstance(key,str): self.error(token,'Table property names must be text.','Use a property name or a quoted text key.',code='DT2006')
        else:
            self.error(token,'This value has no accessible items or properties.','Use a list, table, text index, or an imported module.',code='DT2006')
        return key

    def get_item(self,token,base,key):
        if isinstance(base,ModuleValue):
            if not isinstance(key,str):self.error(token,'Module member names must be text.',
                'Use helpers.name or helpers["name"], not a list or numeric member name.',code='DT2202',title='Invalid module member')
            if base.scope:
                binding=base.scope.bindings.get(key)
                if binding is not None: return self.history.observe(binding.value)
            elif key in base.exports: return self.history.observe(base.exports[key])
            self.error(token,f'The module {base.name} has no export {key!r}.','Check its documented function names.',code='DT2202',title='Unknown module export')
        key=self.access_key(token,base,key)
        if isinstance(base,TableValue) and key not in base:
            self.error(token,f'Table property {key!r} does not exist.','Create that property before reading it.',code='DT2006')
        return self.history.observe(base[key])

    def writable_item(self,token,base,key):
        self.access_key(token,base,key)
        if not isinstance(base,(ListValue,TableValue)):
            self.error(token,'This value cannot be modified.','Use a mutable list or table.',code='DT2006')
        if base.frozen:
            self.error(token,'This collection is permanent and cannot be changed through an alias.','Use a mutable collection.',code='DT2002')
        if key in getattr(base,'fixed_keys',()):
            self.error(token,'This property is fixed after creation.','Choose another property to update.',code='DT2002')
        if isinstance(base,TableValue) and key not in base and len(base)>=LIMIT:
            self.error(token,'The table has too many properties.','Use fewer than 100000 properties.',code='DT4001')

    def call_value(self,callee,args,token):
        self.tick(token)
        if isinstance(callee,Builtin):
            if not callee.minimum<=len(args)<=callee.maximum:
                self.error(token,f'{callee.name} received {len(args)} arguments; expected {callee.minimum} to {callee.maximum}.','Check the function parameter list.',code='DT2102',title='Incorrect function arguments')
            try:
                from decimal import localcontext
                from .values import NUMERIC_CONTEXT
                with localcontext(NUMERIC_CONTEXT): value=callee.callback(self,token,args)
                if isinstance(value,(ListValue,TableValue)) and len(value)>LIMIT: raise ValueError('The collection exceeds 100000 items.')
                if isinstance(value,str) and len(value)>5*1024*1024: raise ValueError('The resulting text exceeds 5 MB.')
                from .values import is_number
                value=self.checked_number(token,value) if is_number(value) else value
                callee.called=True
                return self.history.observe(value)
            except FileProblem as error:
                self.error(token,str(error),'Check the file path, mode, and permissions.',code='DT3001',details={'file_kind':error.kind})
            except (ValueError,TypeError,IndexError,ArithmeticError) as error:
                self.error(token,f'{callee.name}: {error}','Check the argument values and types.',code='DT2004',title='Invalid function argument')
        if not isinstance(callee,UserFunction):
            self.error(token,'This value is not a function.','Call a defined function or documented library function.',code='DT2102')
        if len(args)!=len(callee.parameters):
            self.error(token,f'{callee.name} expects {len(callee.parameters)} arguments; received {len(args)}.','Supply one value for each parameter.',code='DT2102')
        if len(self.call_stack)>=64:
            self.error(token,'The function call depth exceeded 64.','Check recursion and its stopping condition.',code='DT4001')
        saved=self.scope,self.filename,self.files.base_directory
        local=Scope(callee.scope,label=callee.name)
        for name,value in zip(callee.parameters,args):
            self.history.observe(value)
            local.bindings[name]=Binding(value,value_version=self.history.version(value))
        self.scope,self.filename,self.files.base_directory=local,callee.filename,callee.directory
        self.call_stack.append({'name':callee.name,'filename':callee.filename,'line':token.line,'scope':local})
        try:
            try: self.execute_body(callee.body)
            except ControlFlow as flow:
                if flow.kind=='return':
                    callee.called=True
                    return flow.value
                raise
            callee.called=True
            return None
        finally:
            saved[0].note_expired(local.bindings)
            saved[0].note_expired(local.expired_names)
            self.call_stack.pop(); self.scope,self.filename,self.files.base_directory=saved

    def evaluate_extension(self,expression):
        if isinstance(expression,n.ChoiceGroup):
            self.choice_frames.append({})
            try:return self.evaluate(expression.value)
            finally:self.choice_frames.pop()
        if isinstance(expression,n.ChoiceSubject):
            frame=self.choice_frames[-1]
            key=id(expression)
            if key not in frame:frame[key]=self.evaluate(expression.value)
            return frame[key]
        if isinstance(expression,n.ChoiceComparison):
            subject=self.evaluate(expression.subject)
            for choice in expression.choices:
                if self.equal(subject,self.evaluate(choice)):return True
            return False
        if isinstance(expression,n.Previous):
            if expression.legacy_name is not None:
                binding=self.scope.lookup(expression.legacy_name)
                if binding is not None:return binding.value
            return self.history.previous(self.scope,expression.token)
        if isinstance(expression,n.Historical):
            result=self.evaluate_history(expression)
            return not result if expression.negated else result
        if isinstance(expression,n.Variable) and self.scope.lookup(expression.name) is None and expression.name in self.builtins:
            return self.builtins[expression.name]
        if isinstance(expression,n.ListExpression):
            if len(expression.elements)>LIMIT:self.error(expression.token,'The list exceeds 100000 items.','Use a smaller collection.',code='DT4001')
            return self.history.observe(ListValue(self.evaluate(value) for value in expression.elements))
        if isinstance(expression,n.Access): return self.get_item(expression.token,self.evaluate(expression.base),self.evaluate(expression.key))
        if isinstance(expression,n.Call):
            return self.call_value(self.evaluate(expression.callee),[self.evaluate(value) for value in expression.arguments],expression.token)
        return UNHANDLED

    def evaluate_history(self,expression):
        if expression.action in ('played','paused','stopped','completed','started'):
            self.validate_history_reference(expression.subject)
            value=self.evaluate(expression.subject)
            if expression.action not in getattr(value,'dt_actions_supported',()):
                self.error(expression.token,f'was {expression.action} needs a resource that supports this action.',
                           'Use a compatible Audio or Animation handle. These checks do not start, play or wait.',code='DT2404')
            return expression.action in value.actions
        if expression.action=='printed':
            value=self.evaluate(expression.subject)
            if not isinstance(value,str):
                self.error(expression.subject.token,'was printed needs text matching one complete print instruction.',
                    'Use "Health 100" was printed, or convert a value with string(value). Matching is exact, including spaces and internal newlines.',
                    code='DT2403',title='Printed history needs text')
            return self.history.printed(value,expression.token)
        if expression.action=='changed':
            target=self.history_binding(expression.subject)
            if isinstance(target,Binding):return self.history.binding_changed(target)
            owner,key=target
            return self.history.property_fact(owner,key,'changed',expression.token)
        if expression.action=='called':
            self.validate_history_reference(expression.subject)
            if isinstance(expression.subject,n.Variable) and self.scope.lookup(expression.subject.name) is None and expression.subject.name not in self.builtins:
                self.error(expression.subject.token,f'The function {expression.subject.name} is not defined in this scope.',
                           'Define or import the function before checking its call history.',code='DT2404',title='Unknown historical function')
            function=self.evaluate(expression.subject)
            if not isinstance(function,(UserFunction,Builtin)):
                self.error(expression.subject.token,'was called needs a function name or an imported function.',
                           'Use HealSoldier was called without (). A normal value is not a function.',code='DT2404',title='Historical target is not a function')
            return function.called
        if expression.action=='created':
            target=self.history_binding(expression.subject,missing_ok=True)
            if target is None:return False
            if isinstance(target,Binding):return target.created
            owner,key=target
            if isinstance(owner,ModuleValue):return key in owner.exports
            return self.history.property_fact(owner,key,'created',expression.token)
        self.error(expression.token,'This historical action is not implemented.',
                   'Use one of the documented WAS conditions.',code='DT2402')

    def validate_history_reference(self,subject):
        from .history import reference_problem
        issue=reference_problem(subject)
        if issue is not None:
            self.error(issue[0],'A historical target must be a named variable or property and cannot call functions.',
                       'Use HealSoldier was called without (). Store computed values before checking their history.',
                       code='DT2404',title='Invalid historical target')

    def history_binding(self,subject,*,missing_ok=False):
        self.validate_history_reference(subject)
        if isinstance(subject,n.Variable):
            binding=self.scope.lookup(subject.name)
            if binding is None:
                if missing_ok:return None
                if self.scope.was_local(subject.name):
                    self.error(subject.token,f'The local variable {subject.name} is no longer accessible.',
                               'Check its history inside its local block, or declare the value in an enclosing scope.',code='DT2303')
                self.error(subject.token,f'The variable {subject.name} has not been created, so there is no binding history to check.',
                           f'Create it with let {subject.name} = a value before checking whether it changed.',
                           code='DT2404',title='Unknown historical variable')
            return binding
        try:owner=self.evaluate(subject.base)
        except DeltaTextError as error:
            if missing_ok and (error.code in ('DT2001','DT2303') or 'does not exist' in error.message or 'has no export' in error.message):return None
            raise
        key=self.evaluate(subject.key)
        if isinstance(owner,ModuleValue):
            if not isinstance(key,str):self.error(subject.token,'Module member names must be text.',
                'Use helpers.name or helpers["name"].',code='DT2202',title='Invalid module member')
            if owner.scope is not None:
                binding=owner.scope.bindings.get(key)
                if binding is None and not missing_ok:self.error(subject.token,f'The module {owner.name} has no visible binding {key!r}.',
                                             'Check an exported module variable or function.',code='DT2202')
                return binding
            if missing_ok:return owner,key
        if not isinstance(owner,TableValue):
            self.error(subject.token,'Property history currently supports table properties, not individual list or text indexes.',
                       'Check the whole list variable with items was changed, or use a table property.',code='DT2404',title='Unsupported historical reference')
        self.access_key(subject.token,owner,key)
        if not self.history.property_fact(owner,key,'created',subject.token):
            if missing_ok:return None
            self.error(subject.token,f'Table property {key!r} has never been created in this tracking scope.',
                       'Create the property before checking whether it changed.',code='DT2404',title='Unknown historical property')
        return owner,key

    def execute_body(self,body,*,scoped=False):
        if not scoped:
            for statement in body:self.execute(statement)
            return
        parent=self.scope; child=Scope(parent,kind='block'); self.scope=child
        try:
            for statement in body:self.execute(statement)
        finally:
            parent.note_expired(child.bindings)
            parent.note_expired(child.expired_names)
            self.scope=parent

    def loop_body(self,body):
        try: self.execute_body(body,scoped=True)
        except ControlFlow as flow:
            if flow.kind=='break': return False
            if flow.kind!='continue': raise
        return True

    def execute_extension(self,statement):
        if isinstance(statement,n.Make):
            from .catalog import MAKE_CREATORS
            if statement.name:self.ensure_mutable(statement.token,statement.name,statement.scope_mode)
            callee=self.evaluate(statement.constructor.callee)
            if not isinstance(callee,Builtin) or callee.name not in MAKE_CREATORS[statement.kind]:
                self.error(statement.constructor.callee.token,f'MAKE {statement.kind} needs one of these existing constructors: '+', '.join(MAKE_CREATORS[statement.kind])+'.',
                           'Import the matching library and call its constructor after using. Other functions are not creation commands.',code='DT2501',title='Incorrect MAKE constructor')
            if statement.name and callee.name in ('graphics.window','game2d.window'):
                self.error(statement.token,'Graphics/Game windows do not return a named handle.',
                           'Omit named here, or use gui.window for a window property table.',code='DT2501',title='This window has no result handle')
            args=[self.evaluate(arg) for arg in statement.constructor.arguments]
            if statement.name:self.ensure_mutable(statement.token,statement.name,statement.scope_mode)
            value=self.call_value(callee,args,statement.constructor.token)
            if statement.name:self.assign(statement.token,statement.name,value,False,statement.scope_mode)
        elif isinstance(statement,n.Check):
            self.ensure_mutable(statement.token,statement.name)
            result=self.boolean(statement.condition.token,self.evaluate(statement.condition))
            self.assign(statement.token,statement.name,result)
        elif isinstance(statement,n.Continuation):
            if self.boolean(statement.condition.token,self.evaluate(statement.condition)):
                self.execute_body(statement.body,scoped=True)
        elif isinstance(statement,n.SetItem):
            base=self.scoped_value(statement.target.base,statement.scope_mode); key=self.evaluate(statement.target.key)
            self.writable_item(statement.token,base,key)
            value=self.evaluate(statement.value)
            # A function on the right may freeze or resize the destination.
            self.writable_item(statement.token,base,key)
            base[key]=value
        elif isinstance(statement,n.Function):
            self.assign(statement.token,statement.name,UserFunction(statement.name,statement.parameters,statement.body,self.scope,self.filename,self.files.base_directory),True)
        elif isinstance(statement,n.Flow):
            raise ControlFlow(statement.kind,self.evaluate(statement.value) if statement.value else None)
        elif isinstance(statement,n.CallStatement): self.evaluate(statement.expression)
        elif isinstance(statement,n.ForEach):
            value=self.evaluate(statement.iterable)
            if not isinstance(value,(ListValue,TableValue,str)):
                self.error(statement.token,'for each needs a list, table, or text.','Use range(), a list, or keys(table).',code='DT2004')
            for item in list(value):
                self.tick(statement.token); self.ensure_mutable(statement.token,statement.name)
                self.assign(statement.token,statement.name,item)
                if not self.loop_body(statement.body): break
        elif isinstance(statement,n.Try):
            try: self.execute_body(statement.body,scoped=True)
            except DeltaTextError as error:
                if error.code=='DT4001': raise
                value=TableValue(code=error.code,title=error.title,message=error.message,line=error.line,column=error.column,file=error.filename)
                from .data import freeze
                freeze(value); self.assign(statement.token,statement.name,value)
                self.execute_body(statement.handler,scoped=True)
        elif isinstance(statement,n.Import): self.import_module(statement)
        elif isinstance(statement,n.With):
            self.ensure_mutable(statement.token,statement.name)
            path=self.evaluate(statement.path)
            if not isinstance(path,str): self.error(statement.path.token,'A file path must be text.','Use a text path.')
            try: handle=self.files.open(path,statement.mode)
            except FileProblem as error: self.error(statement.token,str(error),'Use a valid file mode and path.',code='DT3002',title='Could not open file',details={'file_kind':error.kind})
            try:
                self.assign(statement.token,statement.name,handle); self.execute_body(statement.body,scoped=True)
            finally: handle.close()
        elif isinstance(statement,n.HandleOperation):
            from .stdlib.files import ManagedFile
            if statement.name: self.ensure_mutable(statement.token,statement.name)
            handle=self.evaluate(statement.handle)
            if not isinstance(handle,ManagedFile): self.error(statement.token,'This value is not an open file.','Use with open ... as file.',code='DT3002')
            try:
                value=self.evaluate(statement.value) if statement.value else None
                result=handle.perform(statement.operation,value)
            except FileProblem as error: self.error(statement.token,str(error),'Check whether the file is open in the required mode.',code='DT3002',details={'file_kind':error.kind})
            if statement.name: self.assign(statement.token,statement.name,result)
        else: return False
        return True

    def scoped_value(self,expression,mode):
        if mode is None:return self.evaluate(expression)
        if isinstance(expression,n.Variable):
            scope=self.scope.global_scope() if mode=='global' else self.scope
            binding=scope.bindings.get(expression.name)
            if binding is None:
                self.error(expression.token,f'The {mode} variable {expression.name} has not been created.',
                    f'Create it first with {mode} let {expression.name} = table(), or use an existing variable.',
                    code='DT2302',title='Unknown scoped variable')
            return binding.value
        if isinstance(expression,n.Access):
            return self.get_item(expression.token,self.scoped_value(expression.base,mode),self.evaluate(expression.key))
        if isinstance(expression,n.Call):
            return self.call_value(self.scoped_value(expression.callee,mode),[self.evaluate(arg) for arg in expression.arguments],expression.token)
        self.error(expression.token,'A scoped assignment needs a named variable or its property.',
                   'Start the destination with a global or local variable name.',code='DT2302')

    def import_module(self,statement):
        self.current_token=statement.token
        if not statement.user_file:
            key='builtin:'+statement.module
            if key not in self.modules: self.modules[key]=make_module(self,statement.module)
            module=self.modules[key]
        else:
            path=Path(statement.module)
            if path.suffix.lower()!='.dt': self.error(statement.token,'Only .dt source modules can be imported.','Use a DeltaText .dt filename.',code='DT2201')
            if not path.is_absolute():
                base = self.module_directory if self.module_directory is not None and self.filename == self.main_filename else self.files.base_directory
                path=base/path
            path=path.resolve(); key=os.path.normcase(str(path))
            if key in self.loading_modules:
                self.error(statement.token,'Circular module import detected.','Move shared definitions to a third module without the circular dependency.',code='DT2203')
            if key not in self.modules:
                if len(self.modules)>=128: self.error(statement.token,'Too many imported modules.','Use fewer than 128 modules.',code='DT4001')
                try:
                    if self.embedded_modules is not None:
                        if key not in self.embedded_modules: raise ValueError('This module is absent from the exported bundle. Rebuild the program.')
                        source = self.embedded_modules[key]
                    else:
                        with path.open('r',encoding='utf-8-sig',newline='') as stream: source=stream.read(5*1024*1024+1)
                    if len(source.encode('utf-8'))>5*1024*1024: raise ValueError('Module source exceeds 5 MB.')
                except (OSError,ValueError,UnicodeError) as error:
                    self.error(statement.token,f'Could not load module {statement.module!r}: {error}','Check the .dt path relative to the importing file.',code='DT2201',title='Module not found')
                self.source_map[str(path)] = source
                program=compile_source(source,str(path)); module=ModuleValue(path.stem,{},Scope(kind='module',label=path.stem))
                if getattr(self.files,'protect_imports',False):
                    self.files.protected.add(os.path.normcase(str(path)))
                saved=self.scope,self.filename,self.files.base_directory
                self.loading_modules.append(key); self.scope,self.filename,self.files.base_directory=module.scope,str(path),path.parent
                try: self.execute_body(program)
                finally: self.loading_modules.pop(); self.scope,self.filename,self.files.base_directory=saved
                self.modules[key]=module
            module=self.modules[key]
        name=statement.alias or (Path(statement.module).stem if statement.user_file else statement.module)
        if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',name): self.error(statement.token,'The module needs a valid alias.','Add as helpers to this import.',code='DT2202')
        existing=self.scope.lookup(name)
        if existing is not None and existing.value is module: return
        self.assign(statement.token,name,module,True)
