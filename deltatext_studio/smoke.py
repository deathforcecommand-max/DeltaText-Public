"""Bounded end-to-end checks for both source and frozen Windows builds."""

import json
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QProcess, QProcessEnvironment, QTimer, Qt
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import QApplication

from .dialogs import GuideDialog
from .themes import default_theme


DEMO = """#! D.F.U / Command readiness check
pset maximumhealth = 100.
plet faction to "Death Force".
set health = 100.
let stamina to 75.

print("D.F COMMAND / SYSTEM ONLINE").
if health = maximumhealth and (stamina is greater than 50).
    print(faction, text unit ready. end text).
else.
    print text Stand by for recovery. end text.
end if.

repeat 3 times.
    print text Sector scan complete. end text.
end repeat.
"""




class StudioSmokeTest(QObject):
    def __init__(self, application, window, report):
        super().__init__(window)
        self.application, self.window, self.report = application, window, Path(report)
        self.folder = tempfile.TemporaryDirectory()
        self.events, self.checks = [], []
        self.index = -1
        self.ended = False
        self.export_process = None
        self.steps = [
            ('OPEN validation','if true. end if. then do. try. open file "missing-open-target.txt". catch problem. print "Missing file handled". end try. end then do.','Missing file handled'),
            ('condition choices','let answer="NO"\ncheck if lower(answer) is "yes", "no",store in accepted\ncheck if "yes" is "yes" or "y" and false,store in priority\nwhen accepted and priority and lower(answer) is "yes" or "no"\nprint "Choices ready"\nend when','Choices ready'),
            ('MAKE creation','make table named soldier\nset soldier.health=100\nthen if soldier was created\nprint soldier.health\nend then if\nmake file named "make-check.txt"','100'),
            ('MAKE debugger','import gui\nmake window named win using gui.window("main","MAKE",100,100)\nmake button named button using gui.button("go","Go",0,0,80,30)\nif button.text is "Stop", "Go"\nprint button.text\nend if\ncall gui.close()','Go'),
            ("interpreter", 'set n = 0. plet count to 3. repeat count times. let n = n plus 1. end repeat. if n = 3 and (n != 0). if count is 3. print("Ready", n). end if. end if.', "Ready 3"),
            ("input", "ask text Your name? end text, store in name. print text Hello end text, name.", "Hello Marcus"),
            ('input expression', 'function name(). return input("Name?"). end function. print name().', 'Marcus'),
            ('expanded language', 'import math. create table named hero. set hero.health=math.max(0,100-25). function twice(n). return n*2. end function. for each n in [1,2]. if n is 1. continue. end if. print twice(n),hero.health. end for.', '4 75'),
            ('scopes history THEN CHECK', 'global let Health=100. function heal(). global set Health=75. end function. call heal(). when true then. local let Health=50. end when. then do. print "medic". end then do. check if Health was changed and heal was called and Health was created,store in result. then if "medic" was printed. print result,Health. end then if.', 'true 75'),
            ('optional terminators', 'create table named soldier\nset soldier.health=100\nfunction add(a,b)\nreturn (\na+b\n)\nend function\nfor each n in [1,2]\nset soldier.health=soldier.health+n\nend for\nif soldier.health==103\nprint "Optional",add(1.25,2.75)\nend if', 'Optional 4'),
            ('source modules', 'import "helper.dt" as h. print h.answer().', '42'),
            ('game2d', 'import game2d. call game2d.window("Studio game test",160,100). let p=game2d.entity("p",10,10,20,20). call game2d.text("DFU",50,50). call game2d.run(3). print "Rendered".', 'Rendered'),
            ('shared Graphics', 'import graphics. import game2d. call graphics.window("Shared",160,100). let box=graphics.entity("box",10,10,20,20). call game2d.move(box,5,0). call graphics.run(2). print box.x.', '15'),
            ('GUI controls', 'import gui. let window=gui.window("main","GUI",200,100). let label=gui.label("label","Ready",0,0,100,30). let button=gui.button("go","Go",0,40,100,30). function clicked(). set label.text="Clicked". end function. call gui.on(button,"click",clicked). call gui.click(button). call gui.run(0.05). print label.text. call gui.close().', 'Clicked'),
            ('Animation timeline', 'import graphics. import animation. call graphics.window("Animation",160,100). let box=graphics.entity("box",0,0,10,10). let move=animation.make("move",box,"x",0.04). call animation.keyframe(move,0.04,100). let line=animation.timeline("line"). call animation.add(line,move). call animation.start(line). call animation.run(). check if line was completed,store in done. print done,box.x. call graphics.close().', 'true 100'),
            ('bundled Audio example', '', 'Audio demo finished'),
            ('stop game', 'import game2d. call game2d.window("Studio stop game test",100,100). call game2d.run().', None),
            ("files", "write text original end text to file text data.txt end text. append text +new end text to file text data.txt end text. read file text data.txt end text, store in value. print value.", "original+new"),
            ("debugger", 'plet limit = 2.\nset count = 0.\nrepeat limit times.\nset count = count plus 1.\nend repeat.\nif true.\nlocal let count=99.\nprint count.\nend if.\nthen do.\ncheck if count was changed,store in result.\nprint result,count.\nend then do.\nprint count.', '2'),
            ("error", "#! expected missing block\nif true.", None),
            ('comparison diagnostics', 'let Health = 100.\nif Health is less than = 100.\nend if.', None),
            ('extra clause diagnostics', 'let answer="no".\nif answer is text no end text, store in answer.\nend if.', None),
            ('build executable', 'ask "Name?", store in name. print("Shared", name).', 'Shared Marcus'),
            ("stop", "while true. end while.", None),
            ("preview", DEMO, "D.F COMMAND / SYSTEM ONLINE"),
        ]
        window.runner.event_received.connect(self.on_program_event)
        window.runner.finished.connect(self.finished)

    def start(self):
        QTimer.singleShot(0, self.prepare)
        QTimer.singleShot(90_000, lambda: self.finish(False, "The smoke test timed out.") if not self.ended else None)

    def prepare(self):
        try:
            for name in ("Library Hub", "DeltaText Academy", "Development libraries", "Development report", "Beginner's guide", "Keyword reference", "Language specification", "Studio guide", 'Build and share programs','Language expansion','2D game guide','Optional periods','Scopes and history'):
                guide = GuideDialog(name, self.window)
                assert "Guide unavailable" not in guide.browser.toPlainText(), name
                assert len(guide.browser.toPlainText()) > 1000, name
                guide.deleteLater()
            self.checks.append({"name": "bundled documentation", "passed": True})
            from .academy import AcademyWindow
            from PySide6.QtCore import QEventLoop
            academy=AcademyWindow(self.window.theme,Path(self.folder.name)/'academy-progress.json')
            loop=QEventLoop();results=[]
            academy.runner.result.connect(lambda result:(results.append(result),loop.quit()))
            deadline=QTimer();deadline.setSingleShot(True);deadline.timeout.connect(loop.quit)
            academy.editor.setPlainText('print "Hello"');academy.check();deadline.start(12_000);loop.exec();deadline.stop()
            assert results and results[0]['success'],results
            assert academy.progress.record('intro')['completed']
            academy.hint();assert not academy.solution_revealed
            academy.close();academy.deleteLater()
            self.checks.append({'name':'Academy guarded worker','passed':True})
            (Path(self.folder.name)/'helper.dt').write_text('function answer(). return 42. end function.')
            (Path(self.folder.name)/'notes.txt').write_text('Explorer filter fixture')
            editor = self.window.current_editor()
            editor.options['auto_keywords'] = False
            QApplication.sendEvent(editor, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_ParenLeft,
                                                     Qt.KeyboardModifier.NoModifier, '('))
            assert editor.toPlainText() == '()'
            editor.undo()
            assert editor.toPlainText() == ''
            editor.setPlainText('let health = 100.\nprint he')
            editor.moveCursor(QTextCursor.MoveOperation.End)
            editor.show_completions(True)
            label = next(label for label in editor.completion_items if label.startswith('health '))
            editor.insert_completion(label)
            editor.completer.popup().hide()
            assert editor.toPlainText().endswith('print health')
            from deltatext.diagnostics import analyze, apply_fix
            source = 'pritn("Ready").'
            editor.setPlainText(source)
            issue = analyze(source)[0]
            self.window.apply_repair(editor, apply_fix(source, issue['fixes'][0]))
            assert editor.toPlainText() == 'print("Ready").'
            editor.undo()
            assert editor.toPlainText() == source
            self.checks.append({'name': 'editor intelligence', 'passed': True})
            editor.setPlainText('was')
            editor.highlighter.refresh()
            formats=editor.document().firstBlock().layout().formats()
            assert any(item.start==0 and item.length==3 and
                       item.format.foreground().color().name()==self.window.theme.colors['operator'].lower()
                       for item in formats), 'Standalone WAS must appear orange in the editor.'
            editor.setPlainText('when')
            editor.highlighter.refresh()
            assert any(item.start==0 and item.length==4 and
                       item.format.foreground().color().name()==self.window.theme.colors['control'].lower()
                       for item in editor.document().firstBlock().layout().formats()), 'WHEN must appear red.'
            self.check_clipboard()
            self.window.set_project(self.folder.name)
            assert [self.window.bottom_tabs.tabText(i) for i in range(3)] == ["Output", "Problems", "Debugger"]
            assert not hasattr(self.window, "ai_panel")
            import importlib.util
            assert importlib.util.find_spec("deltatext_ai") is None
            self.checks.append({"name": "public edition", "passed": True})
            QTimer.singleShot(25, self.next_step)
        except Exception as error:
            self.finish(False, str(error))

    def check_clipboard(self):
        from PySide6.QtCore import QMimeData
        clipboard=QApplication.clipboard()
        previous=QMimeData()
        current=clipboard.mimeData()
        if current is not None:
            for kind in current.formats():previous.setData(kind,current.data(kind))
        try:
            self.window.console.setPlainText('Output Δ\nHealth: 100')
            self.window.copy_output_button.click()
            assert clipboard.text()=='Output Δ\nHealth: 100'
            self.window.problems.details.setPlainText('Diagnostic clipboard check')
            self.window.problems.copy_button.click()
            assert clipboard.text()=='Diagnostic clipboard check'
            self.checks.append({'name':'clipboard','passed':True})
        finally:
            self.window.problems.details.clear()
            if QApplication.platformName()=='offscreen':
                # Offscreen has no desktop clipboard. Keeping a custom MIME
                # object there crashes Qt's platform teardown on Windows.
                clipboard.clear()
            else:clipboard.setMimeData(previous)


    def next_step(self):
        try:
            self.index += 1
            if self.index == len(self.steps):
                self.finish(True)
                return
            name, source, _ = self.steps[self.index]
            self.events.clear()
            editor = self.window.current_editor()
            if name=='bundled Audio example':
                from .dialogs import ROOT
                self.window.open_example(ROOT/'examples/development/audio.dt')
                editor=self.window.current_editor()
                editor.setPlainText(editor.toPlainText().replace('call audio.volume(tone,0.2).','call audio.volume(tone,0).'))
            else:
                editor.setPlainText(source)
                assert self.window.save_editor(editor, path=Path(self.folder.name) / "smoke.dt")
            self.window.max_steps = 1_000_000_000 if name == "stop" else 100_000
            if name == "preview":
                self.window.console.clear()
                self.window.theme = default_theme()
                self.window.apply_theme()
            editor.breakpoints = {4,8,12} if name == 'debugger' else {2} if name=='MAKE debugger' else set()
            if name == 'build executable':
                assert self.window.build_current(Path(self.folder.name)/'Shared program.exe')
            elif name in ('debugger','MAKE debugger'):
                self.window.debug_action.trigger()
            else:
                self.window.run_action.trigger()
            if name in ("stop",'stop game'):
                QTimer.singleShot(350, self.window.stop_action.trigger)
        except Exception as error:
            self.finish(False, str(error))

    def on_program_event(self, event):
        self.events.append(event)
        if event.get("kind") == "input":
            self.window.input_entry.setText("Marcus")
            self.window.send_button.click()
        elif event.get('kind') == 'paused':
            pauses = [item for item in self.events if item.get('kind') == 'paused']
            if len(pauses) == 1:
                self.window.step_action.trigger()
            else:
                self.window.resume_action.trigger()

    def finished(self, _code):
        if self.ended:
            return
        try:
            name, source, expected = self.steps[self.index]
            if name == 'interpreter':
                model = self.window.project_filter
                def names():
                    parent = self.window.explorer.rootIndex()
                    return {model.index(row,0,parent).data() for row in range(model.rowCount(parent))}
                assert 'helper.dt' in names() and 'notes.txt' not in names(), names()
                helper = model.mapFromSource(self.window.file_model.index(str(Path(self.folder.name)/'helper.dt')))
                self.window.hide_explorer_item(helper)
                assert 'helper.dt' not in names()
                assert (Path(self.folder.name)/'helper.dt').is_file()
                self.window.restore_files_action.trigger()
                assert 'helper.dt' in names()
                self.checks.append({'name':'explorer filters','passed':True})
            if name == 'build executable':
                assert self.window.last_build and self.window.build_action.isEnabled()
                assert (Path(self.folder.name)/'smoke.dt').read_text(encoding='utf-8') == source
                self.export_process = QProcess(self)
                environment = QProcessEnvironment.systemEnvironment()
                for key in list(environment.keys()):
                    if key.startswith('_PYI') or key.upper() in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV'):
                        environment.remove(key)
                environment.insert('PYINSTALLER_RESET_ENVIRONMENT','1')
                self.export_process.setProcessEnvironment(environment)
                self.export_process.started.connect(self.feed_export)
                self.export_process.finished.connect(self.export_finished)
                self.export_process.start(self.window.last_build['path'], ['--no-pause'])
                return
            if name in ("stop",'stop game'):
                assert any(event.get("text") == "Program stopped." for event in self.events)
            elif name == "error":
                assert self.window.last_error["line"] == 2
                self.window.error_button.click()
                assert self.window.current_editor().textCursor().blockNumber() == 1
            elif name == 'comparison diagnostics':
                issue = self.window.problems.items[0]
                assert (issue['code'], issue['line'], issue['column']) == ('DT1008', 2, 24)
                assert len(issue['examples']) == 2 and not issue['fixes']
                self.window.problems.tree.setCurrentItem(self.window.problems.tree.topLevelItem(0))
                assert 'is less than or equal to 100' in self.window.problems.details.toPlainText()
            elif name == 'extra clause diagnostics':
                issue = self.window.problems.items[0]
                assert issue['code']=='DT1016' and issue['line']==2
                assert len(issue['fixes'])==1
                assert issue['example']=='if answer is text no end text.'
                self.window.problems.tree.setCurrentItem(self.window.problems.tree.topLevelItem(0))
                assert self.window.problems.apply.isEnabled()
                assert ', store in answer' in [selection.cursor.selectedText() for selection in self.window.run_editor.extraSelections()]
                assert self.window.run_editor.toPlainText()==source
            else:
                assert any(event.get("kind") == "done" and event.get("success") for event in self.events)
                assert any(event.get("text") == expected for event in self.events), expected
            assert self.window.run_action.isEnabled() and not self.window.stop_action.isEnabled()
            if name=='bundled Audio example':
                assert self.window.documents[self.window.run_editor].path is None
            else:
                assert (Path(self.folder.name) / "smoke.dt").read_text(encoding="utf-8") == source
            if name == "files":
                assert (Path(self.folder.name) / "data.txt").read_text() == "original+new"
            if name == 'debugger':
                pauses = [event for event in self.events if event.get('kind') == 'paused']
                assert len(pauses) >= 3
                assert any(event['reason'] == 'breakpoint' for event in pauses)
                assert any(variable['name'] == 'limit' and variable['permanent']
                           for event in pauses for variable in event['variables'])
                local=next(event for event in pauses if event['line']==8)
                assert [value['value'] for value in local['variables'] if value['name']=='count']==['99','2']
                continued=next(event for event in pauses if event['line']==12)
                assert continued['previous_condition'] is True
                assert any(value['changed'] for value in continued['history'])
            if name=='bundled Audio example':
                editor=self.window.run_editor
                editor.document().setModified(False)
                self.window.close_tab(self.window.tabs.indexOf(editor))
            self.checks.append({"name": name, "passed": True})
            QTimer.singleShot(150, self.next_step)
        except Exception as error:
            self.finish(False, f"{self.steps[self.index][0]}: {error}")

    def finish(self, success, message=""):
        if self.ended:
            return
        self.ended = True
        if self.export_process and self.export_process.state() != QProcess.ProcessState.NotRunning:
            self.export_process.kill()
            self.export_process.waitForFinished(2000)
        self.report.parent.mkdir(parents=True, exist_ok=True)
        self.window.grab().save(str(self.report.with_suffix(".png")))
        self.report.write_text(json.dumps({"success": success, "message": message, "checks": self.checks}, indent=2), encoding="utf-8")
        self.window.runner.shutdown()
        for editor in self.window.documents:
            editor.document().setModified(False)
        self.window.close()
        self.folder.cleanup()
        self.application.exit(0 if success else 1)

    def feed_export(self):
        self.export_process.write(b'Marcus\n')
        self.export_process.closeWriteChannel()

    def export_finished(self, code, _status):
        output = bytes(self.export_process.readAllStandardOutput()).decode('utf-8',errors='replace')
        error = bytes(self.export_process.readAllStandardError()).decode('utf-8',errors='replace')
        if code != 0 or 'Shared Marcus' not in output:
            self.finish(False, f'Exported program failed: {code}; {output}; {error}')
            return
        self.checks.append({'name':'build executable','passed':True})
        QTimer.singleShot(150,self.next_step)
