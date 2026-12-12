"""Exercise the shipped D.F.U game with real Qt events and save a preview."""
import argparse
import json
import os
import tempfile
from pathlib import Path


def verify(report, offscreen=False):
    if offscreen: os.environ['QT_QPA_PLATFORM']='offscreen'
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from deltatext.runtime import Interpreter
    from deltatext.compiler import compile_source
    from deltatext.data import Builtin
    root=Path(__file__).resolve().parent
    checks=[]; failures=[]; output=[]
    with tempfile.TemporaryDirectory() as folder:
        class TestInterpreter(Interpreter):
            def call_value(self,callee,args,token):
                if isinstance(callee,Builtin) and callee.name=='game2d.run':
                    game=self.modules['builtin:game2d'].backend
                    original=game.frame
                    def step():
                        try:
                            count=game.frame_count
                            player=self.scope.lookup('player').value
                            if count==1: QTest.keyPress(game.window,Qt.Key.Key_D)
                            if count==6:
                                QTest.keyRelease(game.window,Qt.Key.Key_D)
                                assert player['x']>80,'WASD did not move the player'
                                checks.append('frame-independent WASD movement')
                            if count==8:self.execute_body(compile_source('set player.x=supply.x. set player.y=supply.y.'))
                            if count==10:
                                assert self.scope.lookup('score').value==1 and len(player['inventory'])==1
                                checks.append('collision pickup and inventory')
                            if count==12:self.execute_body(compile_source('set player.x=guard.x. set player.y=guard.y.'))
                            if count==14:
                                assert player['health']==75
                                checks.append('collision damage')
                            if count==16:
                                QTest.keyClick(game.window,Qt.Key.Key_P)
                                self.paused_position=self.scope.lookup('guard').value['y']
                            if count==22:
                                assert game.paused and self.scope.lookup('guard').value['y']==self.paused_position
                                checks.append('pause menu and frozen updates')
                            if count==24:QTest.keyClick(game.window,Qt.Key.Key_R)
                            if count==28:
                                assert not game.paused and player['health']==100 and self.scope.lookup('score').value==0
                                checks.append('restart handler')
                            if count==32:
                                report.parent.mkdir(parents=True,exist_ok=True)
                                assert game.window.grab().save(str(report.with_suffix('.png')))
                                checks.append('rendered game screenshot')
                            if count==35:
                                QTest.keyClick(game.window,Qt.Key.Key_Escape)
                                checks.append('keyboard close')
                                return
                            original()
                        except Exception as error:
                            failures.append(str(error)); game.close()
                    game.frame=step
                return super().call_value(callee,args,token)
        engine=TestInterpreter(base_directory=folder,input_fn=lambda prompt:'',output_fn=output.append,max_steps=100000)
        try:
            engine.run((root/'examples'/'dfu-2d-game.dt').read_text(encoding='utf-8'),'dfu-2d-game.dt')
            assert not failures,failures
            assert len(checks)==7,checks
            assert Path(folder,'dfu-game-save.txt').read_text()=='0'
            assert output==['Game closed. Supplies saved: 0']
            checks.append('save file and normal completion')
            data={'success':True,'platform':engine.modules['builtin:game2d'].backend.app.platformName(),'checks':checks}
            report.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
            print('D.F.U game passed '+str(len(checks))+' interactive checks.')
            return data
        finally:
            module=engine.modules.get('builtin:game2d')
            if module:module.backend.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offscreen',action='store_true')
    parser.add_argument('--report',type=Path,default=Path('build/game2d-native.json'))
    args=parser.parse_args()
    verify(args.report.resolve(),args.offscreen)
