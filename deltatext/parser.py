"""Recursive-descent parser. Full syntax is checked before execution."""

from difflib import get_close_matches
from dataclasses import replace
from decimal import Decimal
from .errors import DeltaTextError
from .nodes import Assign, Ask, Binary, FileOperation, If, Literal, Print, Repeat, Unary, Variable, While
from . import nodes as n
from .grammar_extension import GrammarExtension, NEW_WORDS


RESERVED = frozenset("""
print text end set let pset plet to ask store in true false null
plus minus multiply divide if else is equals not greater less than or equal and
repeat times while create file write append read
""".split())
STATEMENTS = ("print", "set", "let", "pset", "plet", "ask", "if", "repeat", "while",
              "create", "write", "append", "read", "open", "when", "make")


class Parser(GrammarExtension):
    reserved = RESERVED
    statement_words = STATEMENTS
    def __init__(self, tokens, filename="<source>", *, source=None, optional_terminators=False):
        self.tokens = tokens
        self.filename = filename
        self.position = 0
        self.block_depth = 0
        self.group_depth = 0
        self.source = source
        self.loop_depth = 0
        self.function_depth = 0
        self.instruction_start = 0
        self.optional_terminators = optional_terminators
        self.terminators = []
        if hasattr(tokens,'ends') and not hasattr(tokens,'spans'):
            tokens.spans = {id(token):(tokens.starts[i],tokens.ends[i],tokens.end_lines[i])
                           for i,token in enumerate(tokens)}
        self.spans = getattr(tokens,'spans',{})
        self.split_else_lines = set()
        self.condition_context = None
        self.choice_depth = None

    def implicit_end(self):
        if not self.optional_terminators or not self.position: return False
        previous = self.tokens[self.position-1]
        end_line = self.spans[id(previous)][2] if id(previous) in self.spans else previous.line
        return self.current.kind == 'EOF' or self.current.line > end_line

    @property
    def current(self):
        return self.tokens[self.position]

    def advance(self):
        token = self.current
        if token.kind != "EOF":
            self.position += 1
        return token

    def error(self, message, suggestion, token=None, *, incomplete=False, **diagnostic):
        token = token or self.current
        raise DeltaTextError(message, filename=self.filename, line=token.line,
                             column=token.column, suggestion=suggestion, incomplete=incomplete, **diagnostic)

    def source_offset(self, token):
        if id(token) in self.spans: return self.spans[id(token)][0]
        from .diagnostics import offset
        return offset(self.source or '', token.line, token.column)

    def token_end(self, token):
        if id(token) in self.spans: return self.spans[id(token)][1]
        from .diagnostics import token_end
        return token_end(self.source or '', token)

    def expect(self, kind, *, opener=None):
        if kind == 'DOT' and self.current.kind != 'DOT' and self.optional_terminators:
            self.unexpected_clause(known_only=True)
        if kind == 'DOT' and self.current.kind != 'DOT' and self.implicit_end():
            end = self.token_end(self.tokens[self.position-1])
            self.terminators.append((end,end,True))
            return self.current  # No physical token is consumed or source inserted.
        if self.current.kind != kind:
            if kind == 'DOT':
                self.unexpected_clause()
            if self.current.kind == 'RPAREN' and kind != 'RPAREN':
                self.error('This closing parenthesis has no matching opening parenthesis.', 'Add ( before the grouped values, or remove this ).')
            if kind == "RPAREN":
                self.error("This opening parenthesis needs a closing parenthesis.",
                           "Add ) after the values in this group.", opener,
                           incomplete=self.current.kind == "EOF",
                           details={'insertion_offset':self.source_offset(self.current)})
            if kind == 'RBRACKET':
                self.error('This list or index needs a closing square bracket.', 'Add ] after the list items or index expression.',
                           incomplete=self.current.kind == 'EOF', code='DT1015', title='Missing closing bracket',
                           details={'repair':{'start':self.source_offset(self.current), 'end':self.source_offset(self.current), 'replacement':']'}})
            if kind == 'DOT' and self.source is not None and self.position:
                end = self.token_end(self.tokens[self.position - 1])
                from .lexer import Token
                preceding = self.source[:end]
                location = Token('', '', preceding.count('\n')+1, len(preceding.rsplit('\n',1)[-1])+1)
                if self.optional_terminators:
                    self.error('These instructions need a separator on the same line.',
                               'Put a period between instructions on one line, or start the next instruction on a new line.',
                               location, code='DT1002', title='Missing instruction separator', details={'separator':True})
                self.error('This instruction needs a period.',
                           'Add a period at the end of this instruction, before any comment or following instruction.',
                           location, incomplete=self.current.kind == 'EOF')
            if kind == 'COMMA':
                self.error('Expected comma here. The prompt or file path must be separated from its destination.',
                           'Add a comma before store in, for example: ask "Name?", store in name.',
                           code='DT1014', title='Missing destination comma',
                           details={'repair': {'start':self.source_offset(self.current),
                                              'end':self.source_offset(self.current), 'replacement':', '}}
                           if self.current.word == 'store' else {}, incomplete=self.current.kind == 'EOF')
            self.error("This instruction needs a period." if kind == "DOT" else f"Expected {kind.lower()} here.",
                       "End every instruction with a period." if kind == "DOT" else "Check this instruction's syntax.",
                       incomplete=self.current.kind == "EOF")
        if kind == 'DOT':
            self.terminators.append((self.source_offset(self.current),self.token_end(self.current),False))
        return self.advance()

    def unexpected_clause(self, *, known_only=False):
        """Recognize invalid leftovers without accepting or discarding tokens."""
        start = self.position
        at = start + (self.current.kind == 'COMMA')
        tail = self.tokens[at:at+4]
        if (len(tail) == 4 and tail[0].word == 'store' and tail[1].word == 'in'
                and tail[2].kind == 'WORD' and tail[2].word not in RESERVED
                and (tail[3].kind == 'DOT' or self.optional_terminators and (tail[3].kind=='EOF' or tail[3].line>tail[2].line)
                     or known_only and tail[3].kind == 'RPAREN'
                     and self.tokens[at+4].kind == 'DOT')):
            first = self.tokens[self.instruction_start]
            assignment_at=self.instruction_start+(first.word in ('global','local'))
            assignment_word=self.tokens[assignment_at].word
            name = tail[2].value
            conditional=first.word in ('if','when','while','repeat') or first.word=='then' and self.tokens[self.instruction_start+1].word in ('if','do')
            safe = conditional
            assignment = assignment_word in ('let','set','plet','pset')
            # Indexed/property assignments are deliberately excluded.
            separator = self.tokens[min(assignment_at+2,len(self.tokens)-1)]
            if assignment and (separator.kind == 'ASSIGN' or separator.word == 'to'):
                safe = self.tokens[assignment_at+1].value == name
            duplicate = first.word in ('ask','read','check') and self.tokens[start-1].value == name
            safe = safe or duplicate
            a, b = self.source_offset(self.current), self.token_end(tail[2])
            safe = safe and '#!' not in (self.source or '')[a:b]
            details = {'highlight_start':a, 'highlight_end':b}
            if safe:
                previous_end = self.token_end(self.tokens[start-1])
                removal_start = previous_end if not (self.source or '')[previous_end:a].strip() else a
                details['repair'] = {'start':removal_start, 'end':b, 'replacement':''}
                details['repair_title'] = 'Remove the unnecessary store in clause'
                details['allow_open_block'] = conditional
            why = ('This instruction already names the same destination.' if safe and (assignment or duplicate) else
                   'A conditional or loop block does not use store in to save a result. CHECK can store a Boolean.' if safe else
                   'CHECK has one destination. These destination names differ, so choose which one you meant.' if first.word=='check' else
                   'store in belongs to ask, read and check instructions that receive or store a value.')
            self.error(f'The extra store in {name} part does not belong here. {why}',
                       'Remove this extra part. You can keep a final period if one is present.' if safe else
                       'Check which instruction you meant. Use ask/read/check to receive or store a value, or remove store in if you only meant the instruction before it.',
                       code='DT1016', title='Unexpected extra clause', details=details)
        if known_only:
            return
        # Do not mistake the next instruction (even on the same line) for junk.
        starters = set(STATEMENTS) | {'global','local','then','check','end','else','catch','function','return','call','for','break','continue','try','with','import'}
        if self.current.kind == 'EOF' or self.current.word in starters:
            return
        row = self.current.line
        for token in self.tokens[start:start+256]:
            if token.kind == 'EOF' and self.optional_terminators:
                self.error('There is extra code after this instruction\'s value.',
                           'Check whether an operator is missing or the extra part belongs in another instruction. No removal is suggested because the intended change is unclear.',
                           code='DT1016',title='Unexpected extra code',
                           details={'highlight_start':self.source_offset(self.current),'highlight_end':self.source_offset(token)})
            if token.line != row or token.kind == 'EOF' or token.word in starters:
                return
            if token.kind == 'DOT':
                self.error('There is extra code after this instruction\'s value, before its final period.',
                           'Check whether an operator is missing or the extra part belongs in another instruction. No removal is suggested because either change could affect what you meant.',
                           code='DT1016', title='Unexpected extra code',
                           details={'highlight_start':self.source_offset(self.current), 'highlight_end':self.source_offset(token)})
                return

    def word(self, value):
        if self.current.word == value:
            return self.advance()
        return None

    def expect_word(self, value):
        token = self.word(value)
        if token is None:
            examples = {'file':'Use read file "data.txt", store in contents.',
                        'times':'Use repeat 3 times. followed by its body and end repeat.',
                        'store':'Use a comma followed by store in and the destination name.',
                        'in':'Use store in followed by the destination name.',
                        'than':'Use is less than 100 or is greater than 100.',
                        'to':'Use write "contents" to file "data.txt".'}
            at = self.source_offset(self.current)
            self.error(f"Expected {value} here. This instruction is missing the keyword {value}.",
                       examples.get(value, f"Use {value} in this part of the instruction."),
                       incomplete=self.current.kind == "EOF", code='DT1013', title='Missing instruction keyword',
                       details={'repair':{'start':at, 'end':at, 'replacement':value+' '}})
        return token

    def name(self):
        token = self.current
        if token.kind != "WORD" or token.word in RESERVED:
            self.error("Expected a variable name here.",
                       "Choose one word starting with a letter or underscore; do not use a reserved keyword.",
                       incomplete=self.current.kind == "EOF")
        return self.advance().value

    def expression(self):
        left = self.conjunction()
        anchor=self.choice_anchor(left)
        shorthand=False
        while self.current.word == "or":
            token = self.advance()
            start=self.position
            value=None
            if self.choice_depth == self.group_depth and anchor is not None:
                if self.current.kind in ('TEXT','NUMBER','PLUS','MINUS','LPAREN') or self.current.word=='null':
                    candidate=self.additive()
                    literal=candidate.operand if isinstance(candidate,Unary) and candidate.operator in ('plus','minus') else candidate
                    full_comparison=(self.current.kind in ('EQ','NE','ASSIGN','LT','GT','LE','GE') or self.current.word in ('is','equals','was'))
                    if isinstance(literal,Literal) and type(literal.value) is not bool and not full_comparison:value=candidate
                    else:self.position=start
            if value is not None:
                if isinstance(anchor,Binary) and anchor.operator!='==':self.choice_error(token)
                subject=anchor.left if isinstance(anchor,Binary) else anchor.subject
                if not isinstance(subject,n.ChoiceSubject):
                    subject=n.ChoiceSubject(subject.token,subject)
                    replacement=replace(anchor,left=subject) if isinstance(anchor,Binary) else replace(anchor,subject=subject)
                    left=self.replace_choice_anchor(left,anchor,replacement)
                right=Binary(token,'==',subject,value)
                anchor=right
                # AND binds more tightly than OR, exactly as before this update.
                while self.current.word=='and':
                    conjunction=self.advance()
                    tail=self.negation()
                    right=Binary(conjunction,'and',right,tail)
                    anchor=self.choice_anchor(tail) or anchor
                shorthand=True
            else:
                right=self.conjunction()
                anchor=self.choice_anchor(right)
            left = Binary(token, "or", left, right)
        if shorthand:left=n.ChoiceGroup(left.token,left)
        pending = [(left, 1)]
        while pending:
            node, depth = pending.pop()
            if depth > 128:
                self.error("This expression is more than 128 levels deep.",
                           "Use intermediate variables to split the expression into smaller parts.", node.token)
            if isinstance(node, Unary):
                pending.append((node.operand, depth + 1))
            elif isinstance(node, Binary):
                pending.extend(((node.left, depth + 1), (node.right, depth + 1)))
            elif isinstance(node, n.Call):
                pending.extend((child,depth+1) for child in [node.callee,*node.arguments])
            elif isinstance(node, n.Access):
                pending.extend(((node.base,depth+1),(node.key,depth+1)))
            elif isinstance(node, n.ListExpression):
                pending.extend((child,depth+1) for child in node.elements)
            elif isinstance(node,n.Historical):pending.append((node.subject,depth+1))
            elif isinstance(node,n.ChoiceComparison):
                pending.extend((child,depth+1) for child in [node.subject,*node.choices])
            elif isinstance(node,(n.ChoiceGroup,n.ChoiceSubject)):pending.append((node.value,depth+1))
        return left

    def conjunction(self):
        left = self.negation()
        while self.current.word == "and":
            token = self.advance()
            left = Binary(token, "and", left, self.negation())
        return left

    def negation(self):
        operators = []
        while self.current.word == "not":
            operators.append(self.advance())
        result = self.comparison()
        for token in reversed(operators):
            result = Unary(token, "not", result)
        return result

    def comparison(self):
        left = self.additive()
        if self.current.word=='was':
            from .history import SUPPORTED_ACTIONS,reference_problem
            token=self.advance();negated=bool(self.word('not'));action=self.current
            if action.word not in SUPPORTED_ACTIONS:
                self.error('WAS needs an implemented historical action after was or was not.',
                           'Supported actions: '+', '.join(sorted(SUPPORTED_ACTIONS))+'. Other event words are future features, not usable conditions yet.',
                           action,code='DT2402',title='Unsupported historical condition',incomplete=action.kind=='EOF')
            self.advance()
            issue=reference_problem(left) if action.word!='printed' else None
            if issue is not None:
                location,reason=issue
                self.error('A WAS reference cannot execute a function to find its target.' if reason=='call' else
                           'This WAS action needs a named variable or property, not a computed value.',
                           'Use HealSoldier was called without (), or store a computed result in a variable before checking that variable.',
                           location,code='DT2404',title='Invalid historical target')
            return n.Historical(token,left,action.word,negated)
        operator_start = self.position
        token = self.current
        operator = None
        if token.kind in ('LT','GT','LE','GE'):
            self.advance(); operator = {'LT':'<','GT':'>','LE':'<=','GE':'>='}[token.kind]
        elif token.kind in ("EQ", "NE", "ASSIGN"):
            self.advance()
            operator = "!=" if token.kind == "NE" else "=="
        elif self.word("equals"):
            operator = "=="
        elif self.word("is"):
            if self.word("not"):
                operator = "!="
            elif self.current.word in ("greater", "less"):
                direction = self.advance().word
                self.expect_word("than")
                operator = ">" if direction == "greater" else "<"
                if self.word("or"):
                    self.expect_word("equal")
                    self.expect_word("to")
                    operator += "="
            else:
                operator = "=="
        if operator is None:
            if self.current.word in ('less', 'greater'):
                direction = self.current.word
                self.comparison_error(operator_start, [
                    (f'is {direction} than', 'Use is before the ordering words.'),
                    (f'is {direction} than or equal to', 'Include values equal to the boundary.')], ambiguous=True)
            return left
        if self.current.kind in ('ASSIGN','EQ','NE','LT','GT','LE','GE') or self.current.word in ('is','equals','equal','greater','less','than','not'):
            if operator in ('<','>','<=','>='):
                direction = 'less' if operator.startswith('<') else 'greater'
                choices = [(f'is {direction} than', 'Strict comparison: the boundary itself does not match.'),
                           (f'is {direction} than or equal to', 'Inclusive comparison: the boundary also matches.')]
                ambiguous = True
            else:
                conflict = (operator == '==' and (self.current.kind == 'NE' or self.current.word == 'not')
                            or operator == '!=' and self.current.kind == 'EQ')
                choices = [('is not' if operator == '!=' else 'is', 'Compare values for inequality.' if operator == '!=' else 'Compare values for equality.')]
                if conflict:
                    choices.append(('is' if operator == '!=' else 'is not', 'Choose this only if you intended the opposite comparison.'))
                ambiguous = bool(conflict)
            self.comparison_error(operator_start, choices, ambiguous=ambiguous)
        result = Binary(token, operator, left, self.additive())
        if self.current.word in ("is", "equals") or self.current.kind in ("EQ", "NE", "ASSIGN",'LT','GT','LE','GE'):
            self.error("Comparisons cannot be chained together.",
                       "Write separate comparisons joined by and, such as a is less than b and b is less than c.")
        return self.comparison_choices(result) if self.choice_depth == self.group_depth else result

    def choice_error(self, token=None, *, incomplete=False):
        self.error('This choice list needs one value after each comma or shorthand or, following an equality comparison.',
                   'Use answer is "yes", "y" or answer is "yes" or "y". Commas list values for the same comparison. '
                   'For separate conditions or comparisons such as is not, write each complete comparison with and/or.',
                   token, code='DT1010', title='Invalid comparison choice', incomplete=incomplete)

    def choice_anchor(self,node):
        anchor=None
        pending=[(node,1)]
        while pending:
            value,depth=pending.pop()
            if depth>128:
                self.error('This expression is more than 128 levels deep.',
                           'Use intermediate variables to split the expression into smaller parts.',value.token)
            if isinstance(value,n.ChoiceComparison) or isinstance(value,Binary) and value.operator in ('==','!=','<','>','<=','>='):
                if anchor is None:anchor=value
            elif isinstance(value,Binary) and value.operator in ('and','or'):
                pending.extend(((value.left,depth+1),(value.right,depth+1)))
            elif isinstance(value,Unary) and value.operator=='not':pending.append((value.operand,depth+1))
        return anchor

    @staticmethod
    def replace_choice_anchor(node,anchor,replacement):
        if node is anchor:return replacement
        if isinstance(node,Binary) and node.operator in ('and','or'):
            return replace(node,left=Parser.replace_choice_anchor(node.left,anchor,replacement),
                           right=Parser.replace_choice_anchor(node.right,anchor,replacement))
        if isinstance(node,Unary) and node.operator=='not':
            return replace(node,operand=Parser.replace_choice_anchor(node.operand,anchor,replacement))
        return node

    def comparison_choices(self, result):
        choices=[result.right]
        while self.current.kind=='COMMA':
            separator=self.current
            # CHECK owns its destination separator; calls/lists own commas at
            # their own depth. OR is handled at its original Boolean precedence.
            if self.tokens[self.position+1].word=='store':break
            self.advance()
            if self.current.kind in ('EOF','DOT','COMMA','RPAREN') or self.current.word in ('then','and','or','end','else'):
                self.choice_error(incomplete=self.current.kind=='EOF')
            value=self.additive()
            full_comparison=(self.current.kind in ('EQ','NE','ASSIGN','LT','GT','LE','GE') or self.current.word in ('is','equals','was'))
            if result.operator!='==' or full_comparison:self.choice_error(separator)
            choices.append(value)
            if len(choices)>256:
                self.error('A comparison has more than 256 choices.',
                           'Split the choices into smaller conditions.',separator,code='DT4001',title='Comparison choice limit')
        return n.ChoiceComparison(result.token,result.left,choices) if len(choices)>1 else result

    def comparison_error(self, beginning, choices, *, ambiguous):
        offender = self.current
        while (self.current.kind in ('ASSIGN','EQ','NE','LT','GT','LE','GE') or
               self.current.word in ('is','not','equals','equal','to','less','greater','than','or')):
            self.advance()
        end_token = self.tokens[max(beginning, self.position - 1)]
        self.error('Invalid comparison operator: you combined comparison spellings that do not form one DeltaText operator.',
                   'Choose one comparison: ' + ' or '.join(value for value, _ in choices) + '.', offender,
                   code='DT1008', title='Invalid comparison operator',
                   details={'operator_start':self.source_offset(self.tokens[beginning]),
                            'operator_end':self.token_end(end_token),
                            'options':choices, 'unambiguous':not ambiguous})

    def additive(self):
        left = self.multiplicative()
        while self.current.word in ("plus", "minus") or self.current.kind in ('PLUS','MINUS'):
            token = self.advance()
            left = Binary(token, token.word or token.kind.lower(), left, self.multiplicative())
        return left

    def multiplicative(self):
        left = self.unary()
        while self.current.word in ("multiply", "divide", 'modulo') or self.current.kind in ('MULTIPLY','DIVIDE','MODULO'):
            token = self.advance()
            left = Binary(token, token.word or token.kind.lower(), left, self.unary())
        return left

    def unary(self):
        operators = []
        while self.current.word in ("plus", "minus") or self.current.kind in ('PLUS','MINUS'):
            operators.append(self.advance())
        result = self.power_expression()
        for token in reversed(operators):
            result = Unary(token, token.word or token.kind.lower(), result)
        return result

    def atom(self):
        token = self.current
        if token.kind == 'LBRACKET':
            self.advance(); self.group_depth += 1
            if self.group_depth > 64: self.error('Lists are nested more than 64 levels deep.', 'Split the expression.', token)
            elements=[]
            if self.current.kind != 'RBRACKET':
                elements.append(self.expression())
                while self.current.kind == 'COMMA': self.advance(); elements.append(self.expression())
            self.expect('RBRACKET'); self.group_depth -= 1
            return n.ListExpression(token,elements)
        if token.kind == "LPAREN":
            self.advance()
            self.group_depth += 1
            if self.group_depth > 64:
                self.error("Parentheses are nested more than 64 levels deep.", "Use intermediate variables.", token)
            saved_choice_depth=self.choice_depth
            if self.condition_context:self.choice_depth=self.group_depth
            try:value = self.expression()
            finally:self.choice_depth=saved_choice_depth
            self.expect("RPAREN", opener=token)
            self.group_depth -= 1
            return value
        if token.kind == "TEXT":
            self.advance()
            return Literal(token, token.value)
        if token.kind == "NUMBER":
            self.advance()
            return Literal(token, Decimal(token.value) if "." in token.value else int(token.value))
        if token.word in ("true", "false", "null"):
            self.advance()
            return Literal(token, {"true": True, "false": False, "null": None}[token.word])
        if token.word=='previous' and self.condition_context and self.tokens[self.position+1].word!='was':
            self.advance()
            return n.Previous(token,token.value if self.condition_context=='ordinary' else None)
        if token.kind == "WORD" and (token.word not in RESERVED or token.word == 'file'):
            self.advance()
            return Variable(token, token.value)
        self.error("Expected a value here. This expression is missing a value or an operand.", "Use a number, text literal, true, false, null, or a variable name. For blank output, use print(\"\").",
                   incomplete=self.current.kind == "EOF")

    def statement(self):
        self.instruction_start = self.position
        token = self.advance()
        scope_mode=None
        if token.word in ('global','local'):
            scope_mode=token.word
            if self.current.word not in ('set','let','pset','plet','make'):
                self.error(f'{scope_mode} needs an assignment keyword before the variable name.',
                           f'Use {scope_mode} let Health = 100 or {scope_mode} set Health = 75. Use plet/pset for a new permanent name.',
                           code='DT2301',title='Missing scoped assignment keyword',incomplete=self.current.kind=='EOF')
            token=self.advance()
        if token.word=='make':return self.make_statement(token,scope_mode)
        extension = self.extension_statement(token)
        if extension is not None: return extension
        if token.kind == 'RPAREN':
            self.error('This closing parenthesis has no matching opening parenthesis.', 'Remove this ) or add a matching opening parenthesis.', token)
        if token.word == "print":
            wrapped = self.current.kind == "LPAREN"
            opener = self.current
            if wrapped:
                self.advance()
            values = [self.expression()]
            while self.current.kind == "COMMA":
                self.unexpected_clause(known_only=True)
                self.advance()
                values.append(self.expression())
            if wrapped:
                self.expect("RPAREN", opener=opener)
            self.expect("DOT")
            return Print(token, values)
        if token.word in ("set", "let", "pset", "plet"):
            name_token = self.current
            name = self.name()
            target = self.postfix(Variable(name_token,name))
            if not isinstance(target,(Variable,n.Access)):
                self.error('An assignment needs a variable, list item, or table property.', 'Choose a writable destination.', name_token, code='DT2006')
            if isinstance(target,n.Access) and token.word in ('pset','plet'):
                self.error('Permanent declarations need a new variable name.', 'Declare a permanent whole list or table instead.', token, code='DT2002')
            if self.current.kind == "ASSIGN":
                self.advance()
            else:
                if not self.word('to'):
                    at = self.source_offset(self.current)
                    self.error('Expected to here. An assignment needs to or = between its name and value; == compares values.',
                               'Use let health = 100. or let health to 100.', code='DT1012', title='Invalid assignment separator',
                               incomplete=self.current.kind == 'EOF',
                               details={'repair':{'start':at,'end':self.token_end(self.current) if self.current.kind == 'EQ' else at,
                                                  'replacement':'= '}})
            value = self.expression()
            self.expect("DOT")
            if isinstance(target,n.Access): return n.SetItem(token,target,value,scope_mode)
            return Assign(token, name, value, token.word in ("pset", "plet"),scope_mode)
        if token.word == "ask":
            prompt = self.expression()
            self.expect("COMMA")
            self.expect_word("store")
            self.expect_word("in")
            name = self.name()
            self.expect("DOT")
            return Ask(token, prompt, name)
        if token.word in ("if","when"):
            return self.if_statement(token)
        if token.word in ("repeat", "while"):
            value = self.conditional_expression() if token.word=='while' else self.expression()
            if token.word == "repeat":
                self.expect_word("times")
            self.expect("DOT")
            self.loop_depth += 1
            try: body = self.block()
            finally: self.loop_depth -= 1
            self.end_block(token.word, token)
            return Repeat(token, value, body) if token.word == "repeat" else While(token, value, body)
        if token.word in ("create", "write", "append", "read", "open"):
            if token.word == 'create' and self.word('table'):
                self.expect_word('named'); name=self.name(); self.expect('DOT')
                return Assign(token,name,n.Call(token,Variable(token,'table'),[]),False)
            return self.file_statement(token)
        if token.word in ("else", "end"):
            if token.word=='end' and self.current.word=='check':
                ending=self.tokens[self.position+1] if self.tokens[self.position+1].kind=='DOT' else self.current
                self.error('CHECK is a single instruction, so it has no end check closing instruction.',
                    'Remove end check. Use check if condition, store in result.',token,code='DT2406',title='Unnecessary end check',
                    details={'repair_title':'Remove the unnecessary end check','repair':{
                        'start':self.source_offset(token),'end':self.token_end(ending),'replacement':''}})
            self.error(f"Unexpected {token.word} instruction.", "Match each block ending and else with an open block.", token)
        closest = get_close_matches(token.word, STATEMENTS, n=1, cutoff=0.6)
        self.error(f"Unknown instruction {token.value!r}.",
                   f"Did you mean {closest[0]}?" if closest else "Begin an instruction with a supported keyword.", token)

    def block(self, stops=('else','end','catch')):
        self.block_depth += 1
        if self.block_depth > 64:
            self.error("Blocks are nested more than 64 levels deep.", "Split this program into simpler blocks.")
        statements = []
        while self.current.kind != "EOF" and self.current.word not in stops:
            statements.append(self.statement())
        self.block_depth -= 1
        return statements

    def end_block(self, kind, opener):
        if self.current.kind == "EOF":
            if kind=='if' and opener.line in self.split_else_lines:
                self.error('This if block is still open after an else followed by another if on a new line.',
                           'Use else if on one line for another branch, or close both nested if blocks with end if.',
                           opener,code='DT1003',incomplete=True,details={'ambiguous_layout':True})
            self.error(f"Your {kind} statement is missing an end {kind} instruction.",
                       f"Add end {kind}. after the instructions belonging to this block.", opener, incomplete=True, code='DT1003',
                       details={'expected_ending':'end when'} if kind=='when' else {})
        if self.current.word == "end" and self.tokens[self.position + 1].kind == "EOF":
            self.error(f"This {kind} block needs end {kind} here.",
                       f"Complete the ending with end {kind}.", incomplete=True, code='DT1003')
        if self.current.word != "end" or self.tokens[self.position + 1].word != kind:
            details = {}
            if self.current.word == 'end':
                details = {'repair':{'start':self.source_offset(self.current),
                                     'end':self.token_end(self.tokens[self.position+1]),
                                     'replacement':'end '+kind}}
            self.error(f"This {kind} block needs end {kind} here. The innermost {kind} block opened on line {opener.line}.",
                       f"Close the innermost {kind} block with end {kind}. Blocks must close from the inside out.",
                       self.tokens[self.position+1] if self.current.word == 'end' else self.current,
                       details=details, code='DT1003')
        self.instruction_start = self.position
        self.advance()
        self.advance()
        self.expect("DOT")

    def if_statement(self, token):
        branches = []
        condition = self.conditional_expression()
        self.expect("DOT")
        branches.append((condition, self.block()))
        otherwise = []
        while self.word("else"):
            self.instruction_start = self.position-1
            same_line = self.current.line == self.tokens[self.position-1].line
            if (not self.optional_terminators or same_line) and self.current.word in ('if','when'):
                self.advance()
                self.instruction_start = self.position-1
                condition = self.conditional_expression()
                self.expect("DOT")
                branches.append((condition, self.block()))
            else:
                if self.optional_terminators and not same_line and self.current.word in ('if','when'):
                    self.split_else_lines.add(token.line)
                self.expect("DOT")
                otherwise = self.block()
                break
        self.end_block(token.word, token)
        return If(token, branches, otherwise)

    def conditional_expression(self,*,continuation=False):
        saved=self.condition_context,self.choice_depth
        self.condition_context='continuation' if continuation else 'ordinary'
        self.choice_depth=self.group_depth
        try:
            value=self.expression()
            if self.current.kind=='COMMA' and self.tokens[self.position+1].word!='store':self.choice_error()
        finally:self.condition_context,self.choice_depth=saved
        # A following THEN IF/DO starts a new instruction, rather than being
        # swallowed as a trailing THEN across an implicit newline boundary.
        if self.current.word=='then' and self.tokens[self.position+1].word not in ('if','do'):self.advance()
        return value

    def end_continuation(self,kind,opener):
        expected=('end','then',kind);ending=' '.join(expected)
        if self.current.kind=='EOF':
            self.error(f'Your then {kind} block is missing an {ending} instruction.',
                       f'Add {ending}. after this block.',opener,code='DT1003',incomplete=True,
                       details={'expected_ending':ending})
        present=self.tokens[self.position:self.position+3]
        if tuple(token.word for token in present)!=expected:
            details={}
            if self.current.word=='end':
                words=[]
                for item in present:
                    if item.kind!='WORD':break
                    words.append(item)
                details={'repair':{'start':self.source_offset(self.current),'end':self.token_end(words[-1]),'replacement':ending}}
            self.error(f'This then {kind} block needs {ending}.',
                       f'Use {ending} to close it. For else branches, put an ordinary if inside the THEN block.',
                       code='DT1003',incomplete=any(item.kind=='EOF' for item in present),details=details)
        self.instruction_start=self.position
        for _ in expected:self.advance()
        self.expect('DOT')

    def file_statement(self, token):
        value = None
        name = None
        line = bool(token.word == 'read' and self.word('line'))
        if token.word == 'read' and (self.current.word == 'from' or line):
            self.expect_word('from')
            handle=self.expression(); self.expect('COMMA'); self.expect_word('store'); self.expect_word('in'); name=self.name(); self.expect('DOT')
            return n.HandleOperation(token,'line' if line else 'read',handle,name=name)
        if token.word in ("write", "append"):
            value = self.expression()
            self.expect_word("to")
            following = self.tokens[min(self.position+1,len(self.tokens)-1)]
            handle_end = (following.kind in ('DOT','EOF') or following.line>self.current.line and
                          following.word in set(STATEMENTS) | {'global','local','then','check','end','else','catch','function','return','call','for','break','continue','try','with','import'})
            if self.current.word != 'file' or self.optional_terminators and handle_end or following.kind == 'DOT':
                handle=self.expression(); self.expect('DOT')
                return n.HandleOperation(token,token.word,handle,value)
        self.expect_word("file")
        path = self.expression()
        if token.word == "read":
            self.expect("COMMA")
            self.expect_word("store")
            self.expect_word("in")
            name = self.name()
        self.expect("DOT")
        return FileOperation(token, token.word, path, value, name)

    def parse(self):
        statements = []
        while self.current.kind != "EOF":
            statements.append(self.statement())
        return statements
