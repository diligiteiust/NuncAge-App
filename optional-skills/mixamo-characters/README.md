# mixamo-characters

An agent skill that makes finished 3D characters from a text description: picture, 3D model, skeleton, a face with expressions and lip
movement, and Mixamo animations playing in Three.js. Everything runs on your own Mac.

**You need:** an Apple silicon Mac, [AssetFurnace](https://assetfurnace.com) with FLUX.2 klein and Pixal3D (free, 20 to 30 GB of downloads), Blender,
Python 3 with Pillow, numpy and scipy, Node, and a free Adobe account for [Mixamo](https://www.mixamo.com).

**Install:** put this folder into the skills folder of your agent, for Claude Code `~/.claude/skills/mixamo-characters`. Then ask for a
character. The agent tells you what is missing.

**Not included:** Mixamo's animations and characters. Adobe allows them in your apps and games, but the files themselves may not be
passed on. You download them with your own account.

A character takes about an hour, mostly without you. See `references/licenses.md` before you sell something made with it.

**License:** MIT, see `LICENSE`. It covers this skill, not the programs, models, and animations it works with.
