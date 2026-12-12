"""Stable, source-aware diagnostics and conservative, explicit repair proposals."""

import re
from dataclasses import asdict, dataclass

from .compiler import compile_source
from .errors import DeltaTextError
from .lexer import Lexer, _TEXT_END, quoted_end
from .nodes import Assign, Ask, Binary, FileOperation, If, Literal, Print, Repeat, Unary, Variable, While
from .nodes import Call, Access, ListExpression, SetItem, Function, Flow, ForEach, Try, Import, With, HandleOperation, CallStatement
from .nodes import Historical,Previous,Continuation,Check
from .nodes import Make,ChoiceComparison,ChoiceGroup,ChoiceSubject
from .stdlib.libraries import BUILTIN_DOCS


RULES = (
    ('DT1001', 'Unknown instruction', ('Unknown instruction',)),
    ('DT1002', 'Missing period', ('needs a period',)),
    ('DT1003', 'Block ending', ('end if', 'end while', 'end repeat', 'Unexpected end', 'Unexpected else')),
    ('DT1004', 'Parenthesis mismatch', ('closing parenthesis',)),
    ('DT1005', 'Unclosed quotation mark', ('closing quotation mark',)),
    ('DT1006', 'Unclosed text literal', ('missing end text',)),
    ('DT1008', 'Invalid comparison', ('Comparisons cannot',)),
    ('DT1010', 'Missing expression value', ('Expected a value',)),
    ('DT1011', 'Invalid variable name', ('Expected a variable name',)),
    ('DT2001', 'Undefined variable', ('has not been created',)),
    ('DT2002', 'Permanent variable', ('permanent',)),
    ('DT2003', 'Division by zero', ('divided by zero',)),
    ('DT2004', 'Incompatible value', ('needs numbers', 'needs true or false', 'must be text', 'nonnegative integer')),
    ('DT3001', 'File operation failed', ('file', 'path', 'Permission', 'UTF-8')),
    ('DT4001', 'Execution or numeric limit', ('step limit', 'too large', 'too small', 'levels deep', 'too deeply', 'decimal operation could not')),
    ('DT1007', 'Invalid character or escape', ('character', 'escape sequence')),
    ('DT2005', 'Input unavailable', ('No input was available',)),
)

TITLES={'DT1016':'Unexpected extra clause','DT2006':'Invalid index or property','DT2010':'Invalid type conversion',
        'DT2101':'Invalid function definition','DT2102':'Incorrect function call','DT2103':'Invalid control flow',
        'DT2201':'Module not found','DT2202':'Module conflict or export','DT2203':'Circular import',
        'DT3002':'File handle or mode','DT5001':'Game error',
        'DT2301':'Missing scoped assignment keyword','DT2302':'Unknown scoped variable',
        'DT2303':'Local variable is out of scope','DT2304':'Local variable shadows another value'}


def identity(message):
    return next(((code, title) for code, title, fragments in RULES if any(fragment in message for fragment in fragments)),
                ('DT1099', 'Invalid instruction or value'))


def offset(source, line, column):
    # Match the lexer's LF-based locations. Other Unicode separators can be
    # literal data and must not shift a subsequent token's source offset.
    lines = source.split('\n')
    return min(len(source), sum(len(part) + 1 for part in lines[:max(0, line - 1)]) + max(0, column - 1))


def token_end(source, token):
    start = offset(source, token.line, token.column)
    if token.kind != 'TEXT':
        return start + len(token.value)
    if source[start:start + 1] == '"':
        return quoted_end(source, start)[0]
    position = start + 4
    while match := _TEXT_END.search(source, position):
        position = match.end()
        if match.group().split()[1].lower() == 'text':
            return position
    return len(source)


@dataclass
class Fix:
    title: str
    start: int
    end: int
    replacement: str


@dataclass
class Diagnostic:
    code: str
    title: str
    severity: str
    filename: str
    line: int
    column: int
    excerpt: str
    explanation: str
    suggestion: str
    example: str = ''
    fixes: list = None
    examples: list = None
    end_line: int | None = None
    end_column: int | None = None

    def to_dict(self):
        return asdict(self)


def apply_fix(source, fix):
    if isinstance(fix, dict):
        fix = Fix(**fix)
    if not 0 <= fix.start <= fix.end <= len(source):
        raise ValueError('This repair no longer matches the editor. Check the code again.')
    return source[:fix.start] + fix.replacement + source[fix.end:]


def from_error(error, source, *, live=False):
    code, title = error.code, error.title
    lines = source.split('\n')
    excerpt = lines[error.line - 1].rstrip('\r')[:240] if 0 < error.line <= len(lines) else ''
    diagnostic = Diagnostic(code, title, 'warning' if live and error.incomplete else 'error',
                            error.filename, error.line, error.column, excerpt, error.message,
                            error.suggestion, fixes=[], examples=[])
    start = offset(source, error.line, error.column)
    proposal = None
    details = error.details
    if 'highlight_end' in details:
        preceding = source[:details['highlight_end']]
        diagnostic.end_line = preceding.count('\n')+1
        diagnostic.end_column = len(preceding.rsplit('\n',1)[-1])+1
    if code in ('DT3001','DT3002'):
        kind = details.get('file_kind')
        if kind == 'missing' or kind is None and error.message.startswith('Could not find'):
            diagnostic.title = 'File or parent folder not found'
            diagnostic.suggestion = 'Check the filename and base folder. Reading needs an existing file; writing needs an existing parent folder.'
        elif kind == 'exists' or kind is None and 'already exists' in error.message:
            diagnostic.title = 'File already exists'
            diagnostic.suggestion = 'Choose a new filename. Use write only if you intend to replace the existing file contents.'
        elif kind == 'permission' or kind is None and error.message.startswith('Permission'):
            diagnostic.title = 'File access denied'
            diagnostic.suggestion = 'Choose a folder you can access and check whether another application has locked the file.'
        elif kind == 'encoding' or kind is None and 'UTF-8' in error.message:
            diagnostic.title = 'Invalid UTF-8 file content'
            diagnostic.suggestion = 'Use a UTF-8 text file. Save a copy with that encoding before trying again.'
        elif kind == 'path' or kind is None and ('empty' in error.message or 'null character' in error.message):
            diagnostic.title = 'Invalid file path'
            diagnostic.suggestion = 'Provide a nonempty filename without null characters. In quoted Windows paths, double each backslash.'
        elif kind == 'directory':
            diagnostic.title = 'Expected a file, found a folder'
            diagnostic.suggestion = 'Choose a filename inside the folder instead of the folder itself.'
        elif kind == 'mode':
            diagnostic.title = 'Incorrect file mode'
            diagnostic.suggestion = 'Use reading (r) for reads; writing (w), appending (a), or creating (x) for writes. Writing replaces old contents.'
        elif kind == 'closed':
            diagnostic.title = 'File is already closed'
            diagnostic.suggestion = 'Move this operation inside its with block, or open the file in a new with block.'
    if details.get('options'):
        a, b = details['operator_start'], details['operator_end']
        example_row = source[:a].count('\n')
        for replacement, explanation in details['options']:
            candidate = source[:a] + replacement + source[b:]
            diagnostic.examples.append({'title':replacement, 'code':candidate.split('\n')[example_row][:1000],
                                        'explanation':explanation})
        if details.get('unambiguous'):
            replacement = details['options'][0][0]
            proposal = Fix('Use ' + replacement, a, b, replacement)
    elif details.get('repair'):
        repair = details['repair']
        proposal = Fix(details.get('repair_title', 'Use the recommended syntax'), **repair)
    if code == 'DT1001':
        correction = re.search(r'Did you mean ([A-Za-z_]+)', error.suggestion)
        word = re.match(r'[A-Za-z_][A-Za-z0-9_]*', source[start:])
        if correction and word:
            proposal = Fix('Replace with ' + correction[1], start, start + len(word[0]), correction[1])
    elif code == 'DT1002':
        try:
            tokens = Lexer(source[:start], error.filename).tokenize()[:-1]
            if tokens:
                end = token_end(source, tokens[-1])
                preceding = source[:end]
                diagnostic.line = preceding.count('\n') + 1
                diagnostic.column = len(preceding.rsplit('\n', 1)[-1]) + 1
                diagnostic.excerpt = lines[diagnostic.line - 1].rstrip('\r')[:240]
                if not details.get('separator'):
                    diagnostic.explanation = 'The instruction ending here is missing its final period.'
                    diagnostic.suggestion = 'Add a period at the end of this instruction, before any comment or following instruction.'
                proposal = Fix('Add the instruction period', end, end, '.')
        except DeltaTextError:
            pass
    elif code == 'DT1003':
        kind = re.search(r'missing an end (if|while|repeat|function|for|with|try)', error.message)
        if details.get('expected_ending'):
            ending=details['expected_ending']
            proposal=Fix('Add '+ending+'.',len(source),len(source),'\n'+ending+'.\n')
        elif kind and not details.get('ambiguous_layout'):
            proposal = Fix('Add end ' + kind[1] + '.', len(source), len(source), '\nend ' + kind[1] + '.\n')
    elif code == 'DT1004':
        at = details.get('insertion_offset', start)
        if 'no matching opening' not in error.message:
            proposal = Fix('Close the parenthesis', at, at, ')' + ('.' if at == len(source) else ''))
    elif code == 'DT1005':
        ending = re.search(r'\)\.\s*$', source)
        if ending and '\n' not in source[start:]:
            proposal = Fix('Insert a closing quote before ) — review the text boundary', ending.start(), ending.start(), '"')
    elif code == 'DT1006':
        proposal = Fix('Close the English text literal', len(source), len(source), ' end text.')
    if proposal:
        candidate = apply_fix(source, proposal)
        try:
            compile_source(candidate, error.filename)
        except DeltaTextError as remaining:
            # A clear extra clause can be removed from a header still being
            # written. Do not invent its body/ending or repair unrelated errors.
            if (code == 'DT1016' and details.get('allow_open_block')
                    and remaining.code == 'DT1003' and remaining.incomplete):
                diagnostic.fixes = [asdict(proposal)]
                diagnostic.example = candidate.split('\n')[diagnostic.line-1][:240]
                diagnostic.examples = [{'title':proposal.title, 'code':diagnostic.example,
                    'explanation':'The extra clause is removed. This block still needs its matching end instruction.'}]
        else:
            diagnostic.fixes = [asdict(proposal)]
            diagnostic.example = candidate.split('\n')[diagnostic.line - 1][:240] if diagnostic.line <= len(candidate.split('\n')) else proposal.replacement.strip()
            if not diagnostic.examples:
                diagnostic.examples = [{'title':proposal.title, 'code':diagnostic.example,
                                        'explanation':'Review this correction before applying it. Runtime checks still apply.'}]
    return diagnostic


def analyze(source, filename='<source>', *, live=True):
    """Parse without execution, then report conservative path-dependent warnings."""
    try:
        program = compile_source(source, filename)
    except DeltaTextError as error:
        return [from_error(error, source, live=live).to_dict()]
    diagnostics, seen = [], set()
    expired = set()
    budget = [20_000]
    lines = source.split('\n')

    def warn(node, code, title, explanation, suggestion):
        token = node.token
        key = (code, token.line, token.column)
        if key not in seen and len(diagnostics) < 100:
            seen.add(key)
            diagnostics.append(Diagnostic(code, title, 'warning', filename, token.line, token.column,
                                          lines[token.line - 1].rstrip('\r')[:240] if token.line <= len(lines) else '',
                                          explanation, suggestion, fixes=[]).to_dict())

    def expression(node, names):
        budget[0] -= 1
        if budget[0] < 0:
            return
        if isinstance(node, Variable) and node.name not in names and node.name not in BUILTIN_DOCS:
            if node.name in expired:
                warn(node,'DT2303','Local variable is out of scope',
                     f'{node.name} was declared in a local block and is not visible here.',
                     'Declare it in an enclosing scope if you need it after that block.')
            else:
                warn(node, 'DT2001', 'Possibly undefined variable', f'{node.name} may not have a value on this path.',
                     'Create it before use. Conditional and loop assignments may not run.')
        elif isinstance(node, Unary):
            expression(node.operand, names)
        elif isinstance(node, Binary):
            expression(node.left, names)
            expression(node.right, names)
            if (node.operator in ('divide', 'modulo') and isinstance(node.right, Literal)
                    and type(node.right.value) is not bool and node.right.value == 0):
                warn(node, 'DT2003', 'Possible division by zero', 'This divisor is zero if this expression executes.', 'Choose a nonzero divisor.')
        elif isinstance(node, Call):
            expression(node.callee, names)
            for argument in node.arguments: expression(argument, names)
        elif isinstance(node, Access):
            expression(node.base, names); expression(node.key, names)
        elif isinstance(node, ListExpression):
            for element in node.elements: expression(element, names)
        elif isinstance(node,(ChoiceGroup,ChoiceSubject)):
            expression(node.value,names)
        elif isinstance(node,ChoiceComparison):
            expression(node.subject,names)
            for choice in node.choices:expression(choice,names)
        elif isinstance(node,Historical):
            # Creation is expressly allowed to check a valid, absent name.
            if node.action!='created':expression(node.subject,names)

    def block(body, names, *, scoped=False, root_names=None, inherited_locals=frozenset(),known_locals=(),function_scope=False):
        parent_names=dict(names)
        names = dict(names)
        local_names=set(known_locals)
        for statement in body:
            if isinstance(statement,Make):
                statement=(Assign(statement.token,statement.name,statement.constructor,False,statement.scope_mode)
                           if statement.name else CallStatement(statement.token,statement.constructor))
            before_names=set(names)
            budget[0] -= 1
            if budget[0] < 0:
                break
            if isinstance(statement, Assign):
                expression(statement.value, names)
                target_names=(root_names if root_names is not None else names) if statement.scope_mode=='global' else names
                new_local=statement.scope_mode=='local' and scoped and statement.name not in local_names
                if new_local and statement.name in names:
                    warn(statement,'DT2304','Local variable temporarily hides another value',
                         f'This local {statement.name} temporarily hides the outer {statement.name}. The outer value is kept and becomes visible again after this scope ends.',
                         'This is allowed. Choose a different name if you want to see both values in this block.')
                if not new_local and target_names.get(statement.name):
                    warn(statement, 'DT2002', 'Possible permanent-variable update', f'{statement.name} was declared permanent on this path.', 'Use another name or update a mutable variable.')
                elif not new_local and statement.permanent and statement.name in target_names:
                    warn(statement,'DT2002','Permanent declaration needs a new name',
                         f'{statement.name} already exists. plet and pset cannot turn an existing mutable binding into a permanent one.',
                         'Choose a new name, or use let/set to update the existing mutable value.')
                if statement.scope_mode=='local' and scoped:local_names.add(statement.name)
                if statement.scope_mode!='global' or statement.name not in local_names|inherited_locals:
                    names[statement.name] = statement.permanent
            elif isinstance(statement, Print):
                for value in statement.values:
                    expression(value, names)
            elif isinstance(statement, Ask):
                expression(statement.prompt, names)
                if names.get(statement.name):
                    warn(statement, 'DT2002', 'Permanent input destination', 'An answer cannot replace a permanent variable.', 'Store the answer in a mutable variable.')
                else:
                    names[statement.name] = False
            elif isinstance(statement, If):
                branches = []
                for condition, branch_body in statement.branches:
                    expression(condition, names)
                    branches.append(block(branch_body, names,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names))
                branches.append(block(statement.otherwise, names,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names))
                common = set.intersection(*(set(branch) for branch in branches))
                names = {key: all(branch[key] for branch in branches) for key in common}
            elif isinstance(statement,Continuation):
                expression(statement.condition,names)
                block(statement.body,names,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
            elif isinstance(statement,Check):
                expression(statement.condition,names)
                if names.get(statement.name):
                    warn(statement,'DT2002','Permanent CHECK destination','CHECK cannot replace a permanent variable.',
                         'Store the Boolean result in a new or mutable variable.')
                else:names[statement.name]=False
            elif isinstance(statement, (Repeat, While)):
                expression(statement.count if isinstance(statement, Repeat) else statement.condition, names)
                block(statement.body, names,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
            elif isinstance(statement, FileOperation):
                expression(statement.path, names)
                if statement.value is not None:
                    expression(statement.value, names)
                if statement.name:
                    if names.get(statement.name):
                        warn(statement, 'DT2002', 'Permanent read destination', 'A file read cannot replace a permanent variable.', 'Choose a mutable destination.')
                    else:
                        names[statement.name] = False
            elif isinstance(statement, Function):
                names[statement.name] = True
                # Closures may reference names declared before the call rather
                # than before the definition. Inspect local syntax/expressions
                # with the enclosing declarations without claiming execution.
                enclosing = dict(names)
                for sibling in body:
                    if isinstance(sibling,Make) and sibling.name:
                        enclosing[sibling.name]=False
                    if isinstance(sibling, (Assign, Function, Import)):
                        name = getattr(sibling, 'name', None) or sibling.alias or (sibling.module.rsplit('/',1)[-1].removesuffix('.dt'))
                        enclosing[name] = False
                enclosing.update({name: False for name in statement.parameters})
                block(statement.body, enclosing,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names,known_locals=statement.parameters,function_scope=True)
            elif isinstance(statement, SetItem):
                expression(statement.target.base, names); expression(statement.target.key, names); expression(statement.value, names)
            elif isinstance(statement, Flow):
                if statement.value is not None: expression(statement.value, names)
            elif isinstance(statement, CallStatement):
                expression(statement.expression, names)
            elif isinstance(statement, ForEach):
                expression(statement.iterable, names)
                block(statement.body, {**names, statement.name:False},scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
            elif isinstance(statement, With):
                expression(statement.path, names)
                # Managed aliases remain visible, but closed, after the block.
                names = block(statement.body, {**names, statement.name:False},scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
            elif isinstance(statement, Try):
                success = block(statement.body, names,scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
                caught = block(statement.handler, {**names, statement.name:True},scoped=True,root_names=root_names if root_names is not None else names,inherited_locals=inherited_locals|local_names)
                names = {key:success[key] and caught[key] for key in success.keys() & caught.keys()}
            elif isinstance(statement, Import):
                from pathlib import Path
                names[statement.alias or (Path(statement.module).stem if statement.user_file else statement.module)] = True
            elif isinstance(statement, HandleOperation):
                expression(statement.handle, names)
                if statement.value is not None: expression(statement.value, names)
                if statement.name: names[statement.name] = False
            if function_scope and not (isinstance(statement,Assign) and statement.scope_mode=='global'):
                local_names.update(names.keys()-before_names)
        if scoped:
            expired.update(local_names-parent_names.keys())
            for name in local_names:
                if name in parent_names:names[name]=parent_names[name]
                else:names.pop(name,None)
        return names

    block(program, {})
    return diagnostics
