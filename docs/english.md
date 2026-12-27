# Anime Highpoly

[中文首页](../README.md) · [Illustrated case study](process.md) · [Download ZIP](https://github.com/TIEWANGBA/anime-highpoly/archive/refs/heads/main.zip)

A Codex skill and Blender toolkit for building an editable stylized character from a single illustration. The workflow uses artist feedback at four checkpoints. Reference generation needs an image-capable host or existing views. Hidden surfaces require design decisions.

<img src="images/card.webp" width="27%" alt="Input card"> <img src="images/front.webp" width="40.5%" alt="T-pose Blender render"> <img src="images/portrait.webp" width="30%" alt="Rendered portrait">

1. Prepare a design turnaround and a target-render turnaround, each with 12 views. Add clay, relative depth and ink triptychs. Keep wearables, set held props aside, and use the same empty-handed T-pose across the set. Get approval before modeling.
2. Fit the neutral head, eyelids and eyes. Compare the front, three-quarter and profile views.
3. Fit the hair around the actual headwear and eyewear. Check hairline, sightlines and contact with the ears.
4. Adjust body proportions before cutting clothing panels. Test drape and intersections on evaluated geometry. Reopen the saved scene to render and compare revisions.

The illustrated character reached a stage-four review build. The case includes early posed references and the later switch to a T-pose. The character illustration and case renders are for demonstration. The production scene and third-party hands are excluded. See [credits and scope](../NOTICE.md).

## Try it

Unpack the folder containing SKILL.md into `~/.codex/skills/anime-highpoly`. Start a fresh session, attach your own character card and ask for the five reference sheets first. The instructions are in Chinese. You can request feedback in English.

For a local smoke test, run the following from the package root. Python and Blender are required. Pass `--blender` with the executable path if Blender is outside PATH. The demo uses an original procedural character called Celeste and needs no external services.

```sh
python scripts/demo.py ../celeste-preview --draft
python scripts/prepare_assets.py --only 06_Long
```

Leave out `--only 06_Long` to build all six head variants and the dress form. The full demo omits `--draft` and needs a fresh output directory. Tested with Blender 5.3.1. See [demo results](demo-check.json) and [installation details](../references/local.md).

Source code and generic templates are published under [MPL 2.0](../LICENSE). Includes credited source modules from [CheshireMew/character-3d](https://github.com/CheshireMew/character-3d).
