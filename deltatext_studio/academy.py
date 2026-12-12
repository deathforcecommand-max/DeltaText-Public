"""Dedicated local learning workspace, reusing Studio's editor and diagnostics."""
import json,sys,tempfile
from pathlib import Path
from html import escape
from PySide6.QtCore import Qt,QObject,QProcess,QTimer,Signal,QSaveFile,QIODevice,QCoreApplication
from PySide6.QtWidgets import (QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QSplitter,
    QListWidget,QLabel,QPushButton,QTextBrowser,QPlainTextEdit,QTabWidget,QMessageBox)
from .academy_lessons import LESSONS,BY_ID
from .editor import CodeEditor
from .syntax import DeltaHighlighter
from .problems import ProblemsPanel,FixPreview
from .themes import stylesheet
from .dialogs import ROOT


class Progress:
    def __init__(self,path):
        self.path=Path(path);self.records={};self.current=LESSONS[0].id;self.warning=''
        try:
            if self.path.exists():
                if self.path.stat().st_size>1024*1024:raise ValueError('The Academy progress file is too large.')
                data=json.loads(self.path.read_text(encoding='utf-8'))
                self.current=data.get('current') if data.get('current') in BY_ID else self.current
                for key,record in data.get('lessons',{}).items():
                    if key in BY_ID and isinstance(record,dict):
                        self.records[key]={'attempts':max(0,min(1_000_000,int(record.get('attempts',0)))),
                            'completed':record.get('completed') is True,'hint':max(0,min(4,int(record.get('hint',0)))),
                            'source':str(record.get('source','')).encode('utf-8')[:16384].decode('utf-8',errors='ignore'),'mistakes':[str(x)[:32] for x in record.get('mistakes',[])][-12:]}
        except (OSError,ValueError,TypeError,AttributeError):self.warning='Academy progress could not be read. Your project files are unchanged.'
    def record(self,id):return self.records.setdefault(id,{'attempts':0,'completed':False,'hint':0,'source':'','mistakes':[]})
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        target=QSaveFile(str(self.path))
        if not target.open(QIODevice.OpenModeFlag.WriteOnly):raise OSError(target.errorString())
        data=json.dumps({'version':1,'current':self.current,'lessons':self.records},ensure_ascii=False).encode('utf-8')
        if len(data)>1024*1024:raise OSError('Academy progress exceeded its one MiB limit.')
        if target.write(data)!=len(data) or not target.commit():raise OSError(target.errorString())
    def attempt(self,id,source,result):
        record=self.record(id);record['attempts']=min(1_000_000,record['attempts']+1)
        record['source']=source.encode('utf-8')[:16384].decode('utf-8',errors='ignore');record['completed']|=result.get('success') is True
        codes=[item.get('code','unknown') for item in result.get('diagnostics',[])]
        if not result.get('success') and not codes:codes=['behavior']
        record['mistakes']=(record['mistakes']+codes)[-12:]
    def recommendation(self):
        for lesson in LESSONS:
            if self.record(lesson.id)['attempts'] and not self.record(lesson.id)['completed']:return lesson
        return next((lesson for lesson in LESSONS if not self.record(lesson.id)['completed']),LESSONS[-1])
    def reset(self):self.records={};self.current=LESSONS[0].id;self.save()


class ExerciseRunner(QObject):
    result=Signal(dict)
    running=Signal(bool)
    def __init__(self,parent=None):
        super().__init__(parent);self.process=None;self.buffer=bytearray();self.pending=None
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.timeout)
    def start(self,lesson,source):
        self.cancel()
        if len(source.encode('utf-8'))>16384:self.result.emit({'success':False,'message':'Keep your answer below 16 KiB.','diagnostics':[],'output':''});return
        process=QProcess(self);process.exercise_folder=tempfile.TemporaryDirectory(prefix='deltatext-academy-job-')
        self.process=process;self.buffer=bytearray();self.pending=None
        process.readyReadStandardOutput.connect(lambda:self.read(process))
        process.finished.connect(lambda *_:self.finish(process))
        process.errorOccurred.connect(lambda error:self.failed(process,error))
        if getattr(sys,'frozen',False):command,args=sys.executable,['--academy-worker']
        else:command,args=sys.executable,['-u',str(ROOT/'studio_launcher.py'),'--academy-worker']
        process.setProgram(command);process.setArguments(args);process.setWorkingDirectory(process.exercise_folder.name)
        process.started.connect(lambda:process.write((json.dumps({'lesson':lesson,'source':source},ensure_ascii=True)+'\n').encode('utf-8')))
        self.running.emit(True);self.timer.start(8000);process.start()
    def read(self,process):
        if self.process is not process:return
        self.buffer.extend(bytes(process.readAllStandardOutput()))
        if len(self.buffer)>262144:
            self.pending={'success':False,'message':'The exercise returned too much output.','output':'','diagnostics':[]};process.kill()
    def finish(self,process):
        from shiboken6 import isValid
        process.exercise_folder.cleanup()
        if not isValid(process):return
        if self.process is not process:process.deleteLater();return
        self.read(process);self.timer.stop();self.process=None
        try:result=self.pending or json.loads(bytes(self.buffer).decode('utf-8'))
        except (ValueError,UnicodeError):result={'success':False,'output':'','diagnostics':[],
                'message':'The exercise stopped at its CPU or memory limit, or could not start. Try a smaller program.'}
        process.deleteLater();self.running.emit(False);self.result.emit(result)
    def failed(self,process,error):
        if self.process is process and error==QProcess.ProcessError.FailedToStart:
            self.pending={'success':False,'message':'The exercise worker could not start: '+process.errorString(),'output':'','diagnostics':[]};self.finish(process)
    def timeout(self):
        if self.process:
            self.pending={'success':False,'message':'The exercise exceeded eight seconds. Check for a loop that never finishes.','output':'','diagnostics':[]};self.process.kill()
    def cancel(self):
        self.timer.stop()
        if self.process:
            process=self.process;self.process=None
            process.readyReadStandardOutput.disconnect();process.finished.disconnect();process.errorOccurred.disconnect();process.started.disconnect()
            # The cancelled process may outlive a closing Academy window. Detach
            # it from that window and clean it up without callbacks into the UI.
            process.setParent(QCoreApplication.instance())
            def disposed(*_):
                try:process.exercise_folder.cleanup()
                except OSError:pass
                process.deleteLater()
            if process.state()==QProcess.ProcessState.NotRunning:disposed()
            else:process.finished.connect(disposed);process.kill()
        self.running.emit(False)


class AcademyWindow(QMainWindow):
    return_requested=Signal()
    def __init__(self,theme,path,parent=None):
        super().__init__(parent);self.setWindowTitle('DeltaText Academy');self.resize(1200,820)
        self.theme=theme;self.progress=Progress(path);self.lesson=None;self.loading=False;self.last_text='';self.submitted=None;self.solution_revealed=False
        self.runner=ExerciseRunner(self);self.runner.result.connect(self.checked);self.runner.running.connect(self.busy)
        body=QWidget();layout=QVBoxLayout(body);self.setCentralWidget(body)
        navigation=QHBoxLayout()
        self.home_button=QPushButton('Back to Library Hub')
        self.home_button.setAccessibleName('Back to Library Hub')
        self.home_button.setToolTip('Save your lesson progress and return to the Library Hub.')
        self.home_button.clicked.connect(self.return_to_hub)
        navigation.addWidget(self.home_button)
        self.indicator=QLabel();navigation.addWidget(self.indicator,1);layout.addLayout(navigation)
        split=QSplitter();layout.addWidget(split,1);self.directory=QListWidget();split.addWidget(self.directory)
        pane=QWidget();right=QVBoxLayout(pane);split.addWidget(pane);split.setStretchFactor(1,1)
        self.explanation=QTextBrowser();right.addWidget(self.explanation,2)
        self.example=CodeEditor();self.example.setReadOnly(True);self.example.highlighter=DeltaHighlighter(self.example.document(),theme)
        right.addWidget(self.example,1)
        self.editor=CodeEditor();self.editor.highlighter=DeltaHighlighter(self.editor.document(),theme);right.addWidget(self.editor,3)
        self.editor.textChanged.connect(self.edited)
        row=QHBoxLayout();right.addLayout(row)
        self.check_button=QPushButton('Check Answer');self.check_button.clicked.connect(self.check);row.addWidget(self.check_button)
        for index,(title,callback) in enumerate((('Hint',self.hint),('Show Solution',self.solution),('Previous Lesson',lambda:self.step(-1)),('Next Lesson',lambda:self.step(1)),('Recommended Practice',self.recommend),('Reset Progress',self.reset))):
            if index==2:row=QHBoxLayout();right.addLayout(row)
            button=QPushButton(title);button.clicked.connect(callback);row.addWidget(button)
        self.tabs=QTabWidget();right.addWidget(self.tabs,2)
        self.output=QPlainTextEdit();self.output.setReadOnly(True);self.tabs.addTab(self.output,'Output / Hints')
        self.problems=ProblemsPanel(theme);self.problems.navigate.connect(self.editor.go_to_line);self.problems.fix_requested.connect(self.fix)
        self.tabs.addTab(self.problems,'Problems');self.directory.currentRowChanged.connect(self.select)
        for lesson in LESSONS:self.directory.addItem(lesson.title)
        self.apply_theme(theme);self.directory.setCurrentRow(next(i for i,x in enumerate(LESSONS) if x.id==self.progress.current))
        if self.progress.warning:self.statusBar().showMessage(self.progress.warning)
    def save(self):
        try:self.progress.save()
        except OSError as error:self.statusBar().showMessage('Progress could not be saved: '+str(error))
    def remember(self):
        if self.lesson:self.progress.record(self.lesson.id)['source']=self.editor.toPlainText().encode('utf-8')[:16384].decode('utf-8',errors='ignore')
    def apply_theme(self,theme):
        self.theme=theme;self.setStyleSheet(stylesheet(theme))
        self.problems.theme=theme;self.problems.render()
        for editor in (self.editor,self.example):
            editor.theme=theme;editor.gutter_color=theme.colors['sidebar'];editor.number_color=theme.colors['comment'];editor.current_line_color=theme.colors['sidebar']
            editor.highlighter.set_theme(theme);editor.mark_lines();editor.gutter.update()
    def select(self,index):
        if not 0<=index<len(LESSONS):return
        self.runner.cancel();self.remember();self.loading=True;self.lesson=LESSONS[index];self.solution_revealed=False
        lesson=self.lesson;record=self.progress.record(lesson.id);self.progress.current=lesson.id
        self.editor.setPlainText(record['source'] or lesson.starter);self.example.setPlainText(lesson.example)
        self.explanation.setHtml('<h2>'+escape(lesson.title)+'</h2><p>'+escape(lesson.difficulty+' · '+lesson.kind+' · '+lesson.status)+'</p><p><b>Goal:</b> '+escape(lesson.objective)+'</p><p>'+escape(lesson.explanation)+'</p><p><b>Challenge:</b> '+escape(lesson.challenge)+'</p><p><b>Expected behavior:</b> '+escape(' / '.join(lesson.expected) if lesson.expected else 'Answer the question above.')+'</p><p>The read-only example below is separate from your answer editor.</p>')
        self.last_text=self.editor.toPlainText()
        self.output.clear();self.problems.set_items([]);self.editor.diagnostics=[];self.editor.mark_lines();self.loading=False;self.update_progress();self.save()
    def update_progress(self):
        completed=sum(self.progress.record(x.id)['completed'] for x in LESSONS);record=self.progress.record(self.lesson.id)
        self.indicator.setText(f'{completed}/{len(LESSONS)} lessons completed · {round(100*completed/len(LESSONS))}% · Current course: {self.lesson.title} · Attempts: {record["attempts"]} · Hint: {record["hint"]}/4')
        for index,lesson in enumerate(LESSONS):self.directory.item(index).setText(('✓ ' if self.progress.record(lesson.id)['completed'] else '')+lesson.title)
    def busy(self,running):self.check_button.setEnabled(not running)
    def edited(self):
        if self.loading:return
        source=self.editor.toPlainText()
        if source==self.last_text:return # Syntax-format changes also emit textChanged.
        self.last_text=source
        # Results belong to the exact submitted text; editing cancels stale work.
        self.runner.cancel();self.remember()
    def check(self):
        self.submitted=(self.lesson.id,self.editor.toPlainText());self.output.setPlainText('Checking in the restricted exercise process…')
        self.runner.start(*self.submitted)
    def checked(self,result):
        if not self.submitted or self.submitted!=(self.lesson.id,self.editor.toPlainText()):return
        self.progress.attempt(*self.submitted,result);self.output.setPlainText(result.get('message','')+'\n\n'+result.get('output',''))
        items=result.get('diagnostics',[]);self.problems.set_items(items);self.editor.diagnostics=items;self.editor.mark_lines()
        self.tabs.setCurrentIndex(1 if items else 0);self.update_progress();self.save()
    def hint(self):
        record=self.progress.record(self.lesson.id);record['hint']=min(4,record['hint']+1)
        self.output.setPlainText(f'Hint {record["hint"]}/4\n\n'+self.lesson.hints[record['hint']-1]);self.tabs.setCurrentIndex(0);self.update_progress();self.save()
    def solution(self):
        self.solution_revealed=True
        self.output.setPlainText('Requested solution (your answer is unchanged):\n\n'+self.lesson.solution);self.tabs.setCurrentIndex(0)
    def step(self,offset):self.directory.setCurrentRow(max(0,min(len(LESSONS)-1,self.directory.currentRow()+offset)))
    def recommend(self):self.directory.setCurrentRow(LESSONS.index(self.progress.recommendation()))
    def reset(self):
        if QMessageBox.question(self,'Reset Academy progress','Reset only Academy attempts, completions and saved exercise answers? Your projects and settings are unchanged.')==QMessageBox.StandardButton.Yes:
            self.runner.cancel();self.lesson=None;self.progress.reset();self.select(0);self.directory.setCurrentRow(0)
    def fix(self,fix):
        preview=FixPreview(self.editor.toPlainText(),fix,self.theme,self)
        if preview.exec():
            cursor=self.editor.textCursor();cursor.beginEditBlock();cursor.select(cursor.SelectionType.Document);cursor.insertText(preview.repaired);cursor.endEditBlock()
    def current_editor(self):return self.editor
    @property
    def last_error(self):return {'text':self.output.toPlainText()[:1200]}
    def closeEvent(self,event):
        self.runner.cancel();self.remember();self.save();event.accept()
    def return_to_hub(self):
        if self.close():self.return_requested.emit()
