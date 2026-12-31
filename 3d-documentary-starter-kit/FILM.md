# FILM.md — The Man Who Didn't Pick Up The Phone (Stanislav Petrov, 1983)

- **Format**: 9:16 vertical Instagram Reel (`1080×1920` final, `540×960` draft, `360×640` proof stills)
- **Length**: 90.50 s (`24 fps` = 2172 frames)
- **Voiceover**: Edge TTS `en-US-ChristopherNeural` (`rate="+4%"`, `pitch="-2Hz"`), actual duration **89.59 s** (214 words)
- **Audio / Words**: `film_petrov/voice.mp3`, `film_petrov/voice_words.json`
- **Shots spec**: `film_petrov/shots.json`
- **Renderer**: GitHub Actions parallel matrix (`shyamrajbv-crypto/blender-documentary`), Blender 5.2.6 CPU

## Verified Facts
- Date/time: September 26, 1983, shortly after 00:15 Moscow Time
- Location: Serpukhov-15 secret command bunker (~100 km southwest of Moscow)
- System: *Oko* early-warning satellite system
- False alarm: 1 missile reported, then 4 more (5 total)
- Officer: Lt. Col. Stanislav Petrov, age 44 (born Sept 7, 1939), filling in for an ill colleague
- Cause: sunlight reflecting off high-altitude clouds aligning with the *Oko* satellites' infrared sensors
- Quote: *"I had all the data to suggest there was an ongoing missile attack. If I had sent my report up the chain of command, nobody would have said a word against it."* / *"I had a funny feeling in my gut."*
- Aftermath: reprimanded for logbook/paperwork errors; story leaked publicly ~15+ years later (1998–1999 *Washington Post* report)

## Colour & Lighting Arc
- **Shots 01–04** (`blue night`): Cold midnight bunker tension
- **Shots 05–07** (`night lamp`): Warm isolated pool around Petrov's decision
- **Shots 08–10** (`blue night`): Waiting, clock, pacing
- **Shot 11** (`night lamp`): Hero shot — the phone call
- **Shots 12–13** (`blue night`): Darkness & pause over cup
- **Shot 14** (`cold morning`): Dawn breaks — investigators find the cloud-reflection truth
- **Shots 15–16** (`old archive`): Warm sepia archive ending

## Status & Next Steps
1. [x] Verify facts, write 90s script, generate Edge TTS narration + exact word timestamps (`89.59 s`)
2. [x] Build `shots.json` (16 shots synced to voiceover) and `render_shot.py` (9:16 vertical)
3. [ ] **Proof Frames**: Run parallel GitHub Actions matrix -> contact sheet -> inspect every shot -> user approval
4. [ ] **Draft Video** (`540×960` + voiceover + ambient bunker drone + subtitles) -> user review
5. [ ] **Final Video** (`1080×1920`) -> only after explicit approval
