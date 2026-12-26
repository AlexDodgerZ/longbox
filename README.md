# Longbox

A personal cube manager for custom Magic cards. One card pool, many cubes.

Site: https://alexdodgerz.github.io/longbox/

## How it works

- **The site** is static: `site/index.html` plus the card pool in `site/data/`. A push to `main` deploys it to GitHub Pages.
- **Pictures are not stored here.** Each set in `site/data/sets.json` has a `base` URL, normally the format's own public
  repo pinned to the commit that was imported; a card records its picture's file name. A set from a source with no
  public image host can keep its pictures in `site/img/<source>/<SET>/` and use that folder as its `base`.
- **Cube lists** are saved in the browser. With a GitHub token entered under "Sync and backup" they are also committed to
  `cubes.json` on the `lists` branch, which carries them between devices and lets them be edited from the repo.
  The file is `{v, cubes: {<id>: {name, target, created, updated, cards: {<cardId>: "m" | "y" | ""}}}, gone: {<id>: time}}`
  (main, maybe, removed). The newer copy of a cube wins when two devices disagree.
- **Card ids** are `<source>_<SET>_<name-slug>`, e.g. `rev_VST_abandoned-astrolabe`. Never change them: cube lists point at them.

## Sources

| Source | Repo | Data file |
| --- | --- | --- |
| `rev` (Revolution) | `github.com/cajunwritescode/Revolution` | `AllSetsEternal.json` (every set, rotated ones included) |
| `msem` (MSEM) | `github.com/cajunwritescode/MSEM` | `AllSets.json` (93 sets) |

Lackeybot's own site blocks automated reading; these repos hold the same data and the rendered card images.
Clone them without file contents, since they are large:

```sh
git clone --depth 1 --filter=blob:none --no-checkout https://github.com/cajunwritescode/revolution
git -C revolution sparse-checkout set --no-cone /AllSets.json /AllSetsEternal.json
git -C revolution checkout
```

## Adding cards

```sh
python3 tools/import_set.py --source rev --repo ../revolution --set VST                        # whole set
python3 tools/import_set.py --source rev --repo ../revolution --set VST --names lists/vst.txt  # named cards only
```

A name that doesn't match is reported with the closest names in the set, and nothing is written until the list is clean.
Alternate printings (promos, showcase versions, repeats of a name) are skipped unless `--promos`.

Imported so far: the 24 Revolution expansion sets, 6,704 cards. Not imported: Planechase: Revolution and Revolution Renegades.

## Credit

Card data and pictures belong to the Revolution format's designers and artists, who are named on each card in the site.
This is a personal, non-commercial tool and is not affiliated with Wizards of the Coast.
