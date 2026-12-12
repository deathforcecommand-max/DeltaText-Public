import re
import importlib.util
import tempfile
import unittest
import wave
from pathlib import Path

from deltatext.runtime import Interpreter


ROOT = Path(__file__).resolve().parents[1]


class DocumentationExamplesTests(unittest.TestCase):
    def test_all_advertised_deltatext_fences_execute(self):
        documents = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
        count = 0
        for document in documents:
            content = document.read_text(encoding="utf-8")
            for index, match in enumerate(re.finditer(r"^```dt\n(.*?)^```", content, re.MULTILINE | re.DOTALL), 1):
                count += 1
                if 'import game2d.' in match[1] and not importlib.util.find_spec('PySide6'):
                    from deltatext.compiler import compile_source
                    compile_source(match[1])
                    continue  # The desktop suite executes and renders it.
                if re.search(r'\b(?:audio|game2d)\.(?:sound|music)\s*\(',match[1]):
                    from PySide6.QtMultimedia import QMediaDevices
                    if not QMediaDevices.audioOutputs():
                        from deltatext.compiler import compile_source
                        compile_source(match[1])
                        continue  # Hosted runners have no physical audio device; syntax remains checked.
                with self.subTest(document=document.name, example=index), tempfile.TemporaryDirectory() as folder:
                    # The audio guide explicitly expects a caller-supplied WAV.
                    # Use real, silent PCM so automated documentation checks do not
                    # require an unrelated user's media or make audible noise.
                    with wave.open(str(Path(folder)/'tone.wav'),'wb') as audio:
                        audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(8000);audio.writeframes(b'\0\0'*8000)
                    engine = Interpreter(base_directory=folder, input_fn=lambda prompt: "2",
                                         output_fn=lambda line: None, max_steps=1000)
                    if re.search(r'\bimport\s+gui\b',match[1]):
                        from PySide6.QtCore import QTimer
                        from PySide6.QtWidgets import QApplication
                        app=QApplication.instance() or QApplication([])
                        QTimer.singleShot(100,lambda engine=engine:engine.gui_backend.close())
                    try:engine.run(match.group(1), f"{document.name}:example-{index}")
                    finally:
                        if hasattr(engine,'gui_backend'):engine.gui_backend.close()
                        if hasattr(engine,'visual_backend'):engine.visual_backend.close()
        self.assertGreater(count, 0)


if __name__ == "__main__":
    unittest.main()
