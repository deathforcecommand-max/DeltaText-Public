"""Exercise exported EXEs in an isolated folder with no Python on PATH."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from deltatext.bundler import build_program


def verify(template, report=None):
    checks = []
    ignored = {'PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH'}
    environment = {k:v for k,v in os.environ.items() if k.upper() not in ignored and not k.startswith('_PYI')}
    environment['PATH'] = str(Path(os.environ.get('SystemRoot','C:/Windows')) / 'System32')
    with tempfile.TemporaryDirectory(prefix='DeltaText exported programs ') as folder, tempfile.TemporaryDirectory() as cwd:
        root = Path(folder)
        def execute(name, source, expected, *, input_text='', code=0, steps=100_000):
            executable = root / (name + '.exe')
            build_program(source, executable, filename='shared-program.dt', base_directory=root, template=template, max_steps=steps)
            result = subprocess.run([str(executable),'--no-pause'], input=input_text, encoding='utf-8',
                                    capture_output=True, timeout=20, cwd=cwd, env=environment)
            assert result.returncode == code, (name, result.returncode, result.stderr)
            assert expected in (result.stdout if code == 0 else result.stderr), (name, result.stdout, result.stderr)
            assert 'Traceback' not in result.stderr
            checks.append(name)
        execute('Mixed syntax and Unicode café', 'plet limit = 2. set n to 0. repeat limit times. set n = n plus 1. end repeat. if n = 2. print("Ready café", n). end if.', 'Ready café 2')
        execute('Interactive input', 'ask "Name?", store in name. print("Hello",name).', 'Hello José', input_text='José\n')
        execute('Optional terminators', 'create table named soldier\nset soldier.health=100\nfunction damage(h,n)\nreturn h-n\nend function\nif soldier.health==100\nprint damage(soldier.health,25)\nend if', '75')
        execute('Optional console input', 'let name=input("Name?")\nprint "Hello",name', 'Hello José',input_text='José\n')
        execute('Scopes history THEN CHECK', 'global let Health=100\nfunction heal()\nglobal set Health=75\nend function\ncall heal()\nif true then\nlocal let Health=50\nprint Health\nend if\nthen do\nprint "medic"\nend then do\ncheck if Health was changed and heal was called and Health was created,store in result\nthen if "medic" was printed\nprint result,Health\nend then if', '50\nmedic\ntrue 75')
        execute('Scoped permanent protection', 'global plet fixed=1. if true. local let fixed=2. global set fixed=3. end if.', 'DT2002',code=1)
        execute('WHEN alias and saved result', 'when false then\nprint "skip"\nelse when true\nprint "when matched"\nend when\nthen do\nprint "continued"\nend then do', 'when matched\ncontinued')
        execute('Optional multiline math and comments', 'let total=(\n12.50+ #! comment\n2.50\n)\nfor each n in [1,2]\nset total=total+n\nend for\nprint total. print "Done"', '18\nDone')
        execute('Functions tables and input expression', 'function twice(n). return n*2. end function. create table named hero. set hero.health=twice(integer(input("Health?"))). print hero.health, length([1,2]), 2**3.', '84 2 8',input_text='42\n')
        execute('Managed files and recoverable errors', 'with open "managed.txt" for writing as file. write "ready" to file. end with. try. print 1/0. catch problem. print problem.code. end try.', 'DT2003')
        assert (root/'managed.txt').read_text()=='ready'
        support=root/'support'; support.mkdir()
        helper=support/'helper.dt'; helper.write_text('import math\nfunction answer(n)\nreturn math.max(n,42)\nend function')
        executable=root/'Embedded modules.exe'
        build_program('import "support/helper.dt" as h. print h.answer(1).',executable,template=template,base_directory=root)
        helper.unlink()
        result=subprocess.run([str(executable),'--no-pause'],capture_output=True,encoding='utf-8',timeout=20,cwd=cwd,env=environment)
        assert result.returncode==0 and '42' in result.stdout,(result.stdout,result.stderr)
        checks.append('Embedded modules without source files')
        execute('Game graphics and timer', 'import game2d. call game2d.window("Exported game test",100,100). let p=game2d.entity("p",10,10,20,20). function update(dt). call game2d.move(p,dt,0). end function. call game2d.on("update",update). call game2d.rect(40,40,20,20,"red"). call game2d.run(3). print "Game complete".', 'Game complete')
        execute('Shared Graphics', 'import graphics. import game2d. call graphics.window("Graphics",100,100). let box=graphics.entity("box",0,0,10,10). call game2d.move(box,5,0). call graphics.run(2). print box.x.', '5')
        execute('Game scenes and motion', 'import game2d. call game2d.window("Scenes",100,100). call game2d.scene("second"). call game2d.change_scene("second"). let box=game2d.entity("box",0,0,10,10). call game2d.velocity(box,20,0). call game2d.run(2). print game2d.scene_name().', 'second')
        execute('GUI callbacks and cleanup', 'import gui. let window=gui.window("main","GUI",200,100). let button=gui.button("go","Go",0,0,100,30). let count=0. function clicked(). set count=count+1. end function. call gui.on(button,"click",clicked). call gui.click(button). call gui.run(0.05). call gui.close(). print count.', '1')
        execute('Animation and history', 'import graphics. import animation. call graphics.window("Animation",100,100). let box=graphics.entity("box",0,0,10,10). let move=animation.make("move",box,"x",0.03). call animation.keyframe(move,0.03,50). call animation.start(move). call animation.run(). print move was completed,box.x. call graphics.close().', 'true 50')
        execute('Audio independent initialization', 'import audio. call audio.master(0.2). call audio.mute(). call audio.close(). print "Audio ready".', 'Audio ready')
        execute('MAKE tables files history','make table named soldier\nset soldier.health=100\nmake file named "made.txt"\nthen if soldier was created\nprint soldier.health\nend then if','100')
        execute('MAKE library constructor','import gui\nmake window named app using gui.window("main","MAKE",100,100)\nmake button named button using gui.button("go","Go",0,0,80,30)\nprint button.text\ncall gui.close()','Go')
        execute('Condition choices','let calls=0. function answer(). set calls=calls+1. return "no". end function. check if answer() is "yes","no",store in accepted. if accepted and "NO" is "no" or "NO". check if "a" is "a" or "b" and false,store in precedence. print accepted,calls,precedence. end if.','true 1 true')
        execute('OPEN inside THEN DO','if true. end if. then do. try. open file "missing-open-target.txt". catch problem. print "Missing file handled". end try. end then do.','Missing file handled')
        import wave
        with wave.open(str(root/'tone.wav'),'wb') as sound:
            sound.setnchannels(1);sound.setsampwidth(2);sound.setframerate(8000);sound.writeframes(b'\0\0'*8000)
        execute('Audio native playback and pause', 'import audio. let tone=audio.sound("tone.wav"). call audio.volume(tone,0). call audio.play(tone). call audio.run(0.3). call audio.pause(tone). print tone was played,tone was paused. call audio.resume(tone). call audio.stop(tone). call audio.unload(tone).', 'true true')
        execute('Files beside executable', 'write "café" to file "data.txt". append "!" to file "data.txt". read file "data.txt", store in data. print(data).', 'café!')
        assert (root/'data.txt').read_text(encoding='utf-8') == 'café!'
        assert not (Path(cwd)/'data.txt').exists()
        execute('Runtime diagnostics', 'print 1 divide 0.', 'DT2003', code=1)
        execute('Missing input', 'ask "Name?", store in name.', 'DT2005', code=1)
        execute('Missing data file', 'read file "missing-data.txt", store in data.', 'DT3001', code=1)
        execute('Permanent protection', 'pset fixed = 1. set fixed = 2.', 'DT2002', code=1)
        execute('Bounded infinite loop', 'while true. end while.', 'DT4001', steps=20, code=1)
        # Renaming/moving the single EXE must preserve the program and its path rules.
        moved = root/'Renamed application.exe'
        (root/'Mixed syntax and Unicode café.exe').rename(moved)
        result = subprocess.run([str(moved),'--no-pause'], capture_output=True, encoding='utf-8', timeout=20, env=environment, cwd=cwd)
        assert result.returncode == 0 and 'Ready café 2' in result.stdout
        checks.append('Renamed executable')
        result = subprocess.run([str(moved),'--licenses','--no-pause'],capture_output=True,
                                encoding='utf-8',timeout=20,env=environment,cwd=cwd)
        assert result.returncode == 0 and 'PyInstaller' in result.stdout and 'PYTHON' in result.stdout.upper()
        checks.append('Bundled third-party notices')
        assert 'Qt' in result.stdout
    data = {'success':True, 'checks':checks}
    if report:
        Path(report).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('Exported programs passed ' + str(len(checks)) + ' isolated checks.')
    return data


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('template',type=Path)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    verify(args.template,args.report)
