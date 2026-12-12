"""Exercise the actual startup route in source and isolated frozen smoke checks."""
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt
from deltatext.catalog import REGISTRY
from .intelligence import completions
from .projects import Project


def check_hub(hub):
    assert hub.studio is None, 'Startup must not construct the editor.'
    assert hub.libraries.count() == len(REGISTRY)
    assert hub.selected_id() == 'general'
    hub.open_academy()
    assert hub.studio is None and hub.academy is not None
    assert not hasattr(hub.academy,'tutor_button'), 'Public Academy must contain no model controls.'
    from .academy_lessons import LESSONS
    assert hub.academy.directory.count()==len(LESSONS)
    hub.academy.home_button.click()
    assert not hub.academy.isVisible() and hub.isVisible()
    hub.search.setText('Mathematics')
    assert hub.selected_id() == 'math'
    with tempfile.TemporaryDirectory(prefix='deltatext-hub-') as directory:
        project = Project.create(directory,'math','starter')
        assert Project.load(directory).environment == 'math'
        assert hub.open_project(project)
        studio = hub.studio
        if hub.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating):
            studio.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating,True)
            studio.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus,True)
        editor = studio.current_editor()
        assert 'import math' in editor.toPlainText()
        choices,_,_ = completions('import ',7,enabled_libraries=editor.enabled_libraries)
        assert {choice.label for choice in choices} == {'math'}
        assert studio.assistant_context['environment'] == 'math'
        assert hub.return_home()
        assert hub.isVisible() and not studio.isVisible()
        assert hub.open_project(Project(Path(directory)))
        assert studio.project_config.environment == 'general'
        assert studio.current_editor().toPlainText() == ''
    return studio
