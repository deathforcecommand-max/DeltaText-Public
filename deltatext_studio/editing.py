"""Standard editing commands follow the focused text control, including logs."""
from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QMenuBar, QPlainTextEdit, QTextEdit


def copy_all_text(widget):
    """Explicit copy buttons never require a selection or clear an empty clipboard."""
    if widget is None:return
    text = widget.text() if isinstance(widget,QLineEdit) else widget.toPlainText()
    if text:QApplication.clipboard().setText(text)


class TextEditActions(QObject):
    def __init__(self,window,menu):
        super().__init__(window)
        self.window=window; self.menu_target=None
        for title,key,method in (('Undo',QKeySequence.StandardKey.Undo,'undo'),
                ('Redo',QKeySequence.StandardKey.Redo,'redo'),
                ('Cut',QKeySequence.StandardKey.Cut,'cut'),
                ('Copy',QKeySequence.StandardKey.Copy,'copy'),
                ('Paste',QKeySequence.StandardKey.Paste,'paste'),
                ('Select All',QKeySequence.StandardKey.SelectAll,'selectAll')):
            action=QAction(title,window); action.setShortcut(QKeySequence(key))
            action.triggered.connect(lambda _=False,name=method:self.dispatch(name))
            menu.addAction(action)
        QApplication.instance().focusChanged.connect(self.focus_changed)

    def text_control(self,widget):
        while widget is not None and widget is not self.window:
            if isinstance(widget,(QPlainTextEdit,QTextEdit,QLineEdit)):
                return widget if widget.window() is self.window else None
            widget=widget.parentWidget()
        return None

    def focus_changed(self,old,new):
        if isinstance(new,(QMenu,QMenuBar)):
            previous=self.text_control(old)
            if previous is not None:self.menu_target=previous
        elif new is not None:
            self.menu_target=self.text_control(new)

    def dispatch(self,method):
        focus=QApplication.focusWidget()
        target=self.menu_target if isinstance(focus,(QMenu,QMenuBar)) else self.text_control(focus)
        try:
            if target is None or not target.isEnabled() or not target.isVisibleTo(self.window):return
            if target.isReadOnly() and method not in ('copy','selectAll'):return
            getattr(target,method)()
        except RuntimeError:
            # A closed tab can disappear while a menu is open.
            self.menu_target=None
