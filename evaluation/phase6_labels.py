"""Frozen Phase 6A judgments (milliseconds on the distributed clip clock).

Voice speech timings are publisher VTT cues. Lesson speech uses VOA's published
dialogue and its burned-in subtitles, timed by inspecting source frames. Indoor
actions use published Charades-STA spans. Field windows are controlled. OCR and
other visual windows are source-frame inspection by the benchmark author (AI),
not independent human judgments. Negatives are authored challenges.
"""
VOICE, LESSON = "voice.mp4", "lesson.mp4"
CAL = [
    ("speech", "talking can be simpler than writing", VOICE, [(9060,12480)]),
    ("speech", "using handwriting to talk to relatives", VOICE, [(4100,9040)]),
    ("speech", "compose a message for Jack", VOICE, [(20020,25180)]),
    ("speech", "giving directions through a navigation application", VOICE, [(25200,28120)]),
    ("speech", "submit the purchase", VOICE, [(33960,35380),(47760,48740)]),
    ("speech", "delete the message from Jack", None, []),
    ("speech", "printing handwritten letters on a computer", None, []),
    ("speech", "where to buy airline tickets", None, []),
]
TEST = [
    ("visual", "someone picks up a cup from a desk", "table.mp4", [(5100,10200)]),
    ("visual", "taking a bag out of a low cupboard", "cabinet.mp4", [(12700,18645)]),
    ("visual", "a red taxi stopped beside the sidewalk", LESSON, [(2800,4900),(21000,29000)]),
    ("visual", "a giraffe in a swimming pool", None, []),
    ("speech", "asking whether her name is Anna", LESSON, [(35000,37800)]),
    ("speech", "the man introduces himself as Pete", LESSON, [(38800,40900)]),
    ("speech", "pleased to meet you", LESSON, [(40900,43000)]),
    ("speech", "are you the taxi driver", None, []),
    ("speech", "my sister is named Anna", None, []),
    ("speech", "the flight was delayed", None, []),
    ("sound", "waves breaking on the shore", "table.mp4", [(0,5000)]),
    ("sound", "a rooster crowing", None, []),
    ("ocr", "Welcome", LESSON, [(21000,28300)]),
    ("ocr", "I am Pete", LESSON, [(38800,40900)]),
    ("ocr", "FLIGHT CANCELLED", None, []),
]
# Each positive sequence has one target window per ordered event.
SEQUENCES = [
    ('speech:"asking whether her name is Anna" BEFORE speech:"pleased to meet you"', LESSON,
     [(35000,37800),(40900,43000)]),
    ('ocr:"Welcome" BEFORE speech:"the man introduces himself as Pete"', LESSON,
     [(21000,28300),(38800,40900)]),
    ('visual:"a red taxi" BEFORE visual:"a red taxi"', LESSON, [(2800,4900),(21000,29000)]),
    ('sound:"waves breaking on the shore" BEFORE visual:"opening the front door"', "table.mp4",
     [(0,5000),(13200,22384)]),
    ('speech:"pleased to meet you" BEFORE ocr:"Welcome"', None, []),
    ('speech:"my sister is named Anna" BEFORE speech:"pleased to meet you"', None, []),
    ('sound:"a rooster crowing" BEFORE speech:"the flight was delayed"', None, []),
]
COMPILE = [
    ("Show the written word Welcome then someone saying nice to meet you.",
     'ocr:"Welcome" BEFORE speech:"nice to meet you"'),
    ("Find a red taxi and the sound of waves in any order.", 'visual:"a red taxi" AND sound:"waves"'),
    ("Find seeing a cupboard followed within 2.5 seconds by hearing surf.",
     'visual:"a cupboard" BEFORE WITHIN 2.5 SECONDS sound:"surf"'),
    ("Show the words I am Pete while seeing a man.", 'ocr:"I am Pete" OVERLAPS visual:"a man"'),
]
QA = [
    (LESSON,"What name does the man give when he introduces himself?", ("pete",38800,40900)),
    (LESSON,"What word welcomes viewers in the lesson title?", ("welcome",21000,28300)),
    (LESSON,"What is the taxi driver's license number?", None),
    ("cabinet.mp4","What price does the speaker quote for the bag?", None),
    ("table.mp4","Which beach was the surf recorded at?", None),
]

# Secondary citation diagnostic on calibration footage after the held-out run.
# Never include these in the primary held-out QA denominators.
CAL_QA = [
    (VOICE, "Who does the man say to send email to?", ("jack harding",21220,25180)),
    (VOICE, "What century of architecture does the tablet user ask for?", ("nineteenth",18020,20000)),
    (VOICE, "What type of injury does the narrator say can be temporary?", ("arm",42161,47740)),
]
