"""Lightweight startup library browser. The editor is constructed on demand."""
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QListWidget, QListWidgetItem, QTextBrowser, QSplitter,
    QFileDialog, QMessageBox, QDialog, QDialogButtonBox, QComboBox, QFormLayout,
    QCheckBox, QScrollArea, QMenu)

from deltatext import __version__ as language_version
from deltatext.catalog import REGISTRY, STATUS_COLORS, STATUS_MEANINGS, resolve_libraries
from . import __version__ as studio_version
from .dialogs import ROOT, PreferencesDialog
from .settings import SettingsStore
from .theme_dialog import ThemeDialog
from .themes import stylesheet
from .documents import DocumentError
from .projects import Project, HubState


class LibrariesDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Project libraries'); self.resize(620, 640)
        self.project = project; self.checks = {}
        layout = QVBoxLayout(self)
        note = QLabel('General includes every available library automatically.' if project.environment == 'general'
                      else 'Core and required dependencies stay enabled. Add or remove optional libraries below.')
        note.setWordWrap(True); layout.addWidget(note)
        detail = QLabel('These settings focus suggestions, guides and examples. Existing explicit imports continue to work. They are not a security boundary.')
        detail.setWordWrap(True); layout.addWidget(detail)
        location = QLabel('Settings are saved in: '+str(project.root/'deltatext-project.json'))
        location.setWordWrap(True); layout.addWidget(location)
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        body = QWidget(); rows = QVBoxLayout(body); scroll.setWidget(body); layout.addWidget(scroll)
        required = resolve_libraries(project.environment)
        effective = project.effective()
        for key, item in REGISTRY.items():
            if key == 'general': continue
            check = QCheckBox(f'{item.name} — {item.status}')
            check.setToolTip(item.description + '\n' + item.reason)
            check.setChecked(key in effective)
            check.setEnabled(item.available and key not in required and project.environment != 'general')
            check.setStyleSheet(f'color: {STATUS_COLORS[item.status]};')
            rows.addWidget(check); self.checks[key] = check
        rows.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def enabled(self):
        required = resolve_libraries(self.project.environment)
        return tuple(key for key, check in self.checks.items() if check.isChecked() and key not in required)


class NewProjectDialog(QDialog):
    def __init__(self, environment, parent=None):
        super().__init__(parent)
        self.environment = environment; self.project = None
        item = REGISTRY[environment]
        self.setWindowTitle('New '+item.name+' project'); self.resize(600, 260)
        layout = QVBoxLayout(self); form = QFormLayout()
        self.folder = QLineEdit(); self.folder.setPlaceholderText('Choose an empty folder for your project')
        row = QHBoxLayout(); row.addWidget(self.folder)
        browse = QPushButton('Browse…'); browse.clicked.connect(self.browse); row.addWidget(browse)
        form.addRow('Project folder', row)
        self.template = QComboBox()
        for template in item.templates: self.template.addItem(template.title, template.id)
        form.addRow('Starter program', self.template); layout.addLayout(form)
        note = QLabel('Browse can create a new folder. Studio creates main.dt and a local project settings file. Existing projects and main.dt files are never replaced.')
        note.setWordWrap(True); layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Create Project')
        buttons.accepted.connect(self.create); buttons.rejected.connect(self.reject); layout.addWidget(buttons)

    def browse(self):
        path = QFileDialog.getExistingDirectory(self, 'Choose or create a project folder')
        if path: self.folder.setText(path)

    def create(self):
        try:
            if not self.folder.text().strip(): raise ValueError('Choose a folder for this project first.')
            self.project = Project.create(self.folder.text(), self.environment, self.template.currentData())
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, 'Could not create project', str(error)); return
        self.accept()


class LibraryHub(QMainWindow):
    def __init__(self, settings_path=None):
        super().__init__()
        self.settings_store = SettingsStore(settings_path)
        self.preferences, self.theme, warning = self.settings_store.load()
        self.state = HubState(self.settings_store.path.with_name('hub-state.json'))
        self.studio = None; self.academy = None
        self.opening_from_hub = False
        self.setWindowTitle('DeltaText Studio — Library Hub'); self.resize(1180, 800)
        self.setMinimumSize(920, 640)
        body = QWidget(); layout = QVBoxLayout(body); layout.setContentsMargins(28, 22, 28, 18); layout.setSpacing(16)
        self.setCentralWidget(body)
        heading = QHBoxLayout(); logo = QLabel()
        logo.setPixmap(QPixmap(str(ROOT/'studio-assets'/'studio.png')).scaled(68,68,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        heading.addWidget(logo)
        titles = QVBoxLayout(); self.title = QLabel('DELTATEXT STUDIO'); self.title.setObjectName('hubTitle')
        titles.addWidget(self.title); titles.addWidget(QLabel('Welcome back. Choose an environment and start building.'))
        heading.addLayout(titles); heading.addStretch()
        settings = QPushButton('Settings'); settings.clicked.connect(self.settings_menu); heading.addWidget(settings)
        exit_button = QPushButton('Exit'); exit_button.clicked.connect(self.close); heading.addWidget(exit_button)
        layout.addLayout(heading)
        actions = QHBoxLayout()
        self.new_button = QPushButton('New Project'); self.new_button.clicked.connect(self.new_project)
        self.new_button.setObjectName('hubPrimary')
        self.new_button.setDefault(True)
        actions.addWidget(self.new_button)
        self.academy_button=QPushButton('DeltaText Academy');self.academy_button.clicked.connect(self.open_academy)
        actions.addWidget(self.academy_button)
        for title, callback in (('Open Project…',self.choose_project),('Open File…',self.choose_file)):
            button = QPushButton(title); button.clicked.connect(callback); actions.addWidget(button)
        actions.addStretch(); layout.addLayout(actions)
        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget(); column = QVBoxLayout(left); column.setContentsMargins(0,0,12,0)
        column.addWidget(QLabel('DEVELOPMENT ENVIRONMENTS'))
        self.search = QLineEdit(); self.search.setPlaceholderText('Search libraries and environments…'); column.addWidget(self.search)
        self.libraries = QListWidget(); self.libraries.setAccessibleName('Development environments'); self.libraries.setMinimumWidth(310)
        column.addWidget(self.libraries); split.addWidget(left)
        right = QWidget(); content = QVBoxLayout(right); content.setContentsMargins(10,0,0,0)
        self.details = QTextBrowser(); self.details.setOpenExternalLinks(False); content.addWidget(self.details, 3)
        self.editor_button = QPushButton('Open General Editor'); self.editor_button.clicked.connect(self.open_environment); content.addWidget(self.editor_button)
        content.addWidget(QLabel('RECENT PROJECTS & FILES'))
        self.recents = QListWidget(); self.recents.setAccessibleName('Recent projects and files'); self.recents.setMinimumHeight(115)
        self.recents.itemDoubleClicked.connect(self.open_recent); content.addWidget(self.recents, 1)
        self.recent_button = QPushButton('Open Selected Recent'); self.recent_button.clicked.connect(lambda:self.open_recent(self.recents.currentItem()))
        content.addWidget(self.recent_button); split.addWidget(right); split.setSizes([380,730]); layout.addWidget(split,1)
        legend = QLabel('<span style="color:'+STATUS_COLORS['ALPHA']+'">● ALPHA — established</span>   ·   '
                        '<span style="color:'+STATUS_COLORS['BETA']+'">● BETA — newly implemented</span>   ·   '
                        '<span style="color:'+STATUS_COLORS['IN DEVELOPMENT']+'">● IN DEVELOPMENT — planned / unavailable</span>')
        legend.setWordWrap(True); layout.addWidget(legend)
        footer = QHBoxLayout()
        footer.addWidget(QLabel(f'DeltaText {language_version}   /   Studio {studio_version}'))
        footer.addStretch(); footer.addWidget(QLabel('LOCAL PROJECTS  ·  D.F COMMAND')); layout.addLayout(footer)
        self.search.textChanged.connect(self.filter_libraries)
        self.libraries.currentItemChanged.connect(self.show_library)
        self.libraries.itemDoubleClicked.connect(lambda _:self.open_environment())
        self.apply_theme(); self.refresh_libraries(); self.refresh_recents()
        if warning or self.state.warning: self.statusBar().showMessage(warning or self.state.warning)

    def apply_theme(self):
        colors=self.theme.colors
        self.setStyleSheet(stylesheet(self.theme)+f'''
            QLabel#hubTitle {{ color: {colors['accent']}; font-size: 25px; font-weight: 700; }}
            QListWidget {{ background: {colors['editor']}; border: 1px solid {colors['border']}; }}
            QListWidget::item {{ padding: 9px 6px; }}
            QListWidget::item:selected {{ background: {colors['selection']}; }}
            QPushButton#hubPrimary {{ background: {colors['selection']}; color: {colors['accent']}; font-weight: 700; }}
        ''')

    def open_academy(self):
        if self.academy is None:
            from .academy import AcademyWindow
            self.academy=AcademyWindow(self.theme,self.settings_store.path.with_name('academy-progress.json'),self)
            self.academy.return_requested.connect(self.show_from_academy)
        else:self.academy.apply_theme(self.theme)
        self.academy.show();self.academy.raise_();self.academy.activateWindow()

    def show_from_academy(self):
        self.show();self.raise_();self.activateWindow()

    def refresh_libraries(self):
        selected = self.selected_id()
        self.libraries.clear()
        for key, library in REGISTRY.items():
            item = QListWidgetItem(f'{library.name}    ● {library.status}')
            item.setData(Qt.ItemDataRole.UserRole,key); item.setForeground(QColor(STATUS_COLORS[library.status]))
            item.setToolTip(library.description); self.libraries.addItem(item)
            if key == selected: self.libraries.setCurrentItem(item)
        self.filter_libraries(self.search.text())

    def selected_id(self):
        item = self.libraries.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else 'general'

    def filter_libraries(self, query):
        query = query.casefold().strip()
        for index in range(self.libraries.count()):
            item = self.libraries.item(index); library = REGISTRY[item.data(Qt.ItemDataRole.UserRole)]
            item.setHidden(query not in (library.name+' '+library.description+' '+library.id+' '+library.status).casefold())
        visible = [self.libraries.item(i) for i in range(self.libraries.count()) if not self.libraries.item(i).isHidden()]
        if self.libraries.currentItem() not in visible: self.libraries.setCurrentItem(visible[0] if visible else None)
        self.show_library()

    def show_library(self, *_):
        selected = self.libraries.currentItem()
        if selected is None:
            self.details.setPlainText('No matching libraries. Try another search.'); self.new_button.setEnabled(False); self.editor_button.setEnabled(False); return
        item = REGISTRY[self.selected_id()]
        self.new_button.setEnabled(item.available); self.editor_button.setEnabled(item.available)
        self.editor_button.setText('Open '+item.name+' Editor' if item.available else 'Not available yet')
        dependencies = ', '.join(REGISTRY[key].name if key in REGISTRY else key for key in item.dependencies) or 'None'
        templates = ', '.join(t.title for t in item.templates) or 'No functional templates yet'
        self.details.setHtml(f'<h1 style="color:{self.theme.colors["accent"]}">{escape(item.name)}</h1>'
            f'<p style="color:{STATUS_COLORS[item.status]}"><b>● {item.status}</b>  {escape(item.version)}</p>'
            f'<p>{escape(item.description)}</p><p>{escape(STATUS_MEANINGS[item.status])}</p>'
            f'<p>{escape(item.reason)}</p><hr><p><b>Required libraries:</b> {escape(dependencies)}</p>'
            f'<p><b>Project templates:</b> {escape(templates)}</p>'
            f'<p><b>Tools:</b> {escape(", ".join(item.tools)) or "Planned"}</p>'
            '<p>Open the editor for an unsaved workspace, or create a project to remember your environment. '
            'Use File → Project Libraries in the editor to add optional libraries.</p>')

    def refresh_recents(self):
        self.recents.clear()
        for entry in self.state.recent:
            path = Path(entry['path']); item = QListWidgetItem(f'{path.name}  —  {path.parent}')
            item.setData(Qt.ItemDataRole.UserRole,entry); item.setToolTip(str(path)); self.recents.addItem(item)
        self.recent_button.setEnabled(bool(self.state.recent))
        if self.recents.count(): self.recents.setCurrentRow(0)

    def get_studio(self):
        if self.studio is None:
            from .window import StudioWindow
            self.studio = StudioWindow(self.settings_store.path)
            if self.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating):
                self.studio.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
                self.studio.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
            self.studio.home_requested.connect(self.return_home)
            self.studio.project_opened.connect(self.editor_project_opened)
        return self.studio

    def editor_project_opened(self,project):
        if not self.opening_from_hub:self.record(project.root)

    def record(self, path, kind='project'):
        try:self.state.record(path,kind)
        except (OSError,ValueError) as error:self.statusBar().showMessage('Could not save the recent list: '+str(error),10000)
        self.refresh_recents()

    def open_project(self, project, file=None, recent=True):
        try:
            project.validate()
            studio = self.get_studio()
            # Hub settings are authoritative while it is visible.
            studio.preferences = dict(self.preferences); studio.theme = self.theme
            studio.apply_preferences(); studio.apply_theme()
            self.opening_from_hub = True
            try:
                if not studio.open_project(project,file):return False
            finally:self.opening_from_hub = False
        except (ValueError,OSError,DocumentError) as error:
            QMessageBox.warning(self, 'Could not open project', str(error)); return False
        if recent:self.record(file if file is not None else project.root,'file' if file is not None else 'project')
        studio.show(); self.hide(); return True

    def open_environment(self, *_):
        key = self.selected_id()
        if self.libraries.currentItem() is not None and REGISTRY[key].available:
            self.open_project(Project(Path.cwd(),key),recent=False)

    def new_project(self, *_):
        key = self.selected_id()
        if not REGISTRY[key].available:return
        dialog = NewProjectDialog(key,self)
        if dialog.exec():self.open_project(dialog.project)

    def choose_project(self, *_):
        path = QFileDialog.getExistingDirectory(self,'Open DeltaText project folder')
        if path:self.open_path(path,'project')

    def choose_file(self, *_):
        path,_ = QFileDialog.getOpenFileName(self,'Open DeltaText file','','DeltaText programs (*.dt);;All files (*)')
        if path:self.open_path(path,'file')

    def open_path(self,path,kind='project'):
        try:
            path = Path(path).resolve()
            if kind == 'file':return self.open_project(Project(path.parent),path)
            return self.open_project(Project.load(path))
        except (OSError,ValueError,DocumentError) as error:
            QMessageBox.warning(self,'Could not open project',str(error)); return False

    def open_recent(self,item):
        if item is not None:
            entry=item.data(Qt.ItemDataRole.UserRole); self.open_path(entry['path'],entry['kind'])

    def return_home(self):
        studio = self.studio
        if studio is None or not studio.prepare_navigation():return False
        self.preferences = dict(studio.preferences); self.theme = studio.theme
        studio.persist_preferences(); studio.clear_workspace()
        self.apply_theme(); self.refresh_libraries(); self.refresh_recents()
        self.show(); studio.hide(); return True

    def settings_menu(self, *_):
        menu=QMenu(self)
        menu.addAction('Editor Settings…',self.edit_preferences); menu.addAction('Theme Colors…',self.edit_theme)
        menu.exec(self.cursor().pos())

    def save_preferences(self):
        try:self.settings_store.save(self.preferences,self.theme)
        except OSError as error:QMessageBox.warning(self,'Could not save preferences',str(error))

    def edit_preferences(self):
        dialog=PreferencesDialog(self.preferences,self)
        if dialog.exec():self.preferences.update(dialog.values()); self.save_preferences()

    def edit_theme(self):
        dialog=ThemeDialog(self.theme,self)
        if dialog.exec():self.theme=dialog.theme; self.apply_theme(); self.show_library(); self.save_preferences()

    def closeEvent(self,event):
        if self.studio is not None and not self.studio.close():event.ignore(); return
        if self.academy is not None:self.academy.close()
        self.save_preferences(); event.accept()

    def shutdown(self):
        if self.academy is not None:self.academy.close()
        if self.studio is not None:
            self.studio.runner.shutdown(); self.studio.live_checker.shutdown()
