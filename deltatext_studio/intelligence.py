"""Context and completion data for the language that is actually implemented."""

import re
from dataclasses import dataclass

from deltatext.parser import RESERVED, STATEMENTS
from .syntax import spans
from deltatext.grammar_extension import NEW_WORDS
from deltatext.catalog import BUILTIN_DOCS, LIBRARY_DOCS, DOCS, PHRASES, SNIPPETS, MODULE_DOCS, resolve_libraries
from deltatext.catalog import syntax_style
from pathlib import Path
from deltatext.layout import statement_parts


@dataclass(frozen=True)
class Completion:
    label: str
    insertion: str
    description: str
    category: str = "command"
    mutable: bool = True


def masked_code(source):
    characters = list(source)
    for start, end, category in spans(source):
        if category in ("comment", "literal", "ending", "punctuation"):
            # Preserve actual block endings and grouping punctuation; mask text
            # delimiters too so their keywords cannot become declarations.
            text = source[start:end]
            if category == "ending" and text.lower().strip() in ("end", "if", "when", "repeat", "while", "function", "for", "with", "try", "then", "do", "."):
                continue
            if category == "punctuation" and text in ("(", ")", "[", "]", ","):
                continue
            for index in range(start, end):
                if characters[index] != "\n":
                    characters[index] = " "
    return "".join(characters)


def in_literal_or_comment(source, position):
    tokens = spans(source)
    quotes = [start for start, end, category in tokens if category == 'punctuation' and source[start:end] == '"']
    for index in range(0, len(quotes), 2):
        end = quotes[index + 1] if index + 1 < len(quotes) else len(source)
        if quotes[index] < position <= end:
            return True
    for index, (start, end, category) in enumerate(tokens):
        if category == 'ending' and source[start:end].lower() == 'text':
            closer = next((a for a, b, kind in tokens[index + 1:] if kind == 'ending' and re.fullmatch(r'end\s+text', source[a:b], re.I)), len(source))
            if end <= position <= closer:
                return True
    # Look at the whole source so a completed closing delimiter is understood.
    for start, end, category in tokens:
        if start < position < end and category in ("literal", "comment"):
            return True
        if position == end and category in ("literal", "comment"):
            # A literal's content span ends before its closer. EOF content has
            # no closer yet and must still suppress code suggestions.
            return position == len(source) or category == "comment" and source[position:position+1] != "\n"
    return False


def symbols_before(source, position, scope_mode=None):
    scopes = [('global',{})]
    def put(name,item,mode=None):
        if mode=='global':target=scopes[0][1]
        elif mode=='local':target=scopes[-1][1]
        else:
            target=next((values for kind,values in reversed(scopes) if name in values),None)
            if target is None:target=next(values for kind,values in reversed(scopes) if kind in ('global','function'))
        if name not in target or target[name].mutable:target[name]=item
    for part in statements(source[:position]):
        statement=masked_code(part).strip()
        words=statement.lower().split()
        if not words:continue
        if words[0]=='end':
            kind=' '.join(words[1:3]) if len(words)>2 and words[1]=='then' else words[1] if len(words)>1 else ''
            if len(scopes)>1 and scopes[-1][0]==kind:scopes.pop()
            continue
        branch_kind=scopes[-1][0]
        if words[0] in ('else','catch'):
            if len(scopes)>1 and scopes[-1][0] in ('if','when','try'):scopes.pop()
        function = re.match(r'function\s+(\w+)\s*\(([^)]*)\)', statement, re.I)
        if function:
            name, parameters = function.groups()
            put(name,Completion(name,name,f'Function {name}({parameters.strip()}).','command',False))
            scopes.append(('function',{name: Completion(name, name, 'Function parameter in the current scope.', 'variable')
                           for name in re.findall(r'[A-Za-z_]\w*', parameters)}))
            continue
        for match in re.finditer(r'\b(?:(global|local)\s+)?(set|let|pset|plet)\s+([A-Za-z_]\w*)\s*(?:to\b|=(?!=))', statement, re.I):
            mode,alias,name=match.groups()
            if name.lower() not in RESERVED:
                permanent=alias.lower().startswith('p')
                put(name,Completion(name,name,('Permanent' if permanent else 'Mutable')+' '+(mode.lower()+' ' if mode else '')+'variable declared before the cursor.',
                                    'permanent' if permanent else 'variable',not permanent),mode.lower() if mode else None)
        for pattern in (r'\bstore\s+in\s+(\w+)', r'^for\s+each\s+(\w+)\s+in\b',
                        r'^catch\s+(\w+)', r'\bas\s+(\w+)', r'^create\s+table\s+named\s+(\w+)'):
            for match in re.finditer(pattern, statement, re.I):
                name = match[1]
                put(name,Completion(name,name,'Named value declared before the cursor.','variable'))
        made=re.match(r'(?:(global|local)\s+)?make\s+(?!file\b)\w+\s+named\s+(\w+)',statement,re.I)
        if made:put(made[2],Completion(made[2],made[2],'Mutable value created with MAKE.','variable'),made[1].lower() if made[1] else None)
        match = re.match(r'import\s+(\w+)\s*$', statement, re.I)
        if match:
            put(match[1],Completion(match[1],match[1],'Imported library.','command',False))
        if words[0] in ('if','when','else','while','repeat','for','with','try','catch'):
            kind=branch_kind if words[0]=='else' else 'try' if words[0]=='catch' else words[0]
            scopes.append((kind,{}))
        elif words[0]=='then' and len(words)>1 and words[1] in ('if','do'):
            scopes.append(('then '+words[1],{}))
    result = {}
    if scope_mode=='global':return dict(scopes[0][1])
    if scope_mode=='local':return dict(scopes[-1][1])
    for kind,scope in scopes: result.update(scope)
    return result


def statements(code):
    return statement_parts(code)


def module_members(source, directory=None):
    """Read declarations only. Editor assistance never executes imported code."""
    result = {}
    from deltatext.lexer import Lexer
    from deltatext.errors import DeltaTextError
    for part in statements(source):
        try: tokens=Lexer(part).tokenize()[:-1]
        except DeltaTextError: continue
        if len(tokens) not in (2,4) or tokens[0].word!='import':continue
        if len(tokens)==4 and tokens[2].word!='as':continue
        target,alias=tokens[1].value,tokens[3].value if len(tokens)==4 else None
        if tokens[1].kind=='TEXT':
            try:
                path = Path(directory or '.') / target
                if path.suffix.lower() != '.dt' or path.stat().st_size > 250_000: continue
                code = path.read_text(encoding='utf-8-sig')
                from deltatext.compiler import compile_source
                from deltatext.nodes import Function, Assign
                members = {}
                for node in compile_source(code, str(path)):
                    if isinstance(node, Function): members[node.name] = f'Function {node.name}({", ".join(node.parameters)}).'
                    elif isinstance(node, Assign): members[node.name] = 'Exported module value.'
                result[alias or path.stem] = members
            except (OSError, UnicodeError, DeltaTextError): continue
        elif target in MODULE_DOCS:
            result[alias or target] = MODULE_DOCS[target]
    return result


def member_context(source, position, directory=None):
    match = re.search(r'([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\.([A-Za-z_]\w*|)$', source[:position])
    if not match: return None
    base, prefix = match.groups()
    members = module_members(source[:position], directory).get(base, {})
    members = dict(members)
    for item in re.finditer(r'\bset\s+' + re.escape(base) + r'\.([A-Za-z_]\w*)\s*=', masked_code(source[:position]), re.I):
        members.setdefault(item[1], 'Known table property.')
    return members, prefix, position-len(prefix)


def signature_hint(source, position, directory=None):
    code = masked_code(source[:position])
    stack = []
    for index, char in enumerate(code):
        if char == '(': stack.append(index)
        elif char == ')' and stack: stack.pop()
    if not stack: return ''
    start = stack[-1]
    name = re.search(r'([A-Za-z_]\w*(?:\.\w+)*)\s*$', code[:start])
    if not name or re.search(r'\bfunction\s+$', code[:name.start()], re.I): return ''
    name = name[1]
    for part in statements(source[:position]):
        statement=masked_code(part).strip()
        match = re.match(r'function\s+' + re.escape(name) + r'\s*\(([^)]*)\)', statement, re.I)
        if match: return name+'('+match[1]+') — arguments are separated by commas.'
    if '.' in name:
        module, member = name.rsplit('.', 1)
        return module_members(source[:position], directory).get(module, {}).get(member, '')
    return DOCS.get(name, '')


def open_blocks(source):
    stack = []
    for part in statements(source)[:-1]:
        statement=masked_code(part)
        words = statement.strip().lower().split()
        if not words:
            continue
        if words[0] in ("if", "when", "while", "repeat", "function", "for", "with", "try"):
            stack.append(words[0])
        elif words[0]=='then' and len(words)>1 and words[1] in ('if','do'):
            stack.append('then '+words[1])
        elif len(words)>=3 and words[:2]==['end','then'] and stack and stack[-1]=='then '+words[2]:
            stack.pop()
        elif len(words) >= 2 and words[0] == "end" and stack and words[1] == stack[-1]:
            stack.pop()
    return stack


def completions(source, position, directory=None, enabled_libraries=None):
    if len(source) > 250_000:
        return [], "", position
    if in_literal_or_comment(source, position):
        # Only the closing delimiter is useful inside English literal content.
        match = re.search(r'\bend(?:\s+t(?:e(?:x(?:t)?)?)?)?$', source[:position], re.I)
        tokens = spans(source[:position])
        delimiters = [source[a:b].lower() for a,b,kind in tokens if kind == 'ending'
                      and (source[a:b].lower() == 'text' or re.fullmatch(r'end\s+text', source[a:b], re.I))]
        if match and delimiters and delimiters[-1] == 'text':
            return [Completion('end text', 'end text', DOCS['end text'], 'ending')], match.group(), match.start()
        return [], "", position
    before = source[:position]
    member = member_context(source, position, directory)
    if member:
        members, prefix, start = member
        return [Completion(name, name, description, 'command') for name, description in members.items()], prefix, start
    match = re.search(r"(?:\bend\s+(?:then\s+)?)?[A-Za-z_]*$", before, re.I)
    prefix = match.group() if match else ""
    start = position - len(prefix)
    instruction = masked_code(statements(source[:start])[-1]).strip().lower()
    if instruction == 'import':
        from deltatext.catalog import runtime_modules, REGISTRY
        ids = resolve_libraries() if enabled_libraries is None else enabled_libraries
        modules = runtime_modules(ids)
        return [Completion(item.runtime_module, item.runtime_module, item.description, 'command')
                for item in REGISTRY.values() if item.runtime_module in modules], prefix, start
    symbols = list(symbols_before(source, start).values())
    entries = []
    def with_keyword_fallback(items):
        # Rank contextual choices first, but allow every implemented keyword
        # to be completed while editing an unfinished or invalid instruction.
        seen = {item.label for item in items}
        for word in sorted(RESERVED | NEW_WORDS | set(STATEMENTS) | BUILTIN_DOCS.keys()):
            if prefix and not word.startswith(prefix.lower()):
                continue
            if word not in seen:
                category = syntax_style(word)
                items.append(Completion(word, word, DOCS[word], category))
        return items
    stack = open_blocks(source[:start])
    if re.fullmatch(r'(?:(?:global|local)\s+)?make',instruction):
        from deltatext.catalog import MAKE_CREATORS,runtime_modules
        modules=runtime_modules(resolve_libraries() if enabled_libraries is None else enabled_libraries)
        kinds=['table','file'] if instruction=='make' else ['table']
        kinds += [kind for kind,constructors in MAKE_CREATORS.items() if any(item.split('.')[0] in modules for item in constructors)]
        return [Completion(kind,kind+(' named ' if kind in ('table','file') else ' named name using '),
            'Create a '+kind+' with MAKE using the existing creation rules.','command') for kind in kinds],prefix,start
    if re.fullmatch(r'(?:(?:global|local)\s+)?make\s+\w+',instruction):
        if instruction.split()[-1] in ('table','file'):
            return [Completion('named','named ','Name the new table or file.','command')],prefix,start
        return [Completion('named','named ','Choose the variable receiving the new object.','command'),
                Completion('using','using ',DOCS['using'],'command')],prefix,start
    if re.search(r'\bmake\s+\w+\s+named\s+\w+$',instruction):
        return [Completion('using','using ',DOCS['using'],'command')],prefix,start
    if instruction in ('global','local'):
        return [Completion(word,word+' ',DOCS[instruction]+' '+DOCS[word], 'permanent' if word.startswith('p') else 'command' if word=='make' else 'mutable')
                for word in ('let','set','plet','pset','make')],prefix,start
    if instruction=='open':
        return [Completion('file','file ',DOCS['open file'],'command')],prefix,start
    if instruction=='then':
        return [Completion(word,word+' ',DOCS['then '+word],'control') for word in ('if','do')],prefix,start
    if re.search(r'\bwas(?:\s+not)?$',instruction):
        from deltatext.history import SUPPORTED_ACTIONS
        choices=[Completion(word,word,DOCS[word],'operator') for word in sorted(SUPPORTED_ACTIONS)]
        if instruction.endswith('was'):choices.insert(0,Completion('not','not ',DOCS['not'],'operator'))
        return choices,prefix,start
    if instruction in ('global let','global set','local let','local set'):
        scoped=symbols_before(source,start,instruction.split()[0])
        return [item for item in scoped.values() if item.mutable],prefix,start
    if instruction in ('set', 'let') or re.search(r'\bstore\s+in$', instruction):
        return [item for item in symbols if item.category != 'permanent' and item.mutable], prefix, start
    if instruction in ('pset', 'plet','global plet','global pset','local plet','local pset'):
        return [], prefix, start
    if instruction.endswith(' is'):
        choices = [Completion(value, value, DOCS[value], 'operator')
                   for value in ('greater than', 'less than', 'greater than or equal to', 'less than or equal to')]
        return with_keyword_fallback(choices + symbols + [Completion(value, value, DOCS[value], 'operator') for value in ('not', 'true', 'false', 'null', 'text')]), prefix, start
    if not instruction or prefix.lower().startswith("end"):
        if stack:
            kind = stack[-1]
            entries.append(Completion("end " + kind, "end " + kind, "Close the innermost open " + kind + " block.", "ending"))
        if prefix.lower().startswith("end"):
            entries.extend(Completion('end ' + kind, 'end ' + kind, 'Close a ' + kind + ' block.', 'ending')
                           for kind in ('if', 'when', 'while', 'repeat', 'function', 'for', 'with', 'try','then if','then do') if not stack or kind != stack[-1])
            return entries, prefix, start
        words = list(set(STATEMENTS) | {'when','global','local','then','check','function', 'return', 'call', 'for', 'break', 'continue', 'try', 'with', 'import'})
        for label, (insertion, description, category) in SNIPPETS.items():
            entries.append(Completion(label, insertion, description, category))
    elif re.fullmatch(r"(?:(?:global|local)\s+)?(?:set|let|pset|plet)\s+[a-z_][a-z0-9_]*", instruction):
        return [Completion("to", "to ", "Separate the variable name from its value; = also works.")], prefix, start
    elif instruction.startswith(("set ", "let ", "pset ", "plet ")) and not re.search(r"\bto\b|=", instruction):
        return symbols, prefix, start
    else:
        words = ["true", "false", "null", "text", "not", "is", "equals", "and", "or", "plus", "minus", "multiply", "divide"]
        entries.extend(symbols)
    for word in words:
        category = syntax_style(word)
        entries.append(Completion(word, word, DOCS[word], category))
    if instruction:
        entries.extend(Completion(phrase, phrase, DOCS[phrase], "operator") for phrase in PHRASES if phrase.startswith("is "))
    seen = set()
    return with_keyword_fallback([item for item in entries if not (item.label in seen or seen.add(item.label))]), prefix, start


def hover_description(word, source, position, directory=None):
    if in_literal_or_comment(source, position):
        return ""
    symbol = symbols_before(source, position).get(word)
    member = member_context(source, position + len(word), directory)
    if member and word in member[0]: return member[0][word]
    return symbol.description if symbol else DOCS.get(word.lower(), "")


def highlighted_html(text, theme):
    from html import escape
    result, end = [], 0
    for start, stop, category in spans(text):
        result.append(escape(text[end:start]))
        result.append('<span style="color:' + theme.colors[category] + '">' + escape(text[start:stop]) + '</span>')
        end = stop
    result.append(escape(text[end:]))
    return ''.join(result)
