"""Reviewed Academy lessons. No AI or native media is needed to learn core code."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Lesson:
    id:str
    title:str
    kind:str
    objective:str
    explanation:str
    example:str
    challenge:str
    starter:str
    solution:str
    expected:tuple=()
    inputs:tuple=()
    answers:tuple=()
    files:tuple=()
    difficulty:str='Beginner'
    status:str='BETA'
    @property
    def hints(self):
        return HINTS[self.id]


def code(id,title,kind,objective,explanation,example,challenge,solution,expected,starter='',inputs=(),files=()):
    return Lesson(id,title,kind,objective,explanation,example,challenge,starter,solution,tuple(expected),tuple(inputs),files=tuple(files))


LESSONS=(
 code('intro','1. Introduction','program','Run a first program.','An instruction tells DeltaText what to do. Put separate instructions on separate lines; final periods are optional.',
      'print "Welcome"','Display Hello on one line.','print "Hello"',('Hello',)),
 code('print','2. Printing information','fill','Print two values.','print displays text or numbers. Commas put spaces between displayed values.',
      'print "Points",3','Complete the program so it displays Score 10.','print "Score",10',('Score 10',),'print "Score",'),
 code('types','3. Numbers and text','predict','Tell a number from text.','Quoted text stays text. Arithmetic combines numbers.',
      'print 2+3\nprint "2+3"','Predict the two output lines, in order.','5\n2+3',('5','2+3')),
 code('mutable','4. Mutable variables','program','Update a stored value.','let and set both create or update a mutable variable. Read its old value on the right.',
      'let points=4\nset points=points+1\nprint points','Create health at 100, subtract 25, then display 75.','let health=100\nset health=health-25\nprint health',('75',)),
 code('permanent','5. Permanent variables','fix','Read a permanent value without changing it.','plet and pset protect a value in memory. They do not save it to disk. Choose a separate mutable value for changes.',
      'plet maximum=100\nlet current=maximum-10\nprint current','Repair the program to display 90 while keeping maximum permanent.',
      'plet maximum=100\nlet current=maximum-10\nprint current',('90',),'plet maximum=100\nset maximum=90\nprint maximum'),
 code('math','6. Arithmetic','program','Use arithmetic precedence.','Multiplication happens before addition. Parentheses group an expression.',
      'let total=(2+3)*4\nprint total','Display the result of (6+4)*3.','let total=(6+4)*3\nprint total',('30',)),
 code('input','7. User input','program','Read and use text input.','input returns text. In this exercise the checker supplies Ada instead of opening a prompt.',
      'let name=input("Name? ")\nprint "Hello",name','Read a name and display Hello Ada. The checker supplies Ada.',
      'let name=input("Name? ")\nprint "Hello",name',('Hello Ada',),inputs=('Ada',)),
 code('comparisons','8. Comparisons','predict','Recognize equality and inequality.','is and == compare equality. is not and != compare inequality. Comparisons produce true or false.',
      'print 10 is 10\nprint 10 is not 10','Predict the two output lines.','true\nfalse',('true','false')),
 code('conditions','9. If, else if and else','logic','Choose the correct branch.','Conditions must be true or false. else runs when no earlier condition matched.',
      'if 5<10\nprint "small"\nelse\nprint "large"\nend if','Fix the comparison to print Low for health 20.',
      'let health=20\nif health<50\nprint "Low"\nelse\nprint "Ready"\nend if',('Low',),
      'let health=20\nif health>50\nprint "Low"\nelse\nprint "Ready"\nend if'),
 code('loops','10. Repeat loops','program','Repeat work a fixed number of times.','repeat N times runs a block N times; end repeat closes it.',
      'repeat 2 times\nprint "Hi"\nend repeat','Print Go on three separate lines.',
      'repeat 3 times\nprint "Go"\nend repeat',('Go','Go','Go')),
 code('functions','11. Functions','fill','Define a function with a return value.','A function groups instructions. Parameters receive argument values. return sends a result back.',
      'function triple(value)\nreturn value*3\nend function\nprint triple(2)',
      'Define double(value), then print double(7). Expect 14.',
      'function double(value)\nreturn value*2\nend function\nprint double(7)',('14',),'function double(value)\n\nend function\nprint double(7)'),
 code('tables','12. Tables','program','Store named properties.','table() creates an empty table. A dot selects a named property; property dots are not instruction endings.',
      'let player=table()\nset player.health=100\nprint player.health','Create a table, store score 8, then display the score.',
      'let player=table()\nset player.score=8\nprint player.score',('8',)),
 code('scope','13. Global and local','program','Use block-local data to update shared state.','global selects the program root. local lasts only for its block or function.',
      'global let total=10\nif true\nlocal let bonus=2\nglobal set total=total+bonus\nend if\nprint total',
      'Start a global total at 10. In a block add a local bonus of 5, then display 15.',
      'global let total=10\nif true\nlocal let bonus=5\nglobal set total=total+bonus\nend if\nprint total',('15',)),
 code('then','14. THEN IF and THEN DO','program','Continue after a saved condition.','then do runs after a successful ordinary condition. then if previous tests that saved result; THEN does not overwrite it.',
      'if 1<2\nprint "yes"\nend if\nthen do\nprint "next"\nend then do',
      'Run an if true block, then use then do to display Continue exactly once.',
      'if true\nlet ready=true\nend if\nthen do\nprint "Continue"\nend then do',('Continue',)),
 code('was','15. WAS and WAS NOT','program','Inspect a completed past action.','WAS checks history once. It does not wait, call a function or watch for future changes. Creation alone is not a change.',
      'let health=100\nset health=90\nprint health was changed',
      'Change a variable, then display whether it was changed. Expect true.',
      'let health=100\nset health=90\nprint health was changed',('true',)),
 code('check','16. CHECK','fill','Store a Boolean result.','check if condition, store in name stores true or false. It needs no end check.',
      'check if 2<5, store in small\nprint small','Store whether 4 is less than 9 in a variable, then display it.',
      'check if 4<9,store in small\nprint small',('true',),'check if 4<9,store in small\n'),
 code('debug','17. Debugging','fix','Read a diagnostic and repair its cause.','A syntax error prevents parsing. A runtime error happens while running. A logical error runs but gives the wrong result.',
      'let divisor=2\nprint 10/divisor','Repair division by zero so the result is 5.',
      'let divisor=2\nprint 10/divisor',('5',),'let divisor=0\nprint 10/divisor'),
 code('files','18. File management','program','Write and read a private exercise file.','write replaces UTF-8 text. read loads it. Academy only permits simple filenames inside its temporary exercise folder; it discards them afterward.',
      'write "Hi" to file "note.txt"\nread file "note.txt",store in message\nprint message',
      'Write Hello to note.txt, read it back, then display Hello.',
      'write "Hello" to file "note.txt"\nread file "note.txt",store in message\nprint message',('Hello',),files=(('note.txt','Hello'),)),
 Lesson('graphics','19. Graphics and audio','question','Separate drawing from playback.',
      'Graphics draws with the shared renderer. Audio can play without a game window. audio.play is asynchronous; audio.run(seconds) processes events when no other event loop is running.',
      'import graphics\ncall graphics.window("Example",300,200)\ncall graphics.rect(10,10,40,40,"lime")\ncall graphics.run(2)\ncall graphics.close()',
      'Which library plays sound without requiring a game window? Answer with its import name.','','audio',answers=('audio',)),
 Lesson('gui','20. GUI / UI','question','Connect a button event to a function.',
      'GUI controls have IDs and mutable properties. gui.on registers a real callback; WAS is a past-action check, not a click handler.',
      'import gui\nlet window=gui.window("main","Hello",300,200)\nlet label=gui.label("message","Hello",10,10,200,40)\ncall gui.close()',
      'What event name does gui.on use for a button click?','','click',answers=('click',)),
 Lesson('games','21. Game development','question','Use elapsed seconds for movement.',
      'The update callback receives delta: seconds since the previous frame, capped at 0.25. Multiply pixels per second by delta. Animation remains an optional extra library.',
      'import game2d\ncall game2d.window("Move",300,200)\nlet box=game2d.entity("box",10,10,20,20)\ncall game2d.velocity(box,50,0)\ncall game2d.run(2)',
      'At 60 pixels per second, how far should an object move during 0.5 seconds? Enter a number.','','30',answers=('30',)),
 Lesson('animation','22. Animation','question','Distinguish completion from a historical check.',
      'Animation uses keyframes and elapsed time. on_complete registers a callback. WAS completed only checks an existing fact; it does not wait for playback.',
      'import graphics\nimport animation\nlet box=graphics.entity("box",0,0,20,20)\nlet move=animation.make("move",box,"x",1)\ncall animation.keyframe(move,1,100)\ncall animation.start(move)\ncall animation.stop(move)\ncall animation.unload(move)',
      'Does checking move was completed wait until the animation finishes? Answer yes or no.','','no',answers=('no',)),
 code('project','23. Complete project','project','Combine state, a loop and conditions.','Break a program into small steps. Track state, update it, then choose what to display. Test boundary values separately.',
      'let health=100\nrepeat 2 times\nset health=health-10\nend repeat\nprint health',
      'Start health at 100, apply three hits of 15, then print health and Hurt on separate lines when below 60.',
      'let health=100\nrepeat 3 times\nset health=health-15\nend repeat\nprint health\nif health<60\nprint "Hurt"\nend if',('55','Hurt')),
)
LESSONS += (code('make','24. MAKE creation','program','Create a table and a new file.',
 'MAKE creates something new; reading retrieves existing data. MAKE TABLE matches CREATE TABLE. MAKE FILE creates an empty file and refuses to replace an existing file. Academy files stay in the private exercise folder.',
 'make table named vehicle\nset vehicle.speed=20\nprint vehicle.speed',
 'Create a soldier table with health 100 and an empty soldiers.txt file, then print the health.',
 'make table named soldier\nset soldier.health=100\nmake file named "soldiers.txt"\nprint soldier.health',('100',),files=(('soldiers.txt',''),)),)
BY_ID={lesson.id:lesson for lesson in LESSONS}

# Four reviewed levels: concept, relevant instruction, different example, partial guidance.
HINTS={
 'make':('Creating allocates a new value or file; reading needs existing contents.',
         'Use MAKE TABLE for the properties and MAKE FILE for the empty file.',
         'Similar example: make table named vehicle\nset vehicle.speed=20',
         'Give the table a name, assign its health property, create the requested filename, then print the property. Reading is unnecessary for an empty file.'),
 'intro':('Output lets a program communicate with you.','Use the print instruction.','A different greeting: print "Welcome"','Put the requested greeting inside double quotation marks after print.'),
 'print':('One output line can contain more than one value.','Separate displayed values with a comma.','print "Lives",3 displays Lives 3.','Keep the word Score quoted; add the requested number after the comma.'),
 'types':('Text can look like arithmetic without being calculated.','Compare the quoted and unquoted expressions.','print 4+2 displays 6; print "4+2" displays 4+2.','Write two output lines: calculate the first expression, then copy the text inside the second pair of quotes.'),
 'mutable':('A mutable variable can hold a new value later.','Use set or let to update the existing health value.','let energy=50\nset energy=energy-5\nprint energy','Create health first, subtract damage using its current value, then print the result.'),
 'permanent':('A permanent value stays protected even when another value needs to change.','The attempted reassignment of maximum causes the problem.','plet limit=20\nlet current=limit-2','Keep the permanent declaration. Put the reduced value in a different mutable variable and print that variable.'),
 'math':('Grouping changes the order of arithmetic.','Put the addition inside parentheses.','let cost=(2+3)*4\nprint cost','Store the grouped calculation in a variable, then print it. An ungrouped print(...) followed by another operator is not one print argument.'),
 'input':('Input gives your program a text value to use.','Store the result of input before printing the greeting.','let town=input("Town? ")\nprint "Visiting",town','The checker supplies the name. Print the greeting word and the stored name with a comma between them.'),
 'comparisons':('Equality and inequality ask opposite questions.','is asks whether the values match; is not reverses that result.','print 2 is 3 displays false.','Compare each pair separately and write true or false on its own line.'),
 'conditions':('The branch needs to match the meaning of low health.','Inspect the direction of the comparison.','if 3<8\nprint "smaller"\nend if','Keep the branches. Change the condition so it is true when health is below the threshold.'),
 'loops':('A counted loop repeats its body a fixed number of times.','Use repeat with a count and close it with end repeat.','repeat 2 times\nprint "Ready"\nend repeat','Place one print instruction inside the loop; choose the requested repetition count.'),
 'functions':('A function returns the result its caller needs.','Complete the return expression using the parameter.','function triple(n)\nreturn n*3\nend function','Multiply the received value by the factor described in the function name. Keep the test call outside the function.'),
 'tables':('A table groups values under names.','Create table(), then assign a property with a dot.','let pet=table()\nset pet.age=2\nprint pet.age','Use the same property name when storing and reading the score.'),
 'scope':('A local helper can contribute to shared state without lasting after its block.','Use global for total and local for the bonus.','global let coins=2\nif true\nlocal let extra=3\nglobal set coins=coins+extra\nend if','Print the global total after the block ends; do not try to print its expired local bonus.'),
 'then':('An ordinary condition saves whether a branch matched.','THEN DO continues after a successful saved condition.','if 2<3\nlet ready=true\nend if\nthen do\nprint "Next"\nend then do','Use a true ordinary condition first. Put only the requested output in the continuation block.'),
 'was':('Past-action checks describe something that already happened.','Changing a value is different from merely creating it.','let coins=1\nset coins=2\nprint coins was changed','Assign a different value, then ask about that same variable with WAS changed.'),
 'check':('A condition can become a stored Boolean value.','CHECK stores its result in the name after store in.','check if 8>3,store in larger\nprint larger','The starter already stores the comparison. Print its destination variable next.'),
 'debug':('Read the operation that fails before changing the whole program.','The divisor cannot be zero.','let divisor=4\nprint 12/divisor','Choose a nonzero divisor that makes the requested quotient. Keep the print calculation.'),
 'files':('Saving text and reading it back are two different operations.','Use write ... to file, then read file ... store in.','write "Ready" to file "status.txt"\nread file "status.txt",store in status\nprint status','Use the required simple filename for both operations. Print the value that the read instruction stored.'),
 'graphics':('Drawing and playing sound are separate jobs.','Look at the audio section of the explanation.','A music player can work even when no game is open.','Answer with the sound library import name, without punctuation or a full program.'),
 'gui':('A button action triggers an event callback.','The event name describes the user action.','A text box uses text_changed when its contents change.','Use the single event word for pressing a button, without writing a WAS condition.'),
 'games':('Speed describes distance per second.','Multiply speed by elapsed seconds.','At 40 pixels per second for 0.25 seconds, distance is 10 pixels.','Half a second is half of the one-second distance. Enter only the resulting number.'),
 'animation':('A history query reads a recorded fact once.','Do not confuse WAS with an event loop or callback.','Checking whether a message was printed does not print it or wait for it.','Decide whether a history query observes the past or suspends execution. Answer yes or no.'),
 'project':('Keep track of state, then choose a message based on its final value.','Use a repeat loop for the hits and an if condition for the final label.','let energy=50\nrepeat 2 times\nset energy=energy-5\nend repeat\nprint energy','Apply all three hits before printing health. Test the resulting health against the threshold before printing the label.'),
}
