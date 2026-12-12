"""Lightweight, trusted library metadata. Importing this never loads a runtime."""
from dataclasses import dataclass, field
from importlib import import_module
from . import __version__

MAKE_CREATORS={
 'window':('graphics.window','game2d.window','gui.window'),
 'object':('graphics.entity','game2d.entity'), 'sprite':('graphics.sprite','game2d.sprite'),
 'scene':('game2d.scene',), 'animation':('animation.make',), 'timeline':('animation.timeline',),
 'sound':('audio.sound','game2d.sound'), 'music':('audio.music','game2d.music'),
 'image':('graphics.image','game2d.image','gui.image'),
 **{kind:('gui.'+kind,) for kind in ('button','label','input','password','multiline','checkbox','radio','slider','progress','dropdown','panel','scroll')}}

STATUS_COLORS={'IN DEVELOPMENT':'#89918D','BETA':'#FFD84A','ALPHA':'#80FF36'}
STATUS_MEANINGS={
 'IN DEVELOPMENT':'Planned, incomplete, or unavailable for normal use.',
 'BETA':'Newly implemented; basic functionality is available and still undergoing development and testing.',
 'ALPHA':'Substantially developed; core functionality is established and sufficiently tested for normal use.'}

LIBRARY_DOCS = {
 'math':{'abs':'Absolute numeric value.','min':'Smallest supplied number.','max':'Largest supplied number.',
         'round':'Round to an optional number of decimal places.','sqrt':'Nonnegative square root.',
         'sin':'Sine in radians.','cos':'Cosine in radians.','tan':'Tangent in radians.',
         'pi':'The numeric constant pi.','e':'The numeric constant e.'},
 'random':{'seed':'Set a reproducible generator seed.','integer':'Random integer including both bounds.',
           'number':'Random decimal from zero up to one.','choice':'Choose an item from a nonempty list.'},
 'time':{'now':'Monotonic elapsed seconds.','sleep':'Wait for seconds; Stop remains available in Studio.'},
 'strings':{'length':'Number of Unicode characters.','split':'Split text into a list.','join':'Join a list of text with a separator.',
            'replace':'Replace occurrences of text.','upper':'Uppercase text.','lower':'Lowercase text.','contains':'Test whether text contains a substring.'},
 'files':{'exists':'Check whether a file exists.','read_text':'Read a UTF-8 file.','write_text':'Create or replace UTF-8 text.',
          'append_text':'Append UTF-8 text.','read_lines':'Read a list of lines, retaining line endings.'},
}

BUILTIN_DOCS = {'input':'Read a text answer in the Studio console.', 'integer':'Convert an exact whole number or numeric text.',
 'decimal':'Convert a number or numeric text to decimal.', 'string':'Convert a value to its displayed text.',
 'length':'Count characters, list items, or table properties.', 'split':'Split text into a list.', 'join':'Join text items with a separator.',
 'replace':'Replace text occurrences.', 'upper':'Uppercase text.', 'lower':'Lowercase text.', 'contains':'Test membership in text, lists, or tables.',
 'range':'Create a stop-exclusive integer range.', 'list':'Create a list from the supplied values.', 'table':'Create an empty table.',
 'push':'Append an item to a mutable list.', 'remove':'Remove a list index or table property.', 'keys':'List table property names.', 'values':'List table values.'}

GAME_DOCS={
 'window':'Create a window: window(title,width,height[,background,fps]).',
 'run':'Run until closed, or for an optional number of frames.', 'close':'Close the game window.',
 'background':'Change the background color.', 'fullscreen':'Choose fullscreen (true) or windowed (false).',
 'on':'Register a named function for update, draw, keyboard, mouse, collision, or restart events.',
 'timer':'Call a function after seconds; optional true repeats the timer.', 'pause':'Pause updates while drawing/input continue.',
 'restart':'Resume updates and invoke the registered restart handler.',
 'entity':'Create a rendered entity: entity(name,x,y,width,height[,color]).',
 'move':'Move an entity by dx,dy; multiply speed by frame delta for smooth movement.',
 'remove':'Remove an entity.', 'show':'Show an entity.', 'hide':'Hide an entity.',
 'rect':'Draw a rectangle: rect(x,y,width,height,color).', 'circle':'Draw a circle: circle(x,y,radius,color).',
 'line':'Draw a line: line(x1,y1,x2,y2,color[,width]).', 'text':'Draw text: text(message,x,y[,color,size]).',
 'clear':'Clear persistent drawing commands.', 'image':'Load a transparent image from a relative or absolute path.',
 'sprite':'Create an entity using a loaded image: sprite(name,image,x,y,width,height).',
 'key':'Is a key held?', 'pressed':'Was a key pressed this frame?', 'released':'Was a key released this frame?',
 'mouse':'Return mouse coordinates as [x,y].', 'mouse_button':'Is mouse button 1 (left), 2 (right), or 3 (middle) held?',
 'overlap':'Test axis-aligned overlap between two entities.', 'circles':'Test overlap of circles x,y,r and x,y,r.',
 'inside':'Is an entity fully inside the window?',
 'sound':'Load a WAV sound effect.', 'music':'Load background music using installed Qt codecs.',
 'play':'Play a sound or music handle.', 'stop':'Stop an audio handle.', 'volume':'Set audio volume from 0 to 1.'}


DOCS = {
    "set": "Create or update a mutable variable. set health = 100.",
    "let": "Same as set: create or update a mutable variable.",
    "pset": "Create a new permanent variable. It cannot be reassigned.",
    "plet": "Same as pset: create a new permanent variable.",
    "print": 'Display comma-separated values. print("Hello", name).',
    "ask": 'Read a text answer. ask "Name?", store in name.',
    "if": "Run a block when its Boolean condition is true. Close with end if.",
    "else": "Choose the fallback branch of an if block.",
    "repeat": "Repeat a block a nonnegative integer number of times.",
    "while": "Repeat while a Boolean condition stays true.",
    "text": "Begin an English text literal; close it with end text.",
    "end text": "Close an English text literal. Double end inside text to quote it.",
    "is": "Compare values for equality. Also supports equals, =, and ==.",
    "is not": "Compare values for inequality. Same as !=.",
    "read": 'Read UTF-8 text. read file "data.txt", store in contents.',
    "write": 'Create or replace a UTF-8 file. write "data" to file "data.txt".',
    "append": 'Add exact text to the end of a UTF-8 file; adds no separator.',
    "create": 'Create a new empty file; refuses to replace an existing file.',
    "and": "Both Boolean conditions must be true; skips an unneeded right operand.",
    "or": 'Either Boolean condition may be true. In a condition, answer is "yes" or "y" accepts either text choice. Skips unneeded alternatives.',
    "not": "Reverse a Boolean condition.",
    "plus": "Add two numbers.", "minus": "Subtract, or give a number a negative sign.",
    "multiply": "Multiply numbers before addition and subtraction.",
    "divide": "Divide numbers; zero is not a valid divisor.",
    'true': 'A Boolean value that makes an if condition pass.',
    'false': 'A Boolean value that skips an if branch or stops a while loop.',
    'null': 'Represent no value; different from zero, false, or empty text.',
    'end': 'Begin a closing phrase, such as end if, end while, end repeat, or end text.',
    'equal': 'Use in or equal to to include the boundary value in an ordering comparison.',
    'equals': 'Check whether two values are equal. Same as is, =, or ==.',
    'file': 'Introduce the filename or path in a create, open, read, write, or append instruction.',
    'open file': 'Open an existing file in its Windows default application, or launch an executable. Does not create or overwrite the file.',
    'greater': 'Use in is greater than to check whether a number is above another number.',
    'less': 'Use in is less than to check whether a number is below another number.',
    'than': 'Connect greater or less to the number being compared.',
    'to': 'Separate an assignment name and value, or file contents and their destination.',
    'store': 'Use store in to name the variable receiving an answer or file contents.',
    'in': 'Follow store with in and a destination name: store in answer.',
    'times': 'Finish a repeat count: repeat 3 times. runs the block three times.',
    'else if': 'Try another condition when the earlier if branches did not match.',
    'end if': 'Close the current if, else if, or else block.',
    'end while': 'Close the body of a while loop; its condition is checked again.',
    'end repeat': 'Close the body of a counted repeat loop.',
    'is greater than': 'Check whether the left number is above the right number.',
    'is less than': 'Check whether the left number is below the right number.',
    'is greater than or equal to': 'Check whether the left number is above or equal to the right number.',
    'is less than or equal to': 'Check whether the left number is below or equal to the right number.',
    'greater than': 'After is, check whether the left number is above the right number.',
    'less than': 'After is, check whether the left number is below the right number.',
    'greater than or equal to': 'After is, compare numbers while also allowing equal values.',
    'less than or equal to': 'After is, check for a smaller number or an equal value.',
    'create file': 'Create a new empty file; fail if the filename already exists.',
    'read file': 'Load UTF-8 file contents into the variable named after store in.',
    'store in': 'Choose the variable that receives an answer or the contents of a file.',
}
DOCS.update(BUILTIN_DOCS)
DOCS['make']='Create a table or file, or use an existing library constructor: make table named soldier, or make button named action using gui.button(...).'
DOCS['using']='After MAKE, introduce the existing library constructor call. Import the library first.'
DOCS.update({'function':'Define a named function with parameters. Close with end function.',
 'return':'Return a value from the current function.', 'call':'Run a function for its effects: call greet(name).',
 'for':'Begin for each name in collection. Close with end for.', 'each':'Choose each list item, table key, or text character.',
 'break':'Leave the innermost loop.', 'continue':'Skip to the next iteration of the innermost loop.',
 'try':'Run code that may fail; catch a recoverable error.', 'catch':'Handle a recoverable error in a structured error table.',
 'with':'Open a file for a block and always close it afterward.', 'open':'Open an existing file or application on Windows with open file. Inside with, open still opens a managed UTF-8 resource.',
 'reading':'Open an existing file for reading.', 'writing':'Create or replace file contents when opening.',
 'appending':'Open for adding text at the end.', 'creating':'Create a new file; refuse replacement.',
 'as':'Choose the alias of a module or managed file.', 'import':'Load an allowlisted library or a DeltaText .dt module.',
 'named':'Give a new table its variable name.', 'modulo':'Remainder with the sign of the divisor. Same as %.',
 'power':'Raise a number to a whole-number exponent. Same as **.'})
for _kind in ('function','for','try','with'):
    DOCS['end '+_kind]='Close the innermost '+_kind+' block.'
DOCS.update({
 'when':'An ordinary condition, like if: when Health < 50 then. print "Medic". end when. Its result is available to THEN.',
 'end when':'Close a WHEN condition. Use end when for when, and end if for if.',
 'else when':'Test another condition when no earlier branch matched. Like else if.',
 'global':'Prefix let/set/plet/pset to target the current program or module global binding, even inside a function.',
 'local':'Prefix let/set/plet/pset to create or update a binding in the current block or function. Top-level locals live for the program session.',
 'then':'Continue after a completed ordinary condition with then if or then do; THEN does not replace the saved ordinary result.',
 'then if':'Run extra actions when a Boolean or historical condition is true. Close with end then if.',
 'then do':'Run extra actions only when the previous ordinary condition succeeded. Close with end then do.',
 'do':'Use after then for additional actions after a successful ordinary condition.',
 'previous':'The saved ordinary if/else-if result in this execution scope; THEN blocks do not overwrite it.',
 'previous is true':'Check whether the last ordinary if/else-if selected a matching condition.',
 'previous is false':'Check whether the last ordinary if/else-if had no matching condition, even if its else ran.',
 'was':'Inspect a past action without waiting: printed/changed/called/created, plus compatible Audio and Animation resource actions.',
 'printed':'Use was printed to match one exact successfully printed text payload.',
 'changed':'Use was changed to check a real value change of this binding or table property; creation and identical assignments do not count.',
 'called':'Use functionName was called, without (), to check whether that function completed successfully.',
 'created':'Use name was created to check creation in this scope. A valid absent name returns false.',
 'check':'Evaluate a Boolean condition once and store true/false: check if Health < 50, store in injured. No end check.',
 'end then if':'Close the current THEN IF continuation block.',
 'end then do':'Close the current THEN DO continuation block.'})
for _action in ('played','paused','stopped','completed','started'):
    DOCS[_action]='Historical resource action; requires a compatible Audio or Animation handle, not an event wait.'
for _action in ('printed','changed','called','created','played','paused','stopped','completed','started'):
    DOCS['was '+_action]=DOCS[_action]
    DOCS['was not '+_action]='Negate the historical '+_action+' check; querying does not clear history.'
PHRASES = ("else if", "else when", "end when", "end if", "end while", "end repeat", 'end function','end for','end with','end try', "is not", "is greater than",
           "is less than", "is greater than or equal to", "is less than or equal to", "create file", "open file", "read file", "store in")
PHRASES+=('global let','global set','global plet','global pset','local let','local set','local plet','local pset',
          'then if','then do','end then if','end then do','previous is true','previous is false',
          *(form+action for action in ('printed','changed','called','created') for form in ('was ','was not ')))
for _mode in ('global','local'):
    for _alias in ('let','set','plet','pset'):DOCS[_mode+' '+_alias]=DOCS[_mode]+' '+DOCS[_alias]
SNIPPETS = {
    'if either answer':('if lower(answer) is "yes", "y".\n    print "Accepted".\nend if.','Accept either lowercase answer; commas list equality choices, while and still joins complete conditions.','control'),
    'when block':('when true then.\n    \nend when.','An ordinary condition, equivalent to if; replace true with your test.','control'),
    'then if block':('then if previous is true.\n    \nend then if.','Additional actions after a previous ordinary condition; requires its saved result.','control'),
    'then do block':('then do.\n    \nend then do.','Additional actions only after a successful ordinary condition.','control'),
    'check condition':('check if true, store in result.','Evaluate once and store a Boolean; replace true with your condition.','control'),
    'function block': ('function identity(value).\n    return value.\nend function.', 'A function with a named parameter and return value.', 'command'),
    'for each block': ('for each item in [1, 2, 3].\n    print item.\nend for.', 'Visit each item in a list.', 'control'),
    'try block': ('try.\n    \ncatch problem.\n    print problem.message.\nend try.', 'Handle a recoverable error.', 'control'),
    'with open file': ('with open "data.txt" for reading as file.\n    read from file, store in contents.\nend with.', 'Always close the file when the block finishes.', 'command'),
    'create table': ('create table named soldier.\nset soldier.health = 100.', 'Create named properties in a table.', 'mutable'),
    "if block": ("if true.\n    \nend if.", "A condition with its matching ending.", "control"),
    "repeat block": ("repeat 3 times.\n    \nend repeat.", "A counted loop with its matching ending.", "control"),
    "while block": ("while false.\n    \nend while.", "A loop; replace false with a condition that can finish.", "control"),
    "ask input": ('ask "Your name?", store in name.', "Read a text answer into name.", "command"),
    "write file": ('write "Contents" to file "data.txt".', "Creates or replaces data.txt.", "command"),
    "read file": ('read file "data.txt", store in contents.', "Load UTF-8 data into contents.", "command"),
}


@dataclass(frozen=True)
class Template:
    id: str
    title: str
    source: str


@dataclass(frozen=True)
class Library:
    id: str
    name: str
    description: str
    status: str = 'IN DEVELOPMENT'
    available: bool = False
    version: str = ''
    instructions: dict = field(default_factory=dict)
    dependencies: tuple = ('core',)
    documentation: tuple = ()
    examples: tuple = ()
    templates: tuple = ()
    tools: tuple = ()
    runtime_module: str = ''
    factory: str = ''
    reason: str = ''


class LibraryError(ValueError): pass

REGISTRY={}
MODULE_DOCS={}


def register_library(library):
    """Trusted developer registration, never read from project configuration."""
    if not library.id.isidentifier() or library.id in REGISTRY:
        raise LibraryError('Library identifiers must be unique Python-style names.')
    if library.status not in STATUS_COLORS or library.available != (library.status!='IN DEVELOPMENT'):
        raise LibraryError('Library availability must agree with its DeltaText development status.')
    if library.runtime_module and library.available and (not library.factory or not library.instructions):
        raise LibraryError('A functional runtime library needs its tested factory and supported members.')
    REGISTRY[library.id]=library
    if library.runtime_module and library.available:
        if library.runtime_module in MODULE_DOCS:
            REGISTRY.pop(library.id)
            raise LibraryError('Two libraries cannot register the same runtime module.')
        MODULE_DOCS[library.runtime_module]=library.instructions


def resolve_libraries(environment='general', enabled=()):
    """Resolve dependencies once with useful missing/unavailable/cycle errors."""
    roots=([key for key,item in REGISTRY.items() if item.available and key!='general']+list(enabled)
           if environment=='general' else [environment,*enabled])
    if environment not in REGISTRY:raise LibraryError(f'Unknown development environment: {environment}.')
    result=set(); active=set()
    def visit(key):
        if key in result:return
        if key in active:raise LibraryError(f'Circular library dependency involving {key}.')
        item=REGISTRY.get(key)
        if item is None:raise LibraryError(f'The required library {key} is missing from this Studio installation.')
        if not item.available:raise LibraryError(f'{item.name} is IN DEVELOPMENT and cannot be used to create a functional project.')
        active.add(key)
        for dependency in item.dependencies:visit(dependency)
        active.remove(key);result.add(key)
    for key in roots:visit(key)
    return frozenset(result)


def runtime_modules(ids):
    return frozenset(REGISTRY[key].runtime_module for key in ids if REGISTRY[key].runtime_module)


def load_runtime(engine,name):
    item=next((item for item in REGISTRY.values() if item.runtime_module==name and item.available),None)
    if item is None:
        engine.error(engine.current_token,f'The module {name!r} is not available.',
                     'Import '+', '.join(MODULE_DOCS)+', or a quoted .dt source file.',code='DT2201',title='Module not found')
    module, function=item.factory.split(':')
    return getattr(import_module(module),function)(engine,name)


def factory_modules():
    return sorted({item.factory.split(':')[0] for item in REGISTRY.values() if item.available and item.factory})


@dataclass(frozen=True)
class SyntaxMetadata:
    keyword: str
    category: str
    style: str
    documentation: str
    library: str = 'core'
    status: str = 'ALPHA'
    example: str = ''


# Styles reuse existing theme slots so saved themes need no migration.
SYNTAX_METADATA={word:SyntaxMetadata(word,'command','command',description)
                 for word,description in {**BUILTIN_DOCS,**DOCS}.items() if word.isidentifier()}
for _category,_style,_words in (
 ('scope','permanent','global local'),
 ('history','operator','was previous printed changed called created played paused stopped completed started'),
 ('conditional','control','if when else then do check repeat while for each break continue try catch'),
 ('mutable','mutable','let set'),('permanent','permanent','plet pset'),
 ('boolean','permanent','true false'),
 ('operator','operator','is equals not greater less than or equal and plus minus multiply divide modulo power null')):
    for _word in _words.split():
        SYNTAX_METADATA[_word]=SyntaxMetadata(_word,_category,_style,DOCS.get(_word,BUILTIN_DOCS.get(_word,'')))


def syntax_style(word,default='command'):
    metadata=SYNTAX_METADATA.get(word)
    return metadata.style if metadata else default


GUIDES={'Opening files and Notepad':'open-files.md','Answer choices':'condition-choices.md','MAKE creation':'make-guide.md','DeltaText Academy':'academy.md','Development libraries':'development-libraries.md','Development stages':'development-expansion.md','Development report':'development-report.md',"Beginner's guide":"beginners-guide.md",'Keyword reference':'keywords.md',
 'Language specification':'specification.md','Studio guide':'studio-guide.md',
 'Build and share programs':'program-builds.md','Language expansion':'expansion-guide.md',
 '2D game guide':'game2d-guide.md','Optional periods':'optional-terminators.md','Library Hub':'library-hub.md','Copying text':'clipboard-fix.md','Scopes and history':'scopes-history-guide.md','Syntax colors':'syntax-highlighting-0.6.1.md'}
BASE_GUIDES=('open-files.md','condition-choices.md','make-guide.md','beginners-guide.md','keywords.md','specification.md','studio-guide.md','program-builds.md','optional-terminators.md','library-hub.md','clipboard-fix.md','scopes-history-guide.md','syntax-highlighting-0.6.1.md')


def documentation_for(environment,enabled=()):
    paths=set(BASE_GUIDES)
    for key in resolve_libraries(environment,enabled):paths.update(REGISTRY[key].documentation)
    return {title:path for title,path in GUIDES.items() if environment=='general' or path in paths} | {
        path.removesuffix('.md').replace('-',' ').title():path for path in sorted(paths) if path not in GUIDES.values()}


def examples_for(environment,enabled=()):
    return sorted({path for key in resolve_libraries(environment,enabled) for path in REGISTRY[key].examples})


HELLO=Template('hello','Hello DeltaText','#! Your DeltaText project\nprint "Hello, DeltaText!"\n')
GAME=Template('movement','Movement game','import game2d\ncall game2d.window("My DeltaText Game",800,500)\nlet player=game2d.entity("player",100,200,32,32,"lime")\nfunction update(dt)\n    if game2d.key("D")\n        call game2d.move(player,200*dt,0)\n    end if\nend function\ncall game2d.on("update",update)\ncall game2d.run()\n')
GRAPHICS=Template('shapes','Shapes and text','import game2d\ncall game2d.window("Graphics",640,360)\ncall game2d.rect(40,60,100,80,"lime")\ncall game2d.text("Hello, DeltaText!",40,200)\ncall game2d.run()\n')
AUDIO=Template('sound','Play a WAV file','import game2d\nimport files\nif files.exists("sound.wav")\n    call game2d.window("Audio",400,200)\n    let effect=game2d.sound("sound.wav")\n    call game2d.play(effect)\n    call game2d.run(180)\nelse\n    print "Put a PCM WAV file named sound.wav beside main.dt, then Run again."\nend if\n')

VISUAL_DOCS={
 'resize':'Resize the shared window to width,height (1..8192).',
 'camera':'Set world camera x,y[,zoom]; input mouse coordinates stay in window pixels.',
 'follow':'Follow a live entity with the camera.',
 'layer':'Set the layer for subsequent drawing commands; entities use their layer property.',
 'scale':'Multiply a mutable entity width/height by positive x/y factors.',
 'opacity':'Set entity opacity from 0 to 1.',
 'font':'Set the font family for subsequent text commands.',
 'clip':'Clip subsequent drawings to x,y,width,height.',
 'unclip':'Remove the current drawing clip.',
 'unload':'Unload an image after removing sprites that use it.'}
GAME_DOCS.update(VISUAL_DOCS)
GAME_DOCS.update({'scene':'Create a named scene (maximum 64).','change_scene':'Switch active scene; runs scene_exit/scene_enter callbacks with the scene name.',
 'scene_name':'Read the active scene name.','velocity':'Set entity vx,vy in pixels per second and enable its body.',
 'gravity':'Set global acceleration x,y for enabled bodies.','resolve':'Separate the first overlapping AABB from the second; optional bounce 0..1.',
 'id':'Read the stable numeric identifier of a live entity.'})
GRAPHICS_DOCS={name:GAME_DOCS[name] for name in ('window','run','close','background','fullscreen','on','timer','entity','move','remove','show','hide','rect','circle','line','text','clear','image','sprite','key','pressed','released','mouse','mouse_button',*VISUAL_DOCS)}

AUDIO_DOCS={
 'sound':'Load a PCM WAV sound handle with pausing support.', 'music':'Load music using available Qt codecs.',
 'play':'Play asynchronously.','pause':'Pause without losing playback position.','resume':'Resume paused audio.',
 'stop':'Stop playback.','loop':'Set looping with loop(handle[,true]).','volume':'Set handle volume 0..1.',
 'master':'Set master gain 0..1.','sound_volume':'Set the sound channel gain.','music_volume':'Set music channel gain.',
 'mute':'Mute all shared audio, optionally passing a Boolean.','unmute':'Restore gains.',
 'completed':'True when this playback ended naturally.','position':'Current music/sound position in milliseconds.',
 'unload':'Release one loaded handle.','close':'Release shared program audio resources.',
 'run':'Process audio events for seconds without requiring a game window.',
 'on_complete':'Register a zero-argument completion callback; separate from WAS.'}

GUI_DOCS={
 'window':'Create window(id,title,width,height); returns a mutable property table.',
 'label':'Create label(id,text,x,y,width,height[,parent]).',
 'button':'Create an interactive button.', 'input':'Create a single-line text input.',
 'multiline':'Create a multiline text box.', 'password':'Create a masked single-line input; not a credential storage system.', 'checkbox':'Create a checkbox; checked is Boolean.',
 'radio':'Create a radio button; siblings in the same parent are exclusive.',
 'slider':'Create a horizontal slider with value 0..100.', 'progress':'Create a progress bar with value 0..100.',
 'dropdown':'Create a dropdown; set choices with gui.options and select its value index.',
 'panel':'Create panel(id,x,y,width,height[,parent]).', 'scroll':'Create a scrollable container.',
 'image':'Create image(id,path,x,y,width,height[,parent]) using shared image resources.',
 'layout':'Use vertical or horizontal layout in a container.', 'options':'Set a nonempty list of dropdown text choices.',
 'on':'Register on(handle,event,function). Events have documented parameter counts.',
 'off':'Remove a registered event callback.', 'run':'Process GUI events; optional seconds, zero means until closed.',
 'close':'Close one element or all windows.', 'click':'Invoke a button click through the native widget.',
 'find':'Find an open element by ID.', 'is_open':'Test whether a handle is still open.',
 'show':'Show an element.', 'hide':'Hide an element.'}
GUI_EXAMPLES=('development/calculator-gui.dt','development/login-gui.dt','development/health-gui.dt','development/settings-gui.dt','development/controls-gui.dt')
GUI_START=Template('controls','GUI controls','import gui\nlet window=gui.window("main","DeltaText application",640,360)\nlet title=gui.label("title","Hello, DeltaText!",20,20,400,40)\nlet quit=gui.button("quit","Close",20,100,160,40)\nfunction close_window()\ncall gui.close(window)\nend function\ncall gui.on(quit,"click",close_window)\ncall gui.run()\n')

register_library(Library('general','General','All implemented DeltaText functionality. New registered libraries are discovered automatically.',
 'ALPHA',True,__version__,DOCS,(),('beginners-guide.md','specification.md','studio-guide.md','expansion-guide.md','game2d-guide.md','optional-terminators.md','program-builds.md'),
 ('beginner-examples.dt','optional-terminators.dt','scopes-history-discount.dt'),(HELLO,),('editor','debugger','builder'),reason='Established editor and language; individual included libraries keep their own status.'))
register_library(Library('core','Core','The language, variables, conditions, loops, functions, collections, text and input.',
 'ALPHA',True,__version__,DOCS,(),('beginners-guide.md','specification.md','optional-terminators.md'),
 ('beginner-examples.dt','functions-and-health.dt','inventory.dt','scopes-history-discount.dt','make/tables.dt','make/files.dt'),(HELLO,),('editor','debugger','builder'),reason='179 core/game and 35 review tests establish the language foundation.'))

_module_metadata={
 'math':('Mathematics','Numbers, rounding, roots and trigonometry.',('arithmetic.dt','calculator.dt'),'print math.sqrt(81)\n'),
 'random':('Random','Seeded random numbers and list choices.',(), 'call random.seed(42)\nprint random.integer(1,6)\n'),
 'time':('Time','Monotonic elapsed time and short waits; not calendar dates.',(), 'print time.now()\n'),
 'strings':('Strings','Text length, splitting, joining, replacement and case conversion.',('dfu-database.dt',),'print strings.upper("Unit ready")\n'),
 'files':('File Management','UTF-8 files and managed file blocks.',('managed-files.dt','dfu-database.dt','files.dt'),'print files.exists("data.txt")\n'),
 'game2d':('Game Development','Real 2D windows, scenes, motion, input, collisions, timers and audio.',('movement-2d.dt','collision-2d.dt','dfu-2d-game.dt','development/scenes.dt','development/health.dt','development/collect.dt'),'')}
for _module,_docs in {**LIBRARY_DOCS,'game2d':GAME_DOCS}.items():
    _name,_description,_examples,_body=_module_metadata[_module]
    register_library(Library(_module,_name,_description,'BETA' if _module=='game2d' else 'ALPHA',True,__version__,_docs,
        ('core',),('game2d-guide.md',) if _module=='game2d' else ('expansion-guide.md',),_examples,
        (GAME,) if _module=='game2d' else (Template('starter',_name+' starter','import '+_module+'\n'+_body),),
        ('editor','debugger','builder'),_module,'deltatext.stdlib.libraries:_build_module',
        'New 2D foundation tested with rendered pixels, real input, resources, and native game checks.' if _module=='game2d' else 'Implemented allowlisted module with positive, error and regression coverage.'))

register_library(Library('graphics','Graphics','Independent drawing, transforms and resources over the shared visual backend.',
 'BETA',True,__version__,GRAPHICS_DOCS,('core',),('game2d-guide.md','development-libraries.md','development-expansion.md'),('development/graphics.dt',),
 (Template('drawing','Draw shapes',GRAPHICS.source.replace('game2d','graphics')),),('editor','debugger','builder'),
 'graphics','deltatext.stdlib.visual:create_module','Real Qt rendering and shared-backend regression coverage.'))

register_library(Library('audio','Audio','Independent asynchronous playback, mixing and historical resource checks.',
 'BETA',True,__version__,AUDIO_DOCS,('core',),('development-libraries.md','development-expansion.md',),('development/audio.dt',),
 (Template('audio','Audio starter','import audio\nprint "Load a PCM WAV with audio.sound, then play it and process events using audio.run(seconds)."\n'),),
 ('editor','debugger','builder'),'audio','deltatext.stdlib.audio:create_module','Real Qt media state and resource tests; physical audibility still needs hardware listening.'))

for _id,_name,_description,_deps,_instructions,_templates,_docs,_examples in (
 ('input','Input','Core console input and conversion, with no separate input module to import.',('core',),{key:DOCS[key] for key in ('ask','input','integer','decimal')},(Template('input','Ask a question','let name=input("Your name? ")\nprint "Hello",name\n'),),('expansion-guide.md',),('choices.dt','calculator.dt')),
 ('debugging','Debugging','The existing Studio debugger: breakpoints, steps, locals and call stack.',('core',),{},(HELLO,),('studio-guide.md',),('functions-and-health.dt',))):
    register_library(Library(_id,_name,_description,'BETA' if _id in ('graphics','audio') else 'ALPHA',True,__version__,_instructions,
        _deps,_docs,_examples,_templates,('editor','debugger','builder'),reason='Uses the tested existing implementation; does not introduce a duplicate runtime library.'))

register_library(Library('gui','GUI / UI','Native DeltaText windows, controls, layouts and guarded events.',
 'BETA',True,__version__,GUI_DOCS,('graphics',),('development-libraries.md','development-expansion.md',),GUI_EXAMPLES,(GUI_START,),
 ('editor','debugger','builder'),'gui','deltatext.stdlib.gui:create_module','Native widget, event, property and cleanup regression coverage.'))
register_library(Library('applications','Application Development','Standalone desktop applications using the GUI library and core language.',
 'BETA',True,__version__,GUI_DOCS,('gui',),('development-expansion.md','program-builds.md'),GUI_EXAMPLES,(GUI_START,),
 ('editor','debugger','builder'),reason='Uses the implemented GUI system rather than a duplicate application framework.'))

ANIMATION_DOCS={
 'make':'Create animation(name,target,property,durationSeconds). Supports mutable Graphics/Game entities and GUI controls.',
 'keyframe':'Set keyframe(animation,timeSeconds,value); at most 64 per animation.',
 'timeline':'Create a named timeline of property animations.', 'add':'Add a child animation with an optional seconds offset to an unused timeline.',
 'start':'Start from time zero.', 'pause':'Pause at the current position.', 'resume':'Continue a paused animation.',
 'stop':'Stop, keeping the displayed value.', 'restart':'Start again at time zero.',
 'loop':'Loop a whole animation or timeline; optional Boolean, default true.', 'speed':'Set playback multiplier 0.01..100.',
 'easing':'Use linear, ease_in, ease_out or ease_in_out interpolation.',
 'on_complete':'Register a zero-argument completion callback.', 'completed':'Is this playback completed?',
 'run':'Process animation events until idle or for optional seconds.', 'unload':'Stop and release an animation; unload timelines before their children.'}
register_library(Library('animation','Animation','Independent elapsed-time keyframes and timelines for Graphics, GUI and Game targets.',
 'BETA',True,__version__,ANIMATION_DOCS,('graphics',),('development-libraries.md','development-expansion.md',),
 ('development/animation-graphics.dt','development/animation-gui.dt'),
 (Template('animation','Moving graphic','import graphics\nimport animation\ncall graphics.window("Animation",400,200)\nlet box=graphics.entity("box",10,60,30,30,"lime")\nlet move=animation.make("move",box,"x",1)\ncall animation.keyframe(move,1,300)\ncall animation.start(move)\ncall animation.run()\ncall graphics.close()\n'),),
 ('editor','debugger','builder'),'animation','deltatext.stdlib.animation:create_module','Elapsed-time, native-target, timeline, history and resource regression tests.'))

for _id,_name,_description in (
 ('physics','Physics','A physics engine is planned; basic collision checks already belong to game2d.'),
 ('networking','Networking','Networking APIs have not been implemented.'),
 ('database','Database','Database APIs have not been implemented. Text-file examples are not a SQL library.'),
 ('system','System','System APIs have not been implemented. No unrestricted Python or OS access is exposed.'),
 ('security','Security','A dedicated security library is planned. Existing language safety limits remain active.')):
    register_library(Library(_id,_name,_description,reason='No functional DeltaText API or supporting runtime tests exist yet.'))
