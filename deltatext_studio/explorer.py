"""Display-only project filtering; hiding never modifies a file."""
import os
from pathlib import Path
from PySide6.QtCore import QSortFilterProxyModel


def path_key(path):
    return os.path.normcase(os.path.abspath(path))


class ProjectFilter(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.hidden_paths = set()
        self.root = Path.cwd()

    def refresh(self, root, hidden_paths):
        self.beginFilterChange()
        self.root = Path(root)
        self.hidden_paths = {path_key(path) for path in hidden_paths}
        self.endFilterChange()

    def filterAcceptsRow(self, row, parent):
        model = self.sourceModel()
        index = model.index(row, 0, parent)
        path = Path(model.filePath(index))
        # QFileSystemModel includes the ancestors of the displayed project.
        if self.root.is_relative_to(path):
            return True
        if path_key(path) in self.hidden_paths:
            return False
        return model.isDir(index) or path.suffix.lower() == '.dt'
