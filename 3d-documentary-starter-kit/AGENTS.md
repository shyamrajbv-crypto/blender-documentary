# 3D documentary starter kit

Read FILM.md if present. Work from the kit folder. Use Blender 5.2 and its bundled Python if needed. On Windows the interpreter is under Blender 5.2/5.2/python/bin/python.exe. Substitute it for python below. All three rooms, the man, titles, lighting and cameras work offline.

## First visit

Run these commands. Open the PNG yourself. Tell the user which device drew it and how long it took.

```
python kit.py --help
python kit.py show free_room.blend
python kit.py picture free_room.blend 5
python kit.py man
```

## Every shot

1. Inspect the room with show before editing. Always start a new shot from the original room. Never overwrite the user's files. Follow the actual BUILT or CHANGED path, since numbers increase on each save.
2. Run picture on that file at the start, middle and end. Times are seconds. Use 640x360 for quick checks and 1280x720 for review. Open every picture yourself. Check framing, shadows, hands, feet and contact with furniture. Fix mistakes before showing the user.
3. Give the full picture path, what changed and any limits. Keep decisions, shot paths, timing and next steps in FILM.md. Credit additions in LICENSES.txt. Before a full film, check a draft and estimate the render time at 24 frames per second.

## Three rooms

The living room and office are finished. The kitchen builds from a plan. These examples assume a fresh folder.

```
python kit.py show rooms/office.blend
python kit.py man rooms/office.blend write
python kit.py picture rooms/office_2.blend 2 1280x720
python kit.py man free_room.blend call
python kit.py picture free_room_2.blend 2 1280x720
python kit.py build rooms/kitchen.json
python kit.py show rooms/kitchen.blend
python kit.py change rooms/kitchen.blend rooms/drink.py
python kit.py picture rooms/kitchen_2.blend 1.25 1280x720
python kit.py build rooms/wide.json
python kit.py show rooms/wide.blend
python kit.py man rooms/wide.blend walk -2.16 1.4 E
python kit.py picture rooms/wide_2.blend 1.88 1280x720
```

## Twelve movements

- Standing or moving on clear floor — stand, walk, talk, look. Walk needs 2.84 m plus clearance. In the wide kitchen use the mark above. For a stationary shot try x = −0.70, y = 1.4 facing S and aim at chest height.
- Living room shortcut — walk, sit, rise, seated, call, read. It moves the hat and frames him. Use the original free_room.blend each time.
- Office shortcut — write, drink, read, screen, seated. The chair faces S at (2.45, 2.65). Seat height 0.46 m, desktop 0.75 m, near edge 0.34 m ahead. Keep the centre clear.
- The man list gives exact durations and furniture. One clip per shot, then cut. For a custom mark use man followed by file, clip, X, Y, direction and optionally first frame, speed (0.85–1.15), floor Z. Directions are E, N, W, S or degrees anticlockwise from east. Move the whole MAN (move me) group.

For a different person use the free add-on MPFB2 with its MakeHuman system assets and check each licence. For movement on your own rig see NVIDIA Kimodo at github.com/nv-tlabs/kimodo.

## Light, camera and titles

Use mood with night lamp, cold morning, blue night or old archive. Use camera with slow closer, slow back, sideways or above. These replace the framing for the length of the shot. Use sideways to pass a nearby object. Set the camera before adding text.

```
python kit.py mood rooms/office.blend cold morning
python kit.py camera rooms/office_2.blend above
python kit.py title rooms/office_2.blend "MADRID, 23:40" 2.76 2.92 1.07 14 0.09
```

Title takes text, X Y Z of its left baseline in metres, rotation in degrees from south and capital height in metres. A comma followed by a space starts the smaller line. Letters stay in the room and fade in over 16 frames. The command checks framing, size and obstructions at three frames. Also inspect contrast yourself.

## Edits

For a plan, copy the kitchen JSON and rebuild. Rectangles are west, south, east, north in metres. X increases east, Y north, Z up. Use cut for an open camera view, openings for doors and windows, things for furniture, on for supported objects. Mark just the story object yellow. Use local assets in polyhaven or shapes from kit/things.py. Resolve every PROBLEM.

For a finished file use change with a short local script like rooms/drink.py. It receives bpy, look, rooms, people, Vector and Matrix. Use look.mood and look.shot with the names above. For custom titles call look.label and check its result with look.readable as in kit/inside.py.

## Stories

Open stories/true-crime.md, stories/history.md or stories/science.md. Keep the fictional framing. Each has narration, cuts and prompts to send in order. Fit the cuts to the actual voice and record each cue's frame in FILM.md. The optional words command needs faster-whisper and its model installed separately.
