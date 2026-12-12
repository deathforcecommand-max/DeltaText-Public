"""AST execution with injectable console input and output."""

from decimal import Context, Decimal, DecimalException, localcontext
import os

from .environment import Scope
from .errors import DeltaTextError
from .compiler import compile_source
from .nodes import Assign, Ask, Binary, FileOperation, If, Literal, Print, Repeat, Unary, Variable, While
from .stdlib.files import FileProblem, FileService
from .values import display, is_number, type_name, NUMERIC_CONTEXT
from .runtime_extension import RuntimeExtension, UNHANDLED
from .history import ActionHistory


class Interpreter(RuntimeExtension):
    def __init__(self, *, output_fn=print, input_fn=input, max_steps=100_000, base_directory=None, embedded_modules=None):
        if type(max_steps) is not int or max_steps < 1:
            raise ValueError("max_steps must be a positive integer")
        self.output_fn = output_fn
        self.input_fn = input_fn
        self.scope = Scope()
        self.history = ActionHistory(self)
        self.filename = "<source>"
        self.max_steps = max_steps
        self.steps = 0
        self.files = FileService(base_directory)
        self.initialize_extensions()
        self.embedded_modules = None if embedded_modules is None else {
            os.path.normcase(str((self.files.base_directory / name).resolve())): source for name, source in embedded_modules.items()}
        self.source_map = {}
        self.module_directory = None

    def error(self, token, message, suggestion, **diagnostic):
        raise DeltaTextError(message, filename=self.filename, line=token.line,
                             column=token.column, suggestion=suggestion, **diagnostic)

    def assign(self, token, name, value, permanent=False, mode=None):
        try:
            previous=self.scope.assignment_scope(name,mode).bindings.get(name)
            changed=previous is not None and (self.history.binding_changed(previous) or not self.equal(previous.value,value))
            binding=self.scope.assign(name, value, permanent, mode)
            self.history.observe(value)
            binding.changed=changed;binding.value_version=self.history.version(value)
            return binding
        except ValueError as error:
            self.error(token, str(error), "Use a new name, or use set or let to update a mutable variable.")

    def ensure_mutable(self, token, name, mode=None):
        binding = self.scope.assignment_scope(name,mode).bindings.get(name)
        if binding is not None and binding.permanent:
            self.error(token, f"The variable {name} is permanent.", "Store the result in a mutable variable.")

    def number(self, token, value):
        if not is_number(value):
            self.error(token, f"Arithmetic needs numbers; received {type_name(value)}.",
                       "Use numeric values. Text and Boolean values are not automatically converted.")
        return value

    def boolean(self, token, value):
        if type(value) is not bool:
            self.error(token, f"A condition needs true or false; received {type_name(value)}.",
                       "Use a comparison, such as health is greater than 0.")
        return value

    def tick(self, token):
        self.steps += 1
        if self.steps > self.max_steps:
            self.error(token, f"Execution stopped after reaching the {self.max_steps} step limit.",
                       "Check whether your loop can finish, or increase --max-steps for a longer program.")

    def evaluate(self, expression):
        extension=self.evaluate_extension(expression)
        if extension is not UNHANDLED: return extension
        if isinstance(expression, Literal):
            return expression.value
        if isinstance(expression, Variable):
            binding = self.scope.lookup(expression.name)
            if binding is None:
                if self.scope.was_local(expression.name):
                    self.error(expression.token,f'The local variable {expression.name} belonged to a scope that has ended.',
                               'Declare the value in an enclosing scope if you need it after the block or function ends.',
                               code='DT2303',title='Local variable is out of scope')
                self.error(expression.token, f"The variable {expression.name} has not been created.",
                           f"Create it first with set {expression.name} to a value.")
            return binding.value
        if isinstance(expression, Unary):
            if expression.operator == "not":
                return not self.boolean(expression.token, self.evaluate(expression.operand))
            value = self.number(expression.token, self.evaluate(expression.operand))
            if expression.operator == "minus":
                return value.copy_negate() if isinstance(value, Decimal) else -value
            return value
        if isinstance(expression, Binary):
            if expression.operator in ("and", "or"):
                left = self.boolean(expression.token, self.evaluate(expression.left))
                if expression.operator == "and" and not left:
                    return False
                if expression.operator == "or" and left:
                    return True
                return self.boolean(expression.token, self.evaluate(expression.right))
            if expression.operator in ("==", "!="):
                left = self.evaluate(expression.left)
                right = self.evaluate(expression.right)
                equal = self.equal(left,right)
                return equal if expression.operator == "==" else not equal
            left = self.number(expression.token, self.evaluate(expression.left))
            right = self.number(expression.token, self.evaluate(expression.right))
            if expression.operator in (">", "<", ">=", "<="):
                return {">": lambda: left > right, "<": lambda: left < right,
                        ">=": lambda: left >= right, "<=": lambda: left <= right}[expression.operator]()
            if expression.operator in ("divide",'modulo') and right == 0:
                self.error(expression.token, "A number cannot be divided by zero.", "Use a divisor other than zero.")
            if expression.operator=='power' and left==0 and right<0:
                self.error(expression.token,'A number cannot be divided by zero.','Use a nonzero base for a negative power.')
            try:
                if expression.operator=='power':
                    if not (type(right) is int or isinstance(right,Decimal) and right==right.to_integral_value()) or abs(right)>1000:
                        self.error(expression.token,'Power needs an integer exponent between -1000 and 1000.','Use a smaller whole-number exponent.',code='DT4001')
                    if type(left) is int and right>0 and max(0,left.bit_length()-1)*int(right)>3322:
                        self.error(expression.token,'This numeric result is too large.','Use smaller numbers.',code='DT4001')
                with localcontext(NUMERIC_CONTEXT):
                    result = {"plus": lambda: left + right, "minus": lambda: left - right,
                              "multiply": lambda: left * right,
                              "divide": lambda: Decimal(left) / Decimal(right),
                              'modulo': lambda:self.modulo(left,right),
                              'power': lambda: left**int(right) if type(left) is int and right>=0 else Decimal(left)**int(right)}[expression.operator]()
                return self.checked_number(expression.token,result)
            except DecimalException:
                self.error(expression.token, "This decimal operation could not be completed.", "Use smaller numeric values.")
        raise AssertionError(f"Unhandled expression: {type(expression).__name__}")

    def checked_number(self,token,value):
        if (type(value) is int and value.bit_length()>3322) or (isinstance(value,Decimal) and (not value.is_finite() or abs(value.adjusted())>1000)):
            self.error(token,'This numeric result is too large or too small.','Use smaller numbers within the documented limits.',code='DT4001')
        return value

    @staticmethod
    def modulo(left,right):
        result=left%right
        return result+right if result!=0 and (result<0)!=(right<0) else result

    def execute(self, statement):
        self.tick(statement.token)
        self.current_token=statement.token
        if self.execute_extension(statement): return
        if isinstance(statement, Print):
            text=" ".join(display(self.evaluate(value)) for value in statement.values)
            self.output_fn(text)
            self.history.record_output(text)
            return
        if isinstance(statement, Assign):
            self.ensure_mutable(statement.token, statement.name, statement.scope_mode)
            self.assign(statement.token, statement.name, self.evaluate(statement.value), statement.permanent,statement.scope_mode)
            return
        if isinstance(statement, Ask):
            self.ensure_mutable(statement.token, statement.name)
            prompt = self.evaluate(statement.prompt)
            if not isinstance(prompt, str):
                self.error(statement.prompt.token, "The ask prompt must be text.", "Use text Your question end text as the prompt.")
            try:
                answer = self.input_fn(prompt)
            except EOFError:
                self.error(statement.token, "No input was available for this question.", "Provide input through the console or standard input.")
            self.assign(statement.token, statement.name, answer)
            return
        if isinstance(statement, If):
            for condition, body in statement.branches:
                if self.boolean(condition.token, self.evaluate(condition)):
                    self.execute_body(body,scoped=True)
                    self.scope.previous_condition=True
                    return
            self.execute_body(statement.otherwise,scoped=True)
            self.scope.previous_condition=False
            return
        if isinstance(statement, Repeat):
            count = self.evaluate(statement.count)
            if type(count) is not int or count < 0:
                self.error(statement.count.token, "A repeat count must be a nonnegative integer.",
                           "Use a whole number such as repeat 5 times.")
            for _ in range(count):
                self.tick(statement.token)
                if not self.loop_body(statement.body): break
            return
        if isinstance(statement, While):
            while True:
                self.tick(statement.token)
                if not self.boolean(statement.condition.token, self.evaluate(statement.condition)):
                    break
                if not self.loop_body(statement.body): break
            return
        if isinstance(statement, FileOperation):
            if statement.name is not None:
                self.ensure_mutable(statement.token, statement.name)
            path = self.evaluate(statement.path)
            if not isinstance(path, str):
                self.error(statement.path.token, "A file path must be text.", "Use text filename.txt end text, or a variable containing text.")
            content = self.evaluate(statement.value) if statement.value is not None else None
            if statement.operation in ("write", "append") and not isinstance(content, str):
                self.error(statement.value.token, "File contents must be text.", "Use a text literal or a text variable as the contents.")
            try:
                result = self.files.perform(statement.operation, path, content)
            except FileProblem as error:
                self.error(statement.path.token, str(error), "Check the path, its parent folder, permissions, and UTF-8 encoding.",
                           code='DT3001', title='File operation failed', details={'file_kind':error.kind})
            if statement.name is not None:
                self.assign(statement.token, statement.name, result)
            return
        raise AssertionError(f"Unhandled statement: {type(statement).__name__}")

    def run(self, source, filename="<source>"):
        self.source_map[filename] = source
        return self.execute_program(compile_source(source, filename), filename)

    def execute_program(self, program, filename="<source>"):
        self.filename = filename
        self.main_filename = filename
        self.steps = 0
        try:
            for statement in program:
                self.execute(statement)
        except RecursionError:
            raise DeltaTextError("This program is nested too deeply.", filename=filename,
                                 suggestion="Use shorter expressions and fewer nested blocks.") from None
        return self
