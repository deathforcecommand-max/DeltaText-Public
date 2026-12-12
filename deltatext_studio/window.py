"""Native desktop layout. Features are added here through tested stages."""

from pathlib import Path
import sys

from PySide6.QtCore import QDir, Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QLabel, QMainWindow, QPlainTextEdit, QSplitter,
                               QTabWidget, QToolBar, QTreeView, QWidget, QVBoxLayout,
                               QFileDialog, QFileSystemModel, QMessageBox, QHBoxLayout,
                               QLineEdit, QPushButton, QDialog, QDialogButtonBox, QApplication,
                               QTreeWidget, QTreeWidgetItem, QMenu)

from .documents import DocumentError, ExternalChange, SourceDocument, diagnostics_for_display
from .dialogs import FindDialog, GuideDialog, PreferencesDialog, ROOT
from .editor import CodeEditor, python_position
from .execution import ProgramRunner
from .settings import SettingsStore
from .syntax import DeltaHighlighter
from .theme_dialog import ThemeDialog
from .themes import stylesheet
from .live import LiveChecker
from .problems import FixPreview, ProblemsPanel
from .reporting import DiagnosticLog
from .explorer import ProjectFilter, path_key
from .editing import TextEditActions, copy_all_text
from .projects import Project
from deltatext.catalog import REGISTRY, documentation_for, examples_for


class StudioWindow(QMainWindow):
    home_requested = Signal()
    project_opened = Signal(object)
    environment_changed = Signal(dict)

    def __init__(self, settings_path=None):
        super().__init__()
        self.setWindowTitle("DeltaText Studio  /  D.F Command")
        self.resize(1280, 840)
        self.setMinimumSize(850, 560)
        self.settings_store = SettingsStore(settings_path)
        self.preferences, self.theme, self.settings_warning = self.settings_store.load()
        self.setStyleSheet(stylesheet(self.theme))
        self.documents = {}
        self.project_directory = Path.cwd()
        self.project_config = Project(self.project_directory)
        self.navigation_guards = []  # Future conversation/tool owners can veto navigation.
        self.protect_sources = self.preferences["protect_sources"]
        self.max_steps = self.preferences["max_steps"]
        self.run_editor = None
        self.last_error = None
        self.find_dialog = None
        self.guide_dialogs = []
        self.diagnostic_log = DiagnosticLog()
        self.diagnostic_log.record('studio_started')
        self.analysis_sources = {}
        self.problems_editor = None
        self.problems_source = ''
        self.debugging = False
        self.debug_paused = False
        self.building = False
        self.last_build = None
        toolbar = QToolBar("Main toolbar", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        brand = QLabel("  Δ  DELTATEXT STUDIO   ")
        self.brand = brand
        brand.setStyleSheet("color: #80FF36; font-weight: 700; font-size: 16px;")
        toolbar.addWidget(brand)
        self.new_action = QAction("New", self)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_action.triggered.connect(self.new_document)
        toolbar.addAction(self.new_action)
        self.toolbar = toolbar
        file_menu = self.menuBar().addMenu("File")
        self.home_action = QAction('Home / Library Hub', self)
        self.home_action.triggered.connect(self.home_requested.emit)
        toolbar.addAction(self.home_action)
        file_menu.addAction(self.home_action)
        self.libraries_action = QAction('Project Libraries…', self)
        self.libraries_action.triggered.connect(self.manage_libraries)
        file_menu.addAction(self.libraries_action)
        self.environment_label = QLabel('General  ')
        toolbar.addWidget(self.environment_label)
        file_menu.addAction(self.new_action)
        for title, shortcut, callback, on_toolbar in (
            ("Open…", QKeySequence.StandardKey.Open, self.choose_open, True),
            ("Save", QKeySequence.StandardKey.Save, self.save_current, True),
            ("Save As…", QKeySequence.StandardKey.SaveAs, self.save_as_current, False),
            ("Open Project Folder…", "Ctrl+Shift+O", self.choose_project, True),
            ("Close Tab", QKeySequence.StandardKey.Close, self.close_current_tab, False),
        ):
            action = QAction(title, self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            file_menu.addAction(action)
            if on_toolbar:
                toolbar.addAction(action)
        toolbar.addSeparator()
        self.run_action = QAction("▶  Run", self)
        self.run_action.setShortcut("F5")
        self.run_action.triggered.connect(self.run_current)
        self.stop_action = QAction("■  Stop", self)
        self.stop_action.setShortcut("Shift+F5")
        self.stop_action.setEnabled(False)
        self.stop_action.triggered.connect(lambda: self.runner.stop())
        self.check_action = QAction("Check Syntax", self)
        self.check_action.setShortcut("F6")
        self.check_action.triggered.connect(lambda: self.run_current(check=True))
        for action in (self.run_action, self.stop_action, self.check_action):
            toolbar.addAction(action)
        run_menu = self.menuBar().addMenu("Run")
        run_menu.addActions([self.run_action, self.stop_action, self.check_action])
        self.build_action = QAction('Build Executable…', self)
        self.build_action.setShortcut('Ctrl+Shift+B')
        self.build_action.triggered.connect(self.choose_build)
        file_menu.addAction(self.build_action)
        run_menu.addAction(self.build_action)
        toolbar.addAction(self.build_action)
        self.debug_action = QAction('Debug', self)
        self.debug_action.setShortcut('F9')
        self.debug_action.triggered.connect(lambda: self.run_current(debug=True))
        self.pause_action = QAction('Pause', self)
        self.pause_action.triggered.connect(lambda: self.runner.debug_command('pause'))
        self.resume_action = QAction('Resume', self)
        self.resume_action.triggered.connect(lambda: self.runner.debug_command('resume'))
        self.step_action = QAction('Step', self)
        self.step_action.setShortcut('F10')
        self.step_action.triggered.connect(lambda: self.runner.debug_command('step'))
        for action in (self.debug_action, self.pause_action, self.resume_action, self.step_action):
            run_menu.addAction(action)
        self.pause_action.setEnabled(False)
        self.resume_action.setEnabled(False)
        self.step_action.setEnabled(False)
        view_menu = self.menuBar().addMenu("View")
        self.restore_files_action = QAction('Restore Hidden Items in This Project', self)
        self.restore_files_action.triggered.connect(self.restore_hidden_files)
        view_menu.addAction(self.restore_files_action)
        theme_action = QAction("Theme Colors…", self)
        theme_action.triggered.connect(self.edit_theme)
        view_menu.addAction(theme_action)
        settings_action = QAction("Editor Settings…", self)
        settings_action.triggered.connect(self.edit_preferences)
        view_menu.addAction(settings_action)
        for title, shortcut, amount in (("Larger Font", "Ctrl+=", 1), ("Smaller Font", "Ctrl+-", -1)):
            action = QAction(title, self)
            action.setShortcut(shortcut)
            action.triggered.connect(lambda _=False, step=amount: self.change_font(step))
            view_menu.addAction(action)
        edit_menu = self.menuBar().addMenu("Edit")
        self.text_edit_actions = TextEditActions(self,edit_menu)
        copy_code = edit_menu.addAction('Copy All Code')
        copy_code.triggered.connect(lambda:copy_all_text(self.current_editor()))
        for title, shortcut in (("Find…", "Ctrl+F"), ("Replace…", "Ctrl+H")):
            action = QAction(title, self)
            action.setShortcut(shortcut)
            action.triggered.connect(self.show_find)
            edit_menu.addAction(action)
        completion = QAction("Keyword Completion", self)
        completion.setShortcut("Ctrl+Space")
        completion.triggered.connect(lambda: self.current_editor().show_completions(True))
        edit_menu.addAction(completion)
        help_menu = self.menuBar().addMenu("Help")
        report = QAction('Review Diagnostic Report…', self)
        report.triggered.connect(self.show_diagnostic_report)
        help_menu.addAction(report)
        self.guide_menu = help_menu.addMenu('Field Manuals')
        self.example_menu = help_menu.addMenu('Open Example')
        self.refresh_environment()
        quit_action = QAction("Exit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addSeparator()
        file_menu.addAction(quit_action)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setMovable(True)
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.update_status)
        self.explorer = QTreeView()
        self.explorer.setHeaderHidden(True)
        self.explorer.setMinimumWidth(160)
        self.file_model = QFileSystemModel(self)
        self.file_model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self.file_model.setNameFilters(["*"])
        self.file_model.setNameFilterDisables(False)
        self.project_filter = ProjectFilter(self)
        self.project_filter.setSourceModel(self.file_model)
        self.explorer.setModel(self.project_filter)
        self.explorer.setToolTip('DeltaText files (.dt) and folders. Right-click an item to hide it in Studio.')
        self.explorer.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.explorer.customContextMenuRequested.connect(self.explorer_menu)
        for column in (1, 2, 3):
            self.explorer.hideColumn(column)
        self.explorer.doubleClicked.connect(self.open_explorer_item)
        side = QWidget()
        layout = QVBoxLayout(side)
        layout.setContentsMargins(10, 12, 10, 8)
        layout.addWidget(QLabel("PROJECT FILES"))
        layout.addWidget(self.explorer)
        self.console = QPlainTextEdit()
        self.console.setAccessibleName("Program output")
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(5000)
        self.console.setStyleSheet("background: #000000; color: #80FF36;")
        self.console.setPlainText("DeltaText Studio ready. Run uses your current editor contents.\n")
        self.console.setMinimumHeight(100)
        terminal = QWidget()
        terminal_layout = QVBoxLayout(terminal)
        terminal_layout.setContentsMargins(0, 4, 0, 0)
        terminal_header = QHBoxLayout()
        terminal_header.addWidget(QLabel("OUTPUT / INPUT"))
        terminal_header.addStretch()
        self.copy_output_button = QPushButton('Copy Output')
        self.copy_output_button.setToolTip('Copy all output, then paste it elsewhere with Ctrl+V.')
        self.copy_output_button.clicked.connect(lambda:copy_all_text(self.console))
        terminal_header.addWidget(self.copy_output_button)
        self.error_button = QPushButton("Go to Error")
        self.error_button.setEnabled(False)
        self.error_button.clicked.connect(self.go_to_error)
        terminal_header.addWidget(self.error_button)
        clear = QPushButton("Clear")
        clear.clicked.connect(self.console.clear)
        terminal_header.addWidget(clear)
        terminal_layout.addLayout(terminal_header)
        terminal_layout.addWidget(self.console)
        input_row = QHBoxLayout()
        self.input_entry = QLineEdit()
        self.input_entry.setAccessibleName("Program input")
        self.input_entry.setPlaceholderText("Program input — available when the program requests an answer")
        self.input_entry.setEnabled(False)
        self.input_entry.returnPressed.connect(self.submit_input)
        self.send_button = QPushButton("Send")
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(self.submit_input)
        input_row.addWidget(self.input_entry)
        input_row.addWidget(self.send_button)
        terminal_layout.addLayout(input_row)
        vertical = QSplitter(Qt.Orientation.Vertical)
        vertical.addWidget(self.tabs)
        self.bottom_tabs = QTabWidget()
        self.bottom_tabs.addTab(terminal, 'Output')
        self.problems = ProblemsPanel(self.theme)
        self.problems.navigate.connect(self.navigate_problem)
        self.problems.fix_requested.connect(self.preview_fix)
        self.bottom_tabs.addTab(self.problems, 'Problems')
        self.debug_view = QWidget()
        debug_layout = QVBoxLayout(self.debug_view)
        debug_row = QHBoxLayout()
        for action in (self.pause_action, self.resume_action, self.step_action):
            button = QPushButton(action.text())
            button.clicked.connect(action.trigger)
            action.changed.connect(lambda act=action, control=button: control.setEnabled(act.isEnabled()))
            button.setEnabled(action.isEnabled())
            debug_row.addWidget(button)
        self.debug_status = QLabel('F9 starts debugging. Click a line number to toggle a breakpoint.')
        self.debug_status.setWordWrap(True)
        debug_layout.addWidget(self.debug_status)
        debug_layout.addLayout(debug_row)
        self.variables = QTreeWidget()
        self.variables.setHeaderLabels(['Variable / constant', 'Type', 'Value', 'Scope'])
        for column, width in enumerate((230, 110, 320)):
            self.variables.setColumnWidth(column, width)
        debug_layout.addWidget(self.variables)
        self.bottom_tabs.addTab(self.debug_view, 'Debugger')
        vertical.addWidget(self.bottom_tabs)
        vertical.setChildrenCollapsible(False)
        self.main_splitter = vertical
        vertical.setSizes([570, 170])
        horizontal = QSplitter(Qt.Orientation.Horizontal)
        horizontal.addWidget(side)
        horizontal.addWidget(vertical)
        horizontal.setSizes([230, 1050])
        self.setCentralWidget(horizontal)
        self.position_label = QLabel()
        self.statusBar().addPermanentWidget(self.position_label)
        self.runner = ProgramRunner(self)
        self.runner.event_received.connect(self.program_event)
        self.runner.running_changed.connect(self.running_changed)
        self.live_checker = LiveChecker(self)
        self.live_checker.result.connect(self.analysis_result)
        self.set_project(self.project_directory)
        self.new_document()
        self.apply_theme()
        if self.settings_warning:
            self.append_console(self.settings_warning, self.theme.colors["warning"])

    def current_editor(self):
        editor = self.tabs.currentWidget()
        return editor if isinstance(editor, CodeEditor) else None



    def new_document(self, *_):
        editor = CodeEditor()
        editor.enabled_libraries = None if self.project_config.environment == 'general' else self.project_config.effective()
        editor.tab_width = self.preferences["tab_width"]
        editor.set_font_size(self.preferences["font_size"])
        editor.auto_indent = self.preferences["auto_indent"]
        editor.options = dict(self.preferences)
        editor.editing_hint.connect(lambda message: self.statusBar().showMessage(message, 8000))
        editor.breakpoints_changed.connect(lambda: self.update_breakpoints(editor))
        editor.textChanged.connect(lambda: self.editor_changed(editor))
        editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if self.preferences["word_wrap"] else QPlainTextEdit.LineWrapMode.NoWrap)
        editor.highlighter = DeltaHighlighter(editor.document(), self.theme)
        self.documents[editor] = SourceDocument()
        editor.cursorPositionChanged.connect(self.update_status)
        editor.document().modificationChanged.connect(lambda _: self.refresh_tab(editor))
        self.tabs.addTab(editor, "Untitled.dt")
        self.tabs.setCurrentWidget(editor)
        editor.setFocus()
        self.update_status()
        self.style_editor(editor)
        return editor

    def refresh_tab(self, editor):
        index = self.tabs.indexOf(editor)
        if index < 0:
            return
        path = self.documents[editor].path
        editor.module_directory = path.parent if path else self.documents[editor].module_origin or self.project_directory
        title = path.name if path else "Untitled.dt"
        self.tabs.setTabText(index, ("● " if editor.document().isModified() else "") + title)
        self.tabs.setTabToolTip(index, str(path) if path else "Not saved yet")
        self.update_status()

    def choose_open(self, *_):
        path, _ = QFileDialog.getOpenFileName(self, "Open DeltaText program", str(self.project_directory), "DeltaText programs (*.dt);;All files (*)")
        if path:
            self.open_file(path)

    def open_file(self, path):
        resolved = Path(path).resolve()
        for editor, document in self.documents.items():
            if document.path == resolved:
                self.tabs.setCurrentWidget(editor)
                return editor
        try:
            document = SourceDocument.load(resolved)
        except DocumentError as error:
            QMessageBox.warning(self, "Could not open file", str(error))
            return None
        editor = self.new_document()
        self.documents[editor] = document
        editor.setPlainText(document.display_text)
        editor.document().setModified(False)
        self.refresh_tab(editor)
        return editor

    def save_editor(self, editor, *, save_as=False, path=None):
        document = self.documents[editor]
        if path is None and (save_as or document.path is None):
            initial = str(document.path or self.project_directory / "Untitled.dt")
            dialog = QFileDialog(self, "Save DeltaText program", initial, "DeltaText programs (*.dt);;All files (*)")
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            dialog.setFileMode(QFileDialog.FileMode.AnyFile)
            dialog.setDefaultSuffix("dt")
            path = dialog.selectedFiles()[0] if dialog.exec() else None
            if not path:
                return False
        if path is not None:
            target = Path(path).resolve()
            for other, opened in self.documents.items():
                if other is not editor and opened.path == target:
                    QMessageBox.warning(self, "File is already open", "That file is open in another tab. Choose a different name to keep both versions safe.")
                    return False
        try:
            document.save(editor.toPlainText(), path, force=save_as)
        except ExternalChange as error:
            dialog = QMessageBox(self)
            dialog.setWindowTitle("File changed outside Studio")
            dialog.setText(str(error))
            save_copy = dialog.addButton("Save As…", QMessageBox.ButtonRole.AcceptRole)
            overwrite = dialog.addButton("Overwrite", QMessageBox.ButtonRole.DestructiveRole)
            cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
            dialog.setDefaultButton(cancel)
            dialog.exec()
            if dialog.clickedButton() == save_copy:
                return self.save_editor(editor, save_as=True)
            if dialog.clickedButton() == overwrite:
                try:
                    document.save(editor.toPlainText(), force=True)
                except DocumentError as failure:
                    QMessageBox.warning(self, "Could not save", str(failure))
                    return False
            else:
                return False
        except DocumentError as error:
            QMessageBox.warning(self, "Could not save", str(error))
            return False
        editor.document().setModified(False)
        self.refresh_tab(editor)
        self.statusBar().showMessage(f"Saved {document.path}", 5000)
        return True

    def save_current(self, *_):
        editor = self.current_editor()
        return self.save_editor(editor) if editor else False

    def save_as_current(self, *_):
        editor = self.current_editor()
        return self.save_editor(editor, save_as=True) if editor else False

    def confirm_close(self, editor):
        if not editor.document().isModified():
            return True
        name = self.documents[editor].path or "Untitled.dt"
        choice = QMessageBox.question(self, "Save changes?", f"Save your changes to {name}?",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                                      QMessageBox.StandardButton.Save)
        if choice == QMessageBox.StandardButton.Cancel:
            return False
        return self.save_editor(editor) if choice == QMessageBox.StandardButton.Save else True

    def close_current_tab(self, *_):
        self.close_tab(self.tabs.currentIndex())

    def close_tab(self, index):
        editor = self.tabs.widget(index)
        if editor is not None and self.confirm_close(editor):
            self.tabs.removeTab(index)
            self.documents.pop(editor, None)
            self.analysis_sources.pop(editor, None)
            editor.deleteLater()
            if not self.tabs.count():
                self.new_document()

    def closeEvent(self, event):
        if not self.prepare_navigation():
            event.ignore(); return
        try:
            self.settings_store.save(self.preferences, self.theme)
        except OSError as error:
            QMessageBox.warning(self, "Preferences were not saved", str(error))
        event.accept()

    def style_editor(self, editor):
        editor.theme = self.theme
        editor.gutter_color = self.theme.colors["sidebar"]
        editor.number_color = self.theme.colors["comment"]
        editor.current_line_color = self.theme.colors["sidebar"]
        editor.gutter.update()
        editor.mark_lines()
        editor.highlighter.set_theme(self.theme)
        editor.highlighter.enabled = self.preferences['syntax_highlighting']
        editor.highlighter.last_source = None
        editor.highlighter.refresh()

    def apply_theme(self):
        self.setStyleSheet(stylesheet(self.theme))
        self.setWindowTitle(f"DeltaText Studio  /  {self.theme.name}")
        self.brand.setStyleSheet(f"color: {self.theme.colors['accent']}; font-weight: 700; font-size: 16px;")
        self.console.setStyleSheet(f"background: {self.theme.colors['console_background']}; color: {self.theme.colors['console_text']};")
        for editor in self.documents:
            editor.options = dict(self.preferences)
            self.style_editor(editor)
        self.problems.theme = self.theme
        self.problems.render()

    def edit_theme(self, *_):
        dialog = ThemeDialog(self.theme, self)
        if dialog.exec():
            self.theme = dialog.theme
            self.apply_theme()
            self.persist_preferences()

    def persist_preferences(self):
        try:
            self.settings_store.save(self.preferences, self.theme)
        except OSError as error:
            QMessageBox.warning(self, "Could not save preferences", str(error))

    def apply_preferences(self):
        self.protect_sources = self.preferences["protect_sources"]
        self.max_steps = self.preferences["max_steps"]
        for editor in self.documents:
            editor.options = dict(self.preferences)
            editor.tab_width = self.preferences["tab_width"]
            editor.auto_indent = self.preferences["auto_indent"]
            editor.set_font_size(self.preferences["font_size"])
            editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth if self.preferences["word_wrap"] else QPlainTextEdit.LineWrapMode.NoWrap)
            editor.highlighter.enabled = self.preferences['syntax_highlighting']
            editor.highlighter.last_source = None
            editor.highlighter.refresh()
            if not editor.options['autocomplete']:
                editor.completer.popup().hide()
            editor.mark_lines()
            editor.gutter.update()
        self.problems.allow_fixes = self.preferences['quick_fixes']
        self.problems.recommendations = self.preferences['recommendations']
        self.problems.verbosity = self.preferences['diagnostic_verbosity']
        self.problems.show_detail()
        if not self.preferences['live_check']:
            self.live_checker.shutdown()
        else:
            self.analysis_sources.clear()
            self.schedule_analysis(self.current_editor())

    def editor_changed(self, editor):
        if editor is self.current_editor() and editor.toPlainText() != self.problems_source:
            self.problems_editor, self.problems_source = editor, editor.toPlainText()
            self.problems.set_items([], checked=False)
        self.schedule_analysis(editor)

    def schedule_analysis(self, editor):
        if not hasattr(self, 'live_checker') or editor not in self.documents or not self.preferences['live_check']:
            return
        text = editor.toPlainText()
        if self.analysis_sources.get(editor) == text:
            return
        self.analysis_sources[editor] = text
        document = self.documents[editor]
        self.live_checker.schedule(editor, text, str(document.path or '<Untitled.dt>'),
                                   document.path.parent if document.path else self.project_directory)

    def analysis_result(self, editor, source, items):
        if editor not in self.documents or editor.toPlainText() != source:
            return
        editor.diagnostics = items
        editor.analysis_checked = True
        editor.mark_lines()
        if editor is self.current_editor():
            self.problems_editor, self.problems_source = editor, source
            self.problems.set_items(items)

    def navigate_problem(self, line, column):
        editor = self.problems_editor
        snapshot, items = self.problems_source, list(self.problems.items)
        if editor not in self.documents or editor.toPlainText() != self.problems_source:
            editor = self.new_document()
            self.documents[editor].original = snapshot
            editor.setPlainText(snapshot)
            editor.document().setModified(False)
            self.tabs.setTabText(self.tabs.indexOf(editor), 'Diagnostic snapshot')
            self.problems_editor, self.problems_source = editor, snapshot
            editor.diagnostics, editor.analysis_checked = items, True
            self.problems.set_items(items)
        self.tabs.setCurrentWidget(editor)
        editor.go_to_line(line, column)

    def preview_fix(self, fix):
        editor = self.problems_editor
        current_fixes = [proposal for item in self.problems.items for proposal in item.get('fixes') or []]
        if (editor not in self.documents or editor.toPlainText() != self.problems_source
                or fix not in current_fixes):
            self.statusBar().showMessage('The code changed. Check it again before applying this repair.', 8000)
            return False
        snapshot = self.problems_source
        dialog = FixPreview(snapshot, fix, self.theme, self)
        if not dialog.exec():
            return False
        # Re-check after the preview in case another event changed the buffer.
        if editor not in self.documents or editor.toPlainText() != snapshot:
            return False
        self.apply_repair(editor, dialog.repaired)
        return True

    def apply_repair(self, editor, repaired):
        cursor = QTextCursor(editor.document())
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(repaired)
        cursor.endEditBlock()
        self.diagnostic_log.record('quick_fix_applied')

    def show_diagnostic_report(self, *_):
        dialog = QDialog(self)
        dialog.setWindowTitle('Review diagnostic report — local only')
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel('Review this report before copying or exporting. Nothing is sent automatically.'))
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(self.diagnostic_log.report())
        layout.addWidget(view)
        row = QHBoxLayout()
        copy = QPushButton('Copy report')
        copy.clicked.connect(lambda: QApplication.clipboard().setText(view.toPlainText()))
        export = QPushButton('Export report…')
        def save():
            path, _ = QFileDialog.getSaveFileName(dialog, 'Export diagnostic report', 'DeltaText-diagnostics.json', 'JSON (*.json)')
            if path:
                from .documents import SourceDocument
                try:
                    SourceDocument().save(view.toPlainText(), path, force=True)
                except DocumentError as error:
                    QMessageBox.warning(dialog, 'Could not export', str(error))
        export.clicked.connect(save)
        row.addWidget(copy)
        row.addWidget(export)
        layout.addLayout(row)
        dialog.exec()

    def edit_preferences(self, *_):
        dialog = PreferencesDialog(self.preferences, self)
        if dialog.exec():
            self.preferences.update(dialog.values())
            self.apply_preferences()
            self.persist_preferences()

    def change_font(self, amount):
        self.preferences["font_size"] = min(32, max(8, self.preferences["font_size"] + amount))
        self.apply_preferences()
        self.persist_preferences()

    def show_find(self, *_):
        if self.find_dialog is None:
            self.find_dialog = FindDialog(self)
        self.find_dialog.show()
        self.find_dialog.raise_()
        self.find_dialog.search.setFocus()

    def show_guide(self, name):
        dialog = GuideDialog(name, self, documentation_for(self.project_config.environment, self.project_config.enabled))
        self.guide_dialogs.append(dialog)
        dialog.finished.connect(lambda _: self.guide_dialogs.remove(dialog) if dialog in self.guide_dialogs else None)
        dialog.show()

    def open_example(self, path):
        try:
            example = SourceDocument.load(path)
        except DocumentError as error:
            QMessageBox.warning(self, "Could not open example", str(error))
            return
        editor = self.new_document()
        self.documents[editor].original = example.original
        self.documents[editor].module_origin = Path(path).parent
        editor.module_directory = Path(path).parent
        editor.setPlainText(example.display_text)
        editor.document().setModified(False)
        self.tabs.setTabText(self.tabs.indexOf(editor), f"Example: {path.name}")
        self.statusBar().showMessage("Example copy — Save As chooses your own file; the built-in example is protected.")

    def go_to_error(self):
        if not self.last_error:
            return
        if self.last_error.get('filename') != self.run_filename:
            self.navigate_problem(self.last_error.get('line',1), self.last_error.get('column',1))
            return
        editor = self.run_editor
        if editor not in self.documents or editor.toPlainText() != self.run_text:
            editor = self.new_document()
            self.documents[editor].original = self.run_source
            editor.setPlainText(self.documents[editor].display_text)
            editor.document().setModified(False)
            self.tabs.setTabText(self.tabs.indexOf(editor), "Run snapshot")
            self.append_console("Opened the source copy used for the run. Your newer edits were kept.", self.theme.colors["warning"])
        self.tabs.setCurrentWidget(editor)
        editor.error_line = self.last_error.get("line", 1)
        editor.mark_lines()
        editor.go_to_line(editor.error_line, self.last_error.get("column", 1))

    def append_console(self, text, color=None):
        cursor = self.console.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        form = QTextCharFormat()
        form.setForeground(QColor(color or self.theme.colors["console_text"]))
        cursor.insertText(text[:65_536] + "\n", form)
        if self.console.document().characterCount() > 1_000_000:
            trim = QTextCursor(self.console.document())
            trim.setPosition(0)
            trim.setPosition(200_000, QTextCursor.MoveMode.KeepAnchor)
            trim.removeSelectedText()
        self.console.setTextCursor(cursor)
        self.console.ensureCursorVisible()

    def run_current(self, _checked=False, *, check=False, debug=False):
        editor = self.current_editor()
        if editor is None or self.runner.active:
            return
        document = self.documents[editor]
        self.building = False
        self.live_checker.shutdown()
        self.diagnostic_log.record('syntax_check_started' if check else 'program_run_started')
        self.bottom_tabs.setCurrentIndex(0)
        self.debugging, self.debug_paused = debug, False
        self.run_check = check
        self.run_editor = editor
        self.run_text = editor.toPlainText()
        self.run_source = document.source_for(editor.toPlainText())
        editor.diagnostics = []
        editor.analysis_checked = False
        self.problems_editor, self.problems_source = editor, self.run_text
        self.problems.set_items([], checked=False)
        self.variables.clear()
        if debug:
            self.debug_status.setText('Starting debugger…')
        self.last_error = None
        self.error_button.setEnabled(False)
        editor.error_line = None
        editor.mark_lines()
        directory = document.path.parent if document.path else self.project_directory
        filename = str(document.path) if document.path else "<Untitled.dt>"
        self.run_filename = filename
        protected = [str(item.path) for item in self.documents.values() if item.path] if self.protect_sources else []
        self.append_console(f"{'CHECK' if check else 'RUN'}  {filename}", self.theme.colors["number"])
        self.runner.start({"source": self.run_source, "filename": filename, "directory": str(directory),
                           'asset_directory':str(document.module_origin) if not document.path and document.module_origin else None,
                           'module_directory':str(document.path.parent if document.path else document.module_origin or directory),
                           "protected": protected, 'protect_imports':self.protect_sources, "max_steps": self.max_steps,
                           'breakpoints':sorted(editor.breakpoints),
                           "mode": 'debug' if debug else "check" if check else "run"})

    def choose_build(self, *_):
        editor = self.current_editor()
        if editor is None or self.runner.active:
            return
        document = self.documents[editor]
        name = (document.path.stem if document.path else 'My DeltaText Program') + '.exe'
        dialog = QFileDialog(self, 'Build Windows executable — include data files beside it when sharing',
                             str(self.project_directory / name), 'Windows executable (*.exe)')
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setDefaultSuffix('exe')
        if dialog.exec():
            path = Path(dialog.selectedFiles()[0])
            self.build_current(path, overwrite=path.exists())

    def build_current(self, output, *, overwrite=False, template=None):
        editor = self.current_editor()
        if editor is None or self.runner.active:
            return False
        document = self.documents[editor]
        self.live_checker.shutdown()
        self.building, self.debugging, self.debug_paused, self.run_check = True, False, False, True
        self.run_editor, self.run_text = editor, editor.toPlainText()
        self.run_source = document.source_for(self.run_text)
        self.last_build, self.last_error = None, None
        self.error_button.setEnabled(False)
        editor.clear_error()
        editor.diagnostics, editor.analysis_checked, editor.error_line = [], False, None
        editor.mark_lines()
        self.problems_editor, self.problems_source = editor, self.run_text
        self.problems.set_items([], checked=False)
        self.bottom_tabs.setCurrentIndex(0)
        self.append_console('BUILD  ' + str(output), self.theme.colors['number'])
        self.append_console('Building the current editor snapshot. Program instructions will not run during this build.')
        protected = [str(item.path) for item in self.documents.values() if item.path] + [sys.executable]
        self.run_filename = str(document.path or '<Untitled.dt>')
        request = {'source':self.run_source, 'filename':self.run_filename,
                   'template':str(template) if template is not None else None,
                   'output':str(Path(output).absolute()), 'overwrite':overwrite, 'protected':protected,
                   'directory':str(document.path.parent if document.path else document.module_origin or self.project_directory), 'max_steps':self.max_steps}
        try:
            self.runner.start_build(request)
        except (OSError, ValueError) as error:
            self.append_console('Could not start the build: ' + str(error), self.theme.colors['error'])
            return False
        self.diagnostic_log.record('program_build_started')
        return True

    def update_breakpoints(self, editor):
        if self.debugging and self.runner.active and editor is self.run_editor and editor.toPlainText() == self.run_text:
            self.runner.debug_command('breakpoints', lines=sorted(editor.breakpoints))

    def program_event(self, event):
        kind = event.get("kind")
        if kind == 'paused':
            self.debug_paused = True
            self.bottom_tabs.setCurrentWidget(self.debug_view)
            stack = ' → '.join(frame.get('scope', 'function') for frame in event.get('stack', []))
            self.debug_status.setText(f"Paused in {event.get('filename', '')}, line {event['line']} ({event['reason']}). Stack: {stack}. Values are read-only.")
            self.variables.clear()
            for index,variable in enumerate(event['variables']):
                item=QTreeWidgetItem([variable['name'] + (' [permanent]' if variable['permanent'] else ''), variable['type'], variable['value'], variable.get('scope', 'global')])
                facts=event.get('history',[])
                if index<len(facts):
                    info=facts[index]
                    hint='Created: '+str(info['created']).lower()+'; changed: '+str(info['changed']).lower()
                    if info.get('called') is not None:hint+='; completed call: '+str(info['called']).lower()
                    for column in range(4):item.setToolTip(column,hint)
                self.variables.addTopLevelItem(item)
            if 'previous_condition' in event:
                previous=event['previous_condition']
                self.debug_status.setText(self.debug_status.text()+' Previous ordinary condition: '+('not available' if previous is None else str(previous).lower())+'.')
            self.resume_action.setEnabled(True)
            self.step_action.setEnabled(True)
            self.pause_action.setEnabled(False)
            if (self.run_editor in self.documents and self.run_editor.toPlainText() == self.run_text
                    and event.get('filename') == self.run_filename):
                self.run_editor.execution_line = event['line']
                self.run_editor.mark_lines()
                self.run_editor.go_to_line(event['line'], event['column'])
        elif kind == 'resumed':
            self.debug_paused = False
            self.resume_action.setEnabled(False)
            self.step_action.setEnabled(False)
            self.pause_action.setEnabled(True)
            self.debug_status.setText('Running. Pause takes effect at the next instruction or loop check.')
            if self.run_editor in self.documents:
                self.run_editor.execution_line = None
                self.run_editor.mark_lines()
        elif kind == "output":
            self.append_console(event["text"])
        elif kind == "warning":
            self.append_console(event["text"], self.theme.colors["warning"])
        elif kind == "input":
            self.bottom_tabs.setCurrentIndex(0)
            self.pause_action.setEnabled(False)
            self.append_console(event["text"], self.theme.colors["number"])
            self.input_entry.setEnabled(True)
            self.send_button.setEnabled(True)
            self.input_entry.setFocus()
        elif kind == "error":
            self.last_error = event
            self.error_button.setEnabled(True)
            self.append_console(event["text"], self.theme.colors["error"])
            diagnostic = event.get('diagnostic')
            if self.building and not diagnostic:
                self.error_button.setEnabled(False)
                self.last_error = None
            if diagnostic:
                error_source = event.get('source', self.run_source)
                diagnostic = diagnostics_for_display(error_source, [diagnostic])[0]
                self.last_error = {**event, 'line': diagnostic['line'], 'column': diagnostic['column']}
            if event.get('category') == 'build':
                self.diagnostic_log.record('program_build_failed', event['code'])
            else:
                self.diagnostic_log.record('program_error' if diagnostic else 'worker_failure', diagnostic['code'] if diagnostic else 'ST9001')
            if diagnostic:
                main_error = event.get('filename') == self.run_filename
                if main_error and self.run_editor in self.documents and self.run_editor.toPlainText() == self.run_text:
                    self.analysis_result(self.run_editor, self.run_text, [diagnostic])
                else:
                    self.problems_editor = self.run_editor
                    self.problems_source = self.run_text if main_error else error_source.replace('\r\n','\n').replace('\r','\n')
                    self.problems.set_items([diagnostic])
                self.bottom_tabs.setCurrentWidget(self.problems)
        elif kind == 'diagnostics':
            self.analysis_result(self.run_editor, self.run_text, diagnostics_for_display(self.run_source, event['items']))
        elif kind == 'build_result':
            self.last_build = event['result']
            self.diagnostic_log.record('program_build_completed')
            self.append_console('Created ' + self.last_build['path'], self.theme.colors['console_text'])
            self.append_console('Share this EXE and any data files it needs. Relative data paths start beside the EXE. Rebuild after changing your program.')
        elif kind == "done":
            if event['success'] and not self.run_check:
                self.analysis_result(self.run_editor, self.run_text, [])
            self.diagnostic_log.record('program_completed' if event['success'] else 'program_failed')
            text = ('Build completed successfully' if event['success'] else 'Build failed') if self.building else ("Completed successfully" if event["success"] else "Program ended with an error")
            self.append_console(f"{text}  ·  {event['seconds']:.3f} seconds", self.theme.colors["console_text"] if event["success"] else self.theme.colors["error"])
        if kind == 'error':
            if (self.last_error and self.run_editor in self.documents and self.run_editor.toPlainText() == self.run_text
                    and self.last_error.get('filename') == self.run_filename):
                self.run_editor.error_line = self.last_error.get("line")
                self.run_editor.mark_lines()

    def running_changed(self, running):
        self.run_action.setEnabled(not running)
        self.check_action.setEnabled(not running)
        self.stop_action.setEnabled(running)
        self.debug_action.setEnabled(not running)
        self.build_action.setEnabled(not running)
        self.stop_action.setText('Cancel Build' if running and self.building else '■  Stop')
        self.pause_action.setEnabled(running and self.debugging and not self.debug_paused)
        if not running:
            self.debug_paused = False
            self.resume_action.setEnabled(False)
            self.step_action.setEnabled(False)
            for editor in self.documents:
                editor.execution_line = None
                editor.mark_lines()
            self.input_entry.setEnabled(False)
            self.send_button.setEnabled(False)
            self.pause_action.setEnabled(self.debugging and self.runner.active and not self.debug_paused)
            self.input_entry.clear()
            if self.debugging:
                self.debug_status.setText('Debugging ended. The last variable snapshot is shown; start Debug again for current values.')
        self.update_status()

    def submit_input(self):
        if self.runner.active and self.input_entry.isEnabled():
            text = self.input_entry.text()
            self.runner.send_input(text)
            self.append_console("> " + text, self.theme.colors["foreground"])
            self.input_entry.clear()
            self.input_entry.setEnabled(False)
            self.send_button.setEnabled(False)
            self.pause_action.setEnabled(self.debugging and not self.debug_paused)

    def choose_project(self, *_):
        directory = QFileDialog.getExistingDirectory(self, "Open project folder", str(self.project_directory))
        if directory:
            try: self.open_project(Project.load(directory))
            except (ValueError, OSError) as error: QMessageBox.warning(self, 'Could not open project', str(error))

    @property
    def assistant_context(self):
        return self.project_config.context()

    def refresh_environment(self):
        project = self.project_config
        item = REGISTRY[project.environment]
        self.environment_label.setText(item.name + '  ')
        self.environment_label.setToolTip('Project environment. Use Project Libraries to add optional libraries.')
        for editor in self.documents:
            editor.enabled_libraries = None if project.environment == 'general' else project.effective()
            editor.completer.popup().hide()
        self.guide_menu.clear(); self.example_menu.clear()
        for name in documentation_for(project.environment, project.enabled):
            action = self.guide_menu.addAction(name)
            action.triggered.connect(lambda _=False, title=name: self.show_guide(title))
        paths = [ROOT/'examples'/name for name in examples_for(project.environment, project.enabled)]
        if project.environment=='general':paths=sorted(set(paths)|set((ROOT/'examples').glob('*.dt')))
        for path in paths:
            if not path.is_file(): continue
            action = self.example_menu.addAction(path.stem.replace('-', ' ').title())
            action.triggered.connect(lambda _=False, file=path: self.open_example(file))
        self.environment_changed.emit(self.assistant_context)

    def manage_libraries(self, *_):
        from .hub import LibrariesDialog
        dialog = LibrariesDialog(self.project_config, self)
        if not dialog.exec(): return
        project = Project(self.project_directory, self.project_config.environment, dialog.enabled(), self.project_config.entry, True)
        try: project.save()
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, 'Could not save project libraries', str(error)); return
        self.project_config = project
        self.refresh_environment()
        self.project_opened.emit(project)

    def prepare_navigation(self):
        # No tabs or running work are removed until every owner agrees.
        for editor in list(self.documents):
            if not self.confirm_close(editor): return False
        for guard in self.navigation_guards:
            if not guard(): return False
        if self.runner.active:
            choice = QMessageBox.question(self, 'Work is running',
                'Stop the running program or build and leave this project?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if choice != QMessageBox.StandardButton.Yes: return False
            self.runner.shutdown()
        self.live_checker.shutdown()
        return True

    def clear_workspace(self):
        self.tabs.blockSignals(True)
        for editor in list(self.documents):
            self.tabs.removeTab(self.tabs.indexOf(editor)); editor.deleteLater()
        self.documents.clear(); self.analysis_sources.clear()
        self.tabs.blockSignals(False)
        self.problems_editor = None; self.problems_source = ''; self.run_editor = None
        self.last_error = None; self.error_button.setEnabled(False)
        self.problems.set_items([], checked=False)
        if self.find_dialog: self.find_dialog.close()
        for dialog in self.guide_dialogs: dialog.close()
        self.guide_dialogs.clear()
        self.console.clear()
        self.variables.clear()
        self.debug_status.setText('F9 starts debugging. Click a line number to toggle a breakpoint.')
        self.bottom_tabs.setCurrentIndex(0)

    def open_project(self, project, file=None):
        project.validate()
        # Read the entry before asking to discard the old workspace.
        entry = Path(file) if file is not None else project.root/project.entry if project.entry else None
        if entry is not None: SourceDocument.load(entry)
        if not self.prepare_navigation(): return False
        self.clear_workspace()
        self.project_config = project
        self.set_project(project.root)
        self.refresh_environment()
        if entry is not None: self.open_file(entry)
        else: self.new_document()
        self.project_opened.emit(project)
        return True

    def set_project(self, directory):
        self.project_directory = Path(directory).resolve()
        root = self.file_model.setRootPath(str(self.project_directory))
        self.refresh_explorer()
        self.explorer.setRootIndex(self.project_filter.mapFromSource(root))

    def refresh_explorer(self):
        self.project_filter.refresh(self.project_directory, self.preferences['explorer_hidden'])
        self.restore_files_action.setEnabled(any(Path(path).is_relative_to(self.project_directory)
                                               for path in self.preferences['explorer_hidden']))

    def hide_explorer_item(self, index):
        source = self.project_filter.mapToSource(index)
        if not source.isValid(): return
        path = Path(self.file_model.filePath(source))
        if path == self.project_directory or not path.is_relative_to(self.project_directory): return
        self.preferences['explorer_hidden'] = sorted(set(self.preferences['explorer_hidden']) | {path_key(path)})
        self.refresh_explorer()
        self.persist_preferences()

    def restore_hidden_files(self, *_):
        self.preferences['explorer_hidden'] = [path for path in self.preferences['explorer_hidden']
                                              if not Path(path).is_relative_to(self.project_directory)]
        self.refresh_explorer()
        self.persist_preferences()

    def explorer_menu(self, point):
        menu = QMenu(self.explorer)
        index = self.explorer.indexAt(point)
        if index.isValid():
            hide = menu.addAction('Hide in Studio')
            hide.triggered.connect(lambda: self.hide_explorer_item(index))
        menu.addAction(self.restore_files_action)
        menu.exec(self.explorer.viewport().mapToGlobal(point))

    def open_explorer_item(self, index):
        path = Path(self.file_model.filePath(self.project_filter.mapToSource(index)))
        if path.is_file():
            self.open_file(path)

    def update_status(self, *_):
        editor = self.current_editor()
        if editor is not None:
            cursor = editor.textCursor()
            running = hasattr(self, "runner") and self.runner.active
            column = python_position(cursor.block().text(), cursor.positionInBlock()) + 1
            state = 'Building executable' if running and self.building else 'Paused' if running and self.debug_paused else 'Running' if running else 'Interpreter ready'
            self.position_label.setText(f"Ln {cursor.blockNumber() + 1}, Col {column}  |  {state}")
            document = self.documents.get(editor)
            self.statusBar().showMessage(str(document.path) if document and document.path else "Untitled.dt — not saved")
            if hasattr(self, 'problems') and editor is not self.problems_editor:
                self.problems_editor, self.problems_source = editor, editor.toPlainText()
                self.problems.set_items(editor.diagnostics, checked=editor.analysis_checked)
                self.schedule_analysis(editor)
