# Longbox

A personal cube manager for custom Magic cards. One card pool, many cubes.

Site: https://alexdodgerz.github.io/longbox/

## How it works

- **The site** is static: `site/index.html` plus the card pool in `site/data/` (`cards-<source>.json`, one file per format, and `sets.json`). A push to `main` deploys it to GitHub Pages.
- **Pictures are not stored here.** Each set in `site/data/sets.json` has a `base` URL, normally the format's own public
  repo pinned to the commit that was imported; a card records its picture's file name. A set from a source with no
  public image host can keep its pictures in `site/img/<source>/<SET>/` and use that folder as its `base`.
- **Cubes and lists** are saved in `cubes.json` on the `lists` branch, so every browser shows the same ones. A browser
  can read them freely but GitHub accepts changes only with a token, so each browser is connected once under **Sync**
  (the same fine-grained token everywhere: longbox repository only, Contents read and write). After that, changes save
  by themselves and changes from other browsers are picked up whenever the tab is looked at. A browser with no token
  keeps its changes to itself.
  The file is `{v, cubes: {<id>: {name, target, created, updated, cards: {<cardId>: "m" | "y" | ""}}}, gone: {<id>: time}}`
  (main, maybe, removed). The newer copy of a cube or list wins when two browsers disagree.
- **Card ids** are `<source>_<SET>_<name-slug>`, e.g. `rev_VST_abandoned-astrolabe`. Never change them: cube lists point at them.

## Lists

A list is a short stack of cards pulled from the pool, such as "top-tier white one-drops". Lists have no boards or
target size: a card is in or out.

- **New lists in bulk** (Lists tab) makes many at once: one name per line, and curly brackets make every combination,
  so `{Top,Mid,Low} tier {white,blue,black,red,green} {1,2,3}-drops` makes 45 lists.
- Make one with **+ New list**. Made from the Pool tab, it becomes what the pool adds to, so a search can be filed
  straight into it. The **Lists** tab shows one list at a time.
- On the Pool tab, **Show** narrows the pool to one list and **Adding to** picks the cube (or list) that Main, Maybe
  and the M, Y and X keys act on. Narrow to a list, add to a cube.
- The card panel shows which lists hold a card and adds it to others. `list:"name"`, `list:any` and `list:none`
  search by list; `in:` looks at cubes only.
- Wherever a list is chosen (Show, Adding to, the Lists tab, the card panel), the picker has a search box. Every word
  typed must appear in the name, in any order.
- **Suggested lists.** With a card selected, the lists whose names fit it show as one-click buttons (keys 1 to 9 on a
  keyboard; a strip above the add buttons on a phone) and come first in the picker. A name is read for colour
  (`white`, `Azorius`, `WU`, `colorless`, `multicolor`), mana value (`1-drops`, `2 mana`, `mv3`, `1-2 drops`, `1-3 enchantments`, `4+`),
  type (`creatures`, `instants`, `noncreature`, `spells`, ...) and rarity. An `N-drops` list means creatures unless its
  name gives another type. Other words, such as `top tier`, are
  ignored; a list is suggested only when everything its name says fits the card.
- Lists are saved with the cubes in `cubes.json`. A list's id starts with `l`, a cube's with `c`.

## On a phone

Below 860px wide the site switches to a touch layout: a one-row header, filters folded behind **Options** (with quick
type, cost and rarity pickers, and S/M/L card size), Main/Maybe buttons under each card, and a full-screen card viewer
with previous/next, swipe, and the add buttons pinned at the bottom. The browser's Back closes the viewer.
In DuckDuckGo, fireproof the site, or the Fire Button erases the lists and token kept in the browser.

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

MSEM reprints its own cards, so its sets were imported oldest first (the order is in `lists/msem-sets.txt`) with:

```sh
python3 tools/import_set.py --source msem --repo ../msem --set AFM --first-printing                    # regular sets
python3 tools/import_set.py --source msem --repo ../msem --set BLR --first-printing --shared-with rev  # BLR and MON
python3 tools/import_set.py --source msem --repo ../msem --set MS1 --originals-only --first-printing   # Masters sets
```

- `--first-printing` keeps a card only from the first set it appeared in.
- `--originals-only` keeps only cards that no expert, bundle or champions set contains.
- `--shared-with rev` is for Blood Like Rivers and Monsters of Chikyu, which both formats have: the Revolution card is kept and marked `also: ["msem"]`.

### Set hubs

Many designers publish sets on a GitHub Pages "set hub" built from the `magictheegg/mse-hub` template, for example
`https://alexdodgerz.github.io/`. The web pages load their cards with scripts, but the hub's repo holds the data in a fixed
layout: `lists/all-sets.json`, `sets/<CODE>-files/<CODE>.json` and `sets/<CODE>-files/img/`. A hub at `<owner>.github.io`
lives in the repo `<owner>/<owner>.github.io`, so a hub's home page address is enough to find every set on it.

```sh
git clone --depth 1 --filter=blob:none --no-checkout https://github.com/<owner>/<owner>.github.io hub
git -C hub sparse-checkout set --no-cone /lists/ '/sets/*/*.json' && git -C hub checkout
python3 tools/import_hub.py --repo ../hub --github <owner>/<owner>.github.io            # every set on the hub
python3 tools/import_hub.py --repo ../hub --github <owner>/<owner>.github.io --set ADC  # chosen sets
```

Each hub becomes its own source (`cards-<owner>.json`). Tokens are skipped.

## What is imported

| Format | Sets | Cards |
| --- | --- | --- |
| Revolution | the 24 expansion sets | 6,704 |
| MSEM | 75 regular sets and the new cards from 8 Masters sets | 16,639 |
| AlexDodgerZ set hub | Another Day in Cirrusea (ADC) | 276 |
| CanterburyEgg set hub (`magictheegg`) | 23 sets: all but Eggacy Masters and the 8 sets MSEM or Revolution already supplied | 5,332 |
| Zangy set hub (`dnazangy`) | 14 sets: all but the two cubes and the 8 sets MSEM or Revolution already supplied | 4,124 |
| Parasign set hub (`parasign0`) | Evolution on Srai-Val-Nul, Nightmares of Tremethys | 579 |
| DrChipmunk set hub (`drchipmunk`) | Blood and Velvet, Clearingsong, Escape From Limbo, Perennial Ultimatum | 1,072 |
| Schwa set hub (`schwa77`) | Seas of Krakonos, Midnight Omens of Xogoa | 482 |
| Scribbl set hub (`scribbl16`) | Anachrond Reforged | 287 |
| Provocative set hub (`provocativemtg`) | Confluence, Kitsuo: the Last Bloom, The Solitudines, The Lands Between, Valdrasil: Ascension, Veilweep, Valdrasil: Voyage to Infinity, Wylds of Derrigoa | 2,371 |
| Mako set hub (`broteinmanganiello`) | Hirokage: Blade of Shadows, Dawn on New Phyrexia | 569 |

Not imported: Revolution's Planechase and Renegades sets; MSEM's Champions, Secret Lair, Mana Pool and other promo sets.

## Credit

Card data and pictures belong to each format's and each set's designers and artists, who are named on each card in the site.
This is a personal, non-commercial tool and is not affiliated with Wizards of the Coast.
