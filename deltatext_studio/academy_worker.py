"""One bounded exercise per process. Never imported on normal Studio startup."""
import json,os,re,sys,tempfile
from pathlib import Path
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.stdlib.files import FileService,FileProblem,ManagedFile
from deltatext.diagnostics import from_error
from .academy_lessons import BY_ID

MAX_SOURCE=16384
JOB=None


def enforce_limits():
    """Fail closed if the worker cannot enforce its actual OS memory/CPU cap."""
    global JOB
    if os.name!='nt':
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(2,2));return
    import ctypes as C
    from ctypes import wintypes as W
    class Basic(C.Structure):
        _fields_=[('process_time',C.c_int64),('job_time',C.c_int64),('flags',W.DWORD),
                  ('min_working',C.c_size_t),('max_working',C.c_size_t),('active',W.DWORD),
                  ('affinity',C.c_size_t),('priority',W.DWORD),('scheduling',W.DWORD)]
    class IO(C.Structure):_fields_=[(name,C.c_uint64) for name in ('read_count','write_count','other_count','read_bytes','write_bytes','other_bytes')]
    class Extended(C.Structure):
        _fields_=[('basic',Basic),('io',IO),('process_memory',C.c_size_t),('job_memory',C.c_size_t),('peak_process',C.c_size_t),('peak_job',C.c_size_t)]
    api=C.WinDLL('kernel32',use_last_error=True)
    api.CreateJobObjectW.argtypes=[C.c_void_p,W.LPCWSTR];api.CreateJobObjectW.restype=W.HANDLE
    api.SetInformationJobObject.argtypes=[W.HANDLE,C.c_int,C.c_void_p,W.DWORD];api.SetInformationJobObject.restype=W.BOOL
    api.GetCurrentProcess.restype=W.HANDLE
    api.AssignProcessToJobObject.argtypes=[W.HANDLE,W.HANDLE];api.AssignProcessToJobObject.restype=W.BOOL
    api.CloseHandle.argtypes=[W.HANDLE]
    job=api.CreateJobObjectW(None,None);limits=Extended()
    limits.basic.flags=0x100|0x2|0x2000 # process memory, process CPU time, kill on job close
    limits.process_memory=256*1024*1024;limits.basic.process_time=2*10_000_000
    if not job or not api.SetInformationJobObject(job,9,C.byref(limits),C.sizeof(limits)) or not api.AssignProcessToJobObject(job,api.GetCurrentProcess()):
        if job:api.CloseHandle(job)
        raise RuntimeError('The exercise memory/CPU guard could not start. No student code was executed.')
    JOB=job # Keep open until process exit; closing would terminate this process.


class ExerciseFiles(FileService):
    def path(self,filename):
        if not isinstance(filename,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',filename) or filename in ('.','..'):
            raise FileProblem('Academy permits simple filenames only, inside its private exercise folder.',kind='path')
        path=(self.base_directory/filename).resolve()
        if path.parent!=self.base_directory or path.is_symlink():raise FileProblem('This file is outside the private exercise folder.',kind='path')
        return path
    def budget(self,filename,content='',append=False):
        path=self.path(filename);files=list(self.base_directory.iterdir())
        if not path.exists() and len(files)>=32:raise FileProblem('The exercise limit is 32 private files.')
        size=len(content.encode('utf-8'))+(path.stat().st_size if append and path.exists() else 0)
        total=sum(item.stat().st_size for item in files if item.is_file() and item!=path)+size
        if size>65536 or total>1024*1024:raise FileProblem('Exercise files are limited to 64 KiB each and 1 MiB total.')
    def perform(self,operation,filename,content=None):
        if operation=='open':
            raise FileProblem('External applications cannot be opened inside an Academy exercise. Run this program in the regular Studio editor.',kind='restricted')
        path=self.path(filename)
        if operation!='read':self.budget(filename,content or '',operation=='append')
        return FileService.perform(self,operation,str(path),content)
    def open(self,filename,mode):
        # FileService.open calls path again, so retain the student's simple name.
        self.budget(filename)
        managed=super().open(filename,mode);owner=self
        class Guarded(ManagedFile):
            def perform(self,operation,value=None):
                if operation not in ('read','line'):owner.budget(filename,value or '',True)
                return managed.perform(operation,value)
        return Guarded(managed.stream,managed.mode)


class ExerciseInterpreter(Interpreter):
    def import_module(self,statement):
        if statement.user_file or statement.module not in ('math','random','strings','files'):
            self.error(statement.token,'That module is not available inside an Academy exercise.',
                       'Use core DeltaText, math, random, strings or private exercise files. Open graphical demonstrations in Studio.',code='DT6001',title='Exercise resource restriction')
        return super().import_module(statement)


def evaluate(request):
    lesson=BY_ID.get(request.get('lesson'));source=request.get('source')
    if lesson is None or not isinstance(source,str) or len(source.encode('utf-8'))>MAX_SOURCE:raise ValueError('Choose a valid lesson and keep the answer below 16 KiB.')
    if lesson.kind in ('predict','question'):
        answer=source.strip().replace('\r\n','\n')
        accepted=answer.casefold() in {str(value).casefold() for value in (lesson.answers or ('\n'.join(lesson.expected),))}
        return {'success':accepted,'output':answer,'diagnostics':[], 'message':'Correct.' if accepted else 'That answer does not match yet. Review the example or ask for the next hint.'}
    output=[];used=0;inputs=iter(lesson.inputs)
    def emit(text):
        nonlocal used
        used+=len(text.encode('utf-8'))+1
        if used>8192:raise ValueError('Exercise output exceeded 8 KiB. Check your loop or print fewer values.')
        output.append(text)
    def read(prompt):
        try:return next(inputs)
        except StopIteration:raise ValueError('This exercise has no more supplied input. Check how many times input is called.') from None
    with tempfile.TemporaryDirectory(prefix='deltatext-academy-',dir=request.get('_private_root')) as folder:
        engine=ExerciseInterpreter(output_fn=emit,input_fn=read,max_steps=2000,base_directory=folder)
        engine.files=ExerciseFiles(folder)
        try:
            engine.run(source,'<Academy>')
            correct=tuple(output)==lesson.expected
            correct=correct and all((Path(folder)/name).is_file() and (Path(folder)/name).read_text(encoding='utf-8')==content for name,content in lesson.files)
            return {'success':correct,'output':'\n'.join(output),'diagnostics':[],
                    'message':'Exercise completed.' if correct else 'Your program ran, but its result does not match the goal yet. This may be a logical mistake. Compare the output with the expected behavior.'}
        except DeltaTextError as error:
            return {'success':False,'output':'\n'.join(output),'diagnostics':[from_error(error,source).to_dict()],
                    'message':'The program could not finish. Read the highlighted problem, then try one small correction.'}
        except (ValueError,MemoryError,RecursionError) as error:
            return {'success':False,'output':'\n'.join(output),'diagnostics':[],'message':str(error) or 'The exercise reached its memory limit. Try a smaller collection.'}


def main():
    from .worker import restore_windows_streams
    restore_windows_streams()
    try:
        enforce_limits()
        request=json.loads(sys.stdin.readline(131073))
        request.pop('_private_root',None)
        current=Path.cwd().resolve();temporary=Path(tempfile.gettempdir()).resolve()
        if current.parent==temporary and current.name.startswith('deltatext-academy-job-'):request['_private_root']=str(current)
        result=evaluate(request)
    except Exception as error:result={'success':False,'output':'','diagnostics':[],'message':str(error)}
    sys.stdout.write(json.dumps(result,ensure_ascii=True)+'\n');sys.stdout.flush();return 0


if __name__=='__main__':raise SystemExit(main())
