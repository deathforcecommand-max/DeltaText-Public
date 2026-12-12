"""Additional English-first statements, leaving established statements intact."""
from . import nodes as n
from .lexer import Token

NEW_WORDS = frozenset('function return call for each break continue try catch with open reading writing appending creating as import table named modulo power global local then do previous was printed changed called created check'.split())


class GrammarExtension:
    def make_statement(self,token,scope_mode=None):
        from .catalog import MAKE_CREATORS
        if self.current.kind=='EOF':
            self.error('MAKE needs a creation type, such as table or file.','Use make table named soldier.',token,
                       code='DT2501',title='Incomplete MAKE instruction',incomplete=True)
        kind=self.advance()
        def fail(message,at=None,details=None,incomplete=False):
            self.error(message,'Use make table named soldier, make file named "data.txt", or make button named action using gui.button(...).',
                       at or kind,code='DT2501',title='Invalid MAKE instruction',incomplete=incomplete,details=details or {})
        if kind.word=='table':
            if not self.word('named'):
                at=self.source_offset(self.current)
                details={'repair_title':'Add named before the table name','repair':{'start':at,'end':at,'replacement':'named '}} if self.current.kind=='WORD' and self.current.word not in self.reserved else {}
                fail('MAKE TABLE needs named followed by a variable name.',self.current,details,incomplete=self.current.kind=='EOF')
            name=self.name();self.expect('DOT')
            return n.Assign(token,name,n.Call(token,n.Variable(token,'table'),[]),False,scope_mode)
        if kind.word=='file':
            if scope_mode:fail('A file path is not a scoped variable. Use global/local on a named table or library object.')
            self.word('named');path=self.expression();self.expect('DOT')
            return n.FileOperation(token,'create',path,None,None)
        if kind.word not in MAKE_CREATORS:
            fail('Folder creation is not implemented. MAKE cannot create folders.' if kind.word=='folder' else
                 'This MAKE creation type is not implemented. Use table, file, or a documented library creation type.')
        name=self.name() if self.word('named') else None
        if scope_mode and name is None:fail('A scoped MAKE needs named followed by the variable receiving the result.')
        if not self.word('using'):fail('This library creation needs using followed by its existing constructor call.',self.current,incomplete=self.current.kind=='EOF')
        constructor=self.expression();self.expect('DOT')
        if not isinstance(constructor,n.Call):fail('After using, call an existing constructor with parentheses and its arguments.',constructor.token)
        from .history import reference_problem
        if reference_problem(constructor.callee):fail('Use a named library constructor, not an expression that calls another function to find one.',constructor.token)
        return n.Make(token,kind.word,name,constructor,scope_mode)

    def postfix(self, base=None):
        value = self.atom() if base is None else base
        while True:
            token = self.current
            if token.kind == 'LPAREN':
                self.advance(); self.group_depth += 1
                if self.group_depth > 64:
                    self.error('Calls are nested more than 64 levels deep.', 'Split the expression.', token)
                args = []
                if self.current.kind != 'RPAREN':
                    args.append(self.expression())
                    while self.current.kind == 'COMMA':
                        self.advance(); args.append(self.expression())
                        if len(args) > 256: self.error('A call has too many arguments.', 'Use at most 256 arguments.')
                self.expect('RPAREN', opener=token); self.group_depth -= 1
                value = n.Call(token, value, args)
            elif token.kind == 'LBRACKET':
                self.advance(); key = self.expression(); self.expect('RBRACKET')
                value = n.Access(token, value, key)
            elif (token.kind == 'DOT' and self.tokens[self.position+1].kind == 'WORD'
                  and (self.tokens[self.position+1].word not in self.statement_words or self.tokens[self.position+1].word in ('when','make','open')) and self.tokens[self.position+1].word not in ('end','else')
                  and self.position and self.token_end(self.tokens[self.position-1]) == self.source_offset(token)
                  and self.source_offset(self.tokens[self.position+1]) == self.source_offset(token)+1):
                self.advance(); key = self.advance()
                value = n.Access(token, value, n.Literal(key, key.value))
            else:
                return value

    def power_expression(self):
        value = self.postfix()
        if self.current.word == 'power' or self.current.kind == 'POWER':
            token = self.advance(); value = n.Binary(token, 'power', value, self.unary())
        return value

    def extension_statement(self, token):
        word = token.word
        if word=='check':
            if not self.word('if'):
                at=self.source_offset(self.current)
                self.error('CHECK starts with check if, followed by a Boolean condition.',
                    'Use check if Health is less than 50, store in injured.',code='DT2406',title='Invalid CHECK instruction',
                    incomplete=self.current.kind=='EOF',details={'repair':{'start':at,'end':at,'replacement':'if '}})
            condition=self.conditional_expression(continuation=True)
            if self.current.kind!='COMMA':
                at=self.source_offset(self.current)
                details={'repair':{'start':at,'end':at,'replacement':', '}} if self.current.word=='store' else {}
                self.error('CHECK needs a comma and store in after its condition so it knows where to save true or false.',
                    'Use check if Health < 50, store in injured. CHECK is one instruction and needs no end check.',
                    code='DT2406',title='CHECK result destination is missing',incomplete=self.current.kind=='EOF',details=details)
            self.advance();self.expect_word('store');self.expect_word('in')
            name_token=self.current;name=self.name()
            if (self.current.kind=='DOT' and self.tokens[self.position+1].kind=='WORD'
                and self.token_end(name_token)==self.source_offset(self.current)
                and self.source_offset(self.tokens[self.position+1])==self.source_offset(self.current)+1):
                self.error('CHECK stores its result in one variable name, not a property or index.',
                    'Store in a variable first, then use set table.property = result if needed.',code='DT2406',title='Invalid CHECK destination')
            if self.current.kind=='LBRACKET':
                self.error('CHECK needs a variable destination, not a list index.',
                    'Store in a variable first, then assign that value to the list item.',code='DT2406',title='Invalid CHECK destination')
            self.expect('DOT');return n.Check(token,condition,name)
        if word=='then':
            if self.word('if'):
                kind='if';condition=self.conditional_expression(continuation=True)
            elif self.word('do'):
                kind='do';condition=n.Previous(token)
            else:
                self.error('THEN needs an implemented continuation form.',
                           'Use then if previous is true ... end then if, or then do ... end then do.',
                           code='DT2405',title='Invalid THEN instruction',incomplete=self.current.kind=='EOF')
            self.expect('DOT')
            body=self.block();self.end_continuation(kind,token)
            return n.Continuation(token,condition,body,kind)
        if word == 'function':
            name = self.name(); self.expect('LPAREN'); parameters = []
            if self.current.kind != 'RPAREN':
                parameters.append(self.name())
                while self.current.kind == 'COMMA': self.advance(); parameters.append(self.name())
            if len(parameters) > 64 or len(set(parameters)) != len(parameters):
                self.error('Function parameter names must be unique, with at most 64 parameters.', 'Give each parameter its own name.', token, code='DT2101')
            self.expect('RPAREN'); self.expect('DOT')
            old_loop = self.loop_depth; self.loop_depth = 0; self.function_depth += 1
            try: body = self.block()
            finally: self.function_depth -= 1; self.loop_depth = old_loop
            self.end_block('function', token)
            return n.Function(token, name, parameters, body)
        if word in ('return', 'break', 'continue'):
            if word == 'return' and not self.function_depth or word != 'return' and not self.loop_depth:
                self.error(f'{word} is outside its function or loop.', 'Use return inside a function; use break/continue inside its own loop.', token, code='DT2103')
            boundary_return = self.implicit_end() and (self.current.kind == 'EOF' or self.current.word in
                set(self.statement_words) | {'global','local','then','check','end','else','catch','return','break','continue','for','with','try','function','import','call'})
            value = self.expression() if word == 'return' and self.current.kind != 'DOT' and not boundary_return else None
            self.expect('DOT'); return n.Flow(token, word, value)
        if word == 'call':
            value = self.expression(); self.expect('DOT')
            if not isinstance(value, n.Call): self.error('call needs a function call.', 'Use call greet(name).', token, code='DT2102')
            return n.CallStatement(token, value)
        if word == 'for':
            self.expect_word('each'); name = self.name(); self.expect_word('in'); value = self.expression(); self.expect('DOT')
            self.loop_depth += 1
            try: body = self.block()
            finally: self.loop_depth -= 1
            self.end_block('for', token); return n.ForEach(token, name, value, body)
        if word == 'try':
            self.expect('DOT'); body = self.block(stops=('catch','end'))
            self.expect_word('catch'); name = self.name(); self.expect('DOT')
            handler = self.block(); self.end_block('try', token)
            return n.Try(token, body, name, handler)
        if word == 'import':
            target = self.advance()
            if target.kind not in ('TEXT','WORD'):
                self.error('import needs a library name or quoted .dt filename.', 'Use import math. or import "helpers.dt".', target, code='DT2201')
            alias = self.name() if self.word('as') else None
            if target.kind == 'TEXT' and alias is None:
                from pathlib import Path
                import re
                default = Path(target.value).stem
                if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', default) or default.lower() in self.reserved:
                    self.error('This module filename needs an explicit alias.', 'Add as helpers before the period, for example import "my-tools.dt" as helpers.', target, code='DT2202')
            self.expect('DOT'); return n.Import(token, target.value, alias, target.kind == 'TEXT')
        if word == 'with':
            self.expect_word('open'); path = self.expression(); self.expect_word('for'); mode = self.advance()
            if mode.kind not in ('WORD','TEXT'): self.error('Expected a file mode.', 'Use reading, writing, appending, creating, or "r", "w", "a", "x".', mode, code='DT3002')
            self.expect_word('as')
            name = self.advance().value if self.current.word == 'file' else self.name()
            self.expect('DOT'); body = self.block(); self.end_block('with', token)
            return n.With(token, path, mode.value, name, body)
        return None
