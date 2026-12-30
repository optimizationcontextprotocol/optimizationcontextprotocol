# Definition viewer

Shows one Problem Definition to a person: its base, its constraints, its objectives and its lock, each on its own, and the whole definition put together. Each constraint and objective comes with what it means, its parameters and its cases, with the places a case marks outlined in the solution.

It is one JavaScript module and one stylesheet, with no dependencies and no build step. It reads the files of the [definition's package](https://optimizationcontextprotocol.io/specification/draft/problem-definitions#packages) and nothing else.

| File | What it is |
| --- | --- |
| `definition-viewer.js` | The viewer, an ES module |
| `definition-viewer.css` | Its styles, all inside `.ocp-viewer` |
| `page.html` | A page that holds the viewer and one definition, filled in by a tool |

## Using it

**A definition on your machine:** the Python SDK's command makes one HTML file from a package folder and opens it. The file needs no server and no network.

```sh
ocp-definition view com.example/bin-packing/0.1.0
```

**A published definition, on a page of yours:** serve the two files and give the viewer a registry's read API.

```html
<link rel="stylesheet" href="definition-viewer.css">
<div id="definition"></div>
<script type="module">
  import { fromRegistry, mount } from "./definition-viewer.js";
  const definition = await fromRegistry("https://registry.example.com/v0", "routing.vehicles", "0.3.0");
  mount(document.getElementById("definition"), definition);
</script>
```

The view is in the page's address after `#/`: `#/base`, `#/constraints/time_windows`, `#/whole`. To match your page, set the `--v-` colours on `.ocp-viewer`.

A definition's text is written by its publisher. The viewer inserts it as text, never as HTML, and makes links only to `http`, `https` and the page's own addresses.

## What it shows of a solution

Every solution is shown as tables, with the places the case's answer names outlined. A base can have a drawing of its own, since the base decides the shape of a solution: every definition built on `scheduling.shifts` gets a schedule. Drawings are in `DRAWINGS` in `definition-viewer.js`.

The numbers are those the case states. The viewer measures nothing, except that the schedule counts the people on each shift; when its count and the case's differ, it leaves the drawing out and says so.

## Labels in another language

`mount` shows the definition's own words, in English. A labels file adds names and descriptions in another language above them; the definition's words stay, since they are what counts. `ocp-definition view --labels FILE` reads one. Every member is optional:

| Member | Meaning |
| --- | --- |
| `for` | `{id, version}` of the definition the labels are for. The command refuses another |
| `language` | The language tag, such as `ko` |
| `labels` | By item, named by what it is (`problem`, `constraint:{id}`, `input:{path}`): `title`, `summary` and `aliases`, which the search also finds. The viewer also reads `whenAbsent` for a field, `penalty` for a constraint, and the items `solution` and `input:{vendor data key}` |
| `text` | The viewer's own sentences, by their key in `TEXT` in `definition-viewer.js` |
| `parameters` | A parameter's description, by `{item id}.{name}` or `{name}` |
| `units` | The unit of a constraint's violation, by `constraint:{id}` |
| `whenAbsent` | A parameter's `whenAbsent` text, by the original |
| `cases` | By case name: `text`, and for a schedule `rows`, a note per employee |
| `example` | The case that opens the whole definition. Without it, the lock's combination case that selects the most |
| `instances` | A constraint instance's name in that example, by `instanceId` |
| `drawing` | For a schedule: `leave` and `asked`, each `{key, text}` for a vendor data key to show, and `counts`, the ID of a constraint that asks for people as `coverage` does |
| `searchHint` | The search field's example words |

## Checking it

```sh
node scripts/test_viewer.mjs            # every definition under problems/ and examples/
node scripts/test_viewer.mjs FOLDER     # and those under FOLDER
```

The check fails when something a definition says is not shown, when a piece seen alone shows another piece's fields or cases, when a link leads nowhere, or when a drawing or a sum disagrees with its case. It is part of `npm run check`.
