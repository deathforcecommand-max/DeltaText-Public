"""Source-aware errors shared by every interpreter stage."""


class DeltaTextError(Exception):
    def __init__(self, message, *, filename="<source>", line=1, column=1,
                 suggestion="Check the instruction at this location.", incomplete=False,
                 code=None, title=None, details=None):
        super().__init__(message)
        self.message = message
        self.filename = filename
        self.line = line
        self.column = column
        self.suggestion = suggestion
        self.incomplete = incomplete
        from .diagnostics import identity, TITLES
        default_code, default_title = identity(message)
        self.code, self.title = code or default_code, title or TITLES.get(code,default_title)
        self.details = details or {}

    def __str__(self):
        return (f"DeltaText Error.\n\nFile {self.filename}.\n"
                f"Line {self.line}, column {self.column}.\n{self.code}: {self.title}.\n{self.message}\n\n"
                f"Suggestion.\n{self.suggestion}")
