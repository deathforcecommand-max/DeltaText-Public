"""Small, local project manifests. No code, plug-ins, or commands from JSON."""
import json
import os
from dataclasses import dataclass
from pathlib import Path
from PySide6.QtCore import QIODevice, QSaveFile
from deltatext.catalog import REGISTRY, LibraryError, resolve_libraries, runtime_modules

PROJECT_FILE='deltatext-project.json'


def atomic_json(path,data):
    payload=(json.dumps(data,indent=2,ensure_ascii=True)+'\n').encode('utf-8')
    if len(payload)>64*1024:raise ValueError('This configuration exceeds the 64 KB limit.')
    output=QSaveFile(str(path));output.setDirectWriteFallback(False)
    if not output.open(QIODevice.OpenModeFlag.WriteOnly) or output.write(payload)!=len(payload) or not output.commit():
        output.cancelWriting();raise OSError('Could not save the local configuration. The previous file was kept.')


@dataclass(frozen=True)
class Project:
    root: Path
    environment: str = 'general'
    enabled: tuple = ()
    entry: str = ''
    configured: bool = False

    def effective(self):return resolve_libraries(self.environment,self.enabled)
    def modules(self):return runtime_modules(self.effective())
    def context(self):
        return {'environment':self.environment,'enabled_libraries':sorted(self.effective()),
                'runtime_modules':sorted(self.modules())}

    def validate(self):
        self.effective()
        if not self.root.is_dir():raise ValueError('The project folder does not exist.')
        if self.entry:
            path=(self.root/self.entry).resolve()
            if Path(self.entry).is_absolute() or not path.is_relative_to(self.root.resolve()) or path.suffix.lower()!='.dt':
                raise ValueError('The project entry must be a relative .dt path inside its project folder.')
        return self

    def save(self):
        self.validate()
        atomic_json(self.root/PROJECT_FILE,{'format':1,'environment':self.environment,
                    'enabled_libraries':list(self.enabled),'entry':self.entry})

    @classmethod
    def load(cls,root):
        root=Path(root).resolve();path=root/PROJECT_FILE
        if not path.exists():return cls(root).validate()
        try:
            with path.open('rb') as stream:raw=stream.read(64*1024+1)
            if len(raw)>64*1024:raise ValueError('Project configuration is too large.')
            data=json.loads(raw)
            if not isinstance(data,dict) or type(data.get('format')) is not int or data['format']!=1:
                raise ValueError('This project uses an unsupported configuration format.')
            environment=data.get('environment');enabled=data.get('enabled_libraries',[]);entry=data.get('entry','')
            if not isinstance(environment,str) or not isinstance(enabled,list) or len(enabled)>64 or not all(isinstance(key,str) for key in enabled) or not isinstance(entry,str):
                raise ValueError('Project environment, library list, or entry is invalid.')
            return cls(root,environment,tuple(dict.fromkeys(enabled)),entry,True).validate()
        except (OSError,UnicodeError,json.JSONDecodeError) as error:
            raise ValueError(f'Could not read project configuration: {error}') from None

    @classmethod
    def create(cls,root,environment,template_id,enabled=()):
        root=Path(root).resolve()
        item=REGISTRY.get(environment)
        if item is None or not item.available:raise LibraryError('Choose an available environment before creating a project.')
        template=next((t for t in item.templates if t.id==template_id),None)
        if template is None:raise ValueError('Choose one of this environment\'s available templates.')
        # All validation happens before creating files. Never replace a project.
        resolve_libraries(environment,enabled)
        if not root.is_dir():raise ValueError('Choose an existing folder for your project.')
        if (root/PROJECT_FILE).exists() or (root/'main.dt').exists():
            raise ValueError('This folder already contains a project or main.dt. Open it, or choose a new folder.')
        project=cls(root,environment,tuple(enabled),'main.dt',True).validate()
        # Exclusive creation prevents racing another project creator.
        path=root/'main.dt'
        with path.open('x',encoding='utf-8',newline='') as stream:stream.write(template.source)
        try:project.save()
        except Exception:
            # Preserve the newly created source even if metadata could not save.
            raise ValueError('main.dt was created, but project settings could not be saved. Your source was kept; open the folder as a General project or retry saving its library settings.') from None
        return project


class HubState:
    def __init__(self,path):self.path=Path(path);self.recent=[];self.warning='';self.load()
    def load(self):
        try:
            if not self.path.exists():return
            with self.path.open('rb') as stream:raw=stream.read(64*1024+1)
            if len(raw)>64*1024:raise ValueError('Recent project list is too large.')
            data=json.loads(raw)
            if not isinstance(data,dict) or data.get('format')!=1 or not isinstance(data.get('recent'),list):raise ValueError('Invalid recent-project list.')
            self.recent=[item for item in data['recent'][:12] if isinstance(item,dict)
                         and isinstance(item.get('path'),str) and item.get('kind') in ('project','file')]
        except (OSError,UnicodeError,ValueError):self.warning='The recent list could not be read. Your projects and editor settings were not changed.'
    def record(self,path,kind='project'):
        path=str(Path(path).resolve())
        recent=[{'path':path,'kind':kind}]+[item for item in self.recent if os.path.normcase(item['path'])!=os.path.normcase(path)]
        self.path.parent.mkdir(parents=True,exist_ok=True)
        atomic_json(self.path,{'format':1,'recent':recent[:12]});self.recent=recent[:12]
