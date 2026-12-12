# Development libraries in the public edition

The public release retains the existing independently implemented libraries.
Graphics provides native windows, entities, images and input. Game adds scenes,
movement and collision helpers. GUI provides native windows and controls. Audio
handles playback; Animation provides elapsed-time keyframes and timelines.
These libraries retain BETA status rather than promising finished behavior.

Use the Library Hub to create a matching environment or import the required
library in General. Existing constructors remain supported. MAKE is an additional
creation form using those matching constructors, not a new rendering engine.
Open the development examples one at a time and keep their data files beside them.

The exact API is documented in development-libraries.md and game2d-guide.md.
Regression suites cover scope/history integration, resources, shutdown, GUI
callbacks, scenes and animation timing. The release is checked on Windows;
other desktop platforms and phone support are not verified. Networking,
database, system and security categories remain planned.
