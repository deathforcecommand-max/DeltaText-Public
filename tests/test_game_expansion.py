import unittest
from tests import test_visual_expansion as visual_tests
from decimal import Decimal
from deltatext.errors import DeltaTextError

class GameExpansionTests(unittest.TestCase):
    setUpClass=classmethod(visual_tests.VisualExpansionTests.setUpClass.__func__)
    setUp=visual_tests.VisualExpansionTests.setUp
    tearDown=visual_tests.VisualExpansionTests.tearDown
    def test_scenes_ids_velocity_gravity_and_history(self):
        self.engine.run('import game2d. let a=game2d.entity("a",0,0,10,10). call game2d.velocity(a,10,0). call game2d.gravity(0,20). let next=game2d.scene("next"). call game2d.change_scene(next). let b=game2d.entity("b",0,0,10,10).')
        game=self.engine.visual_backend
        game.invoke('update',Decimal('0.1'))
        self.assertEqual(game.entities['a']['x'],0)
        game.change_scene('default');game.invoke('update',Decimal('0.1'))
        self.assertEqual(game.entities['a']['x'],1)
        self.assertEqual(game.entities['a']['vy'],2)
        self.engine.run('check if a was changed,store in changed.')
        self.assertTrue(self.engine.scope.lookup('changed').value)
        self.assertNotEqual(game.ids['a'],game.ids['b'])
    def test_collision_response_and_removed_follow_target(self):
        self.engine.run('import game2d. let a=game2d.entity("a",0,0,10,10). let b=game2d.entity("b",5,0,10,10). call game2d.follow(a). call game2d.resolve(a,b).')
        game=self.engine.visual_backend
        self.assertFalse(game.rect_of(game.entities['a']).intersects(game.rect_of(game.entities['b'])))
        self.engine.run('call game2d.remove(a).')
        self.assertIsNone(game.follow_target);self.assertNotIn('a',game.ids)
    def test_scene_callbacks_and_caps(self):
        self.engine.run('import game2d. let events=[]. function enter(name). call push(events,name). end function. call game2d.on("scene_enter",enter). call game2d.scene("room"). call game2d.change_scene("room").')
        self.assertEqual(self.engine.scope.lookup('events').value,['room'])
        with self.assertRaises(DeltaTextError):self.engine.run('call game2d.change_scene("missing").')

    def test_physics_is_explicit_and_drawing_metadata_clears(self):
        self.engine.run('import game2d. call game2d.window("cleanup",100,100). let a=game2d.entity("a",0,0,10,10). set a.body="legacy custom field". call game2d.rect(0,0,10,10,"red"). call game2d.clear().')
        game=self.engine.visual_backend;game.invoke('update',Decimal('0.1'))
        self.assertEqual(game.draw_states,{})
        self.assertEqual(game.entities['a']['x'],0)

    def test_verified_demonstrations_run_real_frames(self):
        from pathlib import Path
        from deltatext.runtime import Interpreter
        root=Path(__file__).resolve().parents[1]
        for name in ('scenes','health','collect'):
            engine=Interpreter(input_fn=lambda prompt:'3',output_fn=lambda text:None)
            try:
                engine.run((root/'examples/development'/f'{name}.dt').read_text())
                self.assertEqual(engine.visual_backend.frame_count,3)
            finally:
                engine.visual_backend.close();engine.visual_backend.window.deleteLater();self.app.processEvents()
