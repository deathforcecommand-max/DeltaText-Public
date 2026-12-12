"""UTF-8 text files with explicit create, replace, append, and read semantics."""

from pathlib import Path
import os


class FileProblem(Exception):
    def __init__(self, message, *, kind='operation'):
        super().__init__(message)
        self.kind = kind


class FileService:
    def __init__(self, base_directory=None):
        self.base_directory = Path(base_directory or Path.cwd()).resolve()

    def path(self,filename):
        if not isinstance(filename,str) or not filename or '\0' in filename: raise FileProblem('A file path cannot be empty or contain a null character.',kind='path')
        path=Path(filename)
        return path if path.is_absolute() else self.base_directory/path

    def exists(self,filename):
        try: return self.path(filename).is_file()
        except (OSError,ValueError) as error: raise FileProblem(str(error),kind='path') from None

    def open(self,filename,mode):
        mode=mode.lower()
        modes={'reading':'r','writing':'w','appending':'a','creating':'x','r':'r','w':'w','a':'a','x':'x'}
        if mode not in modes: raise FileProblem('Incorrect file mode. Use reading, writing, appending, creating, r, w, a, or x.',kind='mode')
        try: return ManagedFile(self.path(filename).open(modes[mode],encoding='utf-8',newline=''),modes[mode])
        except FileExistsError: raise FileProblem(f'The file {filename!r} already exists. Creating never replaces it.',kind='exists') from None
        except FileNotFoundError: raise FileProblem(f'Could not find the file or parent folder for {filename!r}.',kind='missing') from None
        except IsADirectoryError: raise FileProblem(f'{filename!r} is a folder, not a file.',kind='directory') from None
        except PermissionError: raise FileProblem(f'Permission was denied for {filename!r}.',kind='permission') from None
        except (OSError,ValueError) as error: raise FileProblem(f'Could not open {filename!r}: {error}.',kind='path') from None

    def perform(self, operation, filename, content=None):
        if not filename or "\0" in filename:
            raise FileProblem("A file path cannot be empty or contain a null character.", kind='path')
        try:
            path = Path(filename)
            if not path.is_absolute():
                path = self.base_directory / path
            if operation == "open":
                path = path.resolve()
                if not path.exists():
                    raise FileNotFoundError(filename)
                if not path.is_file():
                    raise IsADirectoryError(filename)
                opener = getattr(os, "startfile", None)
                if opener is None:
                    raise FileProblem("Opening a file in its associated application is supported on Windows only.", kind="platform")
                opener(str(path), "open")
                return
            if operation == "read":
                with path.open("r", encoding="utf-8", newline="") as stream:
                    return stream.read()
            # Validate encoding before opening a file that might be replaced.
            text = "" if operation == "create" else content
            text.encode("utf-8")
            mode = {"create": "x", "write": "w", "append": "a"}[operation]
            with path.open(mode, encoding="utf-8", newline="") as stream:
                stream.write(text)
        except FileExistsError:
            raise FileProblem(f"The file {filename!r} already exists. Create never replaces an existing file.", kind='exists') from None
        except FileNotFoundError:
            raise FileProblem(f"Could not find the file or parent folder for {filename!r}.", kind='missing') from None
        except IsADirectoryError:
            raise FileProblem(f"The path {filename!r} names a folder rather than a file.", kind='directory') from None
        except PermissionError:
            raise FileProblem(f"Permission was denied for {filename!r}.", kind='permission') from None
        except UnicodeError:
            raise FileProblem(f"The file {filename!r} could not be read or written as UTF-8 text.", kind='encoding') from None
        except (OSError, ValueError) as error:
            raise FileProblem(f"Could not {operation} {filename!r}: {error}.") from None


class ManagedFile:
    dt_type='file'
    def __init__(self,stream,mode): self.stream,self.mode=stream,mode
    def close(self): self.stream.close()
    def perform(self,operation,value=None):
        if self.stream.closed: raise FileProblem('This file has already been closed.',kind='closed')
        reading=operation in ('read','line')
        if reading and self.mode!='r' or not reading and self.mode=='r': raise FileProblem('This file was opened in the wrong mode for that operation.',kind='mode')
        try:
            if reading: return self.stream.readline() if operation=='line' else self.stream.read()
            if not isinstance(value,str): raise FileProblem('File contents must be text.',kind='type')
            if operation=='append': self.stream.seek(0,2)
            self.stream.write(value); self.stream.flush()
        except (OSError,UnicodeError,ValueError) as error: raise FileProblem(str(error)) from None
