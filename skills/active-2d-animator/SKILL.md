---
name: active-2d-animator
description: Active 2D Motion Animator skill for NextLevel AI. Renders smooth zoompan camera motion, kinetic word-synced captions, progress bars, and dynamic transitions in FFmpeg without heavy 3D/Blender overhead.
---

# Active 2D Motion Animator Rules

1. **Zero Static Frames (> 2.5s):** Every visual beat uses smooth FFmpeg `zoompan` motion (1.00x -> 1.08x push-in) so the frame is always alive.
2. **Large Crisp Typography:** Use TrueType bold fonts (`DejaVuSans-Bold` / `LiberationSans-Bold` / `Arial Bold`) with high-contrast pill badges, progress bars, and wrapped text inside safe margins.
3. **Word-Synced Kinetic Captions:** Burn high-contrast `.srt` / `drawtext` subtitles synced to voiceover timestamps so viewers can watch on mute.
4. **Layered Studio Audio:** Trim voice silences (`>0.25s`), layer crisp procedural UI pops/whooshes on beat transitions, and export 60fps H.264 (`crf 20`, AAC `192k`).
